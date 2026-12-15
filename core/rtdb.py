"""Cliente de Firebase Realtime Database (API REST) — la ÚNICA base de datos del proyecto.

Dos modos, mismo código:
  * Firebase real : AQ_FIREBASE_URL + archivo de credenciales de cuenta de servicio (gratis en el plan Spark).
  * Local         : sin configuración, arranca un servidor compatible con la API REST de Firebase (core/emulador.py)
                    y guarda en data/rtdb-local.json. Sirve para trabajar/mostrar sin internet.
"""
import logging
import re
import threading
import time
from pathlib import Path

import requests
from django.conf import settings

from core.util import es_ms, fecha_legible

log = logging.getLogger("aquaplants.rtdb")
SCOPES = ["https://www.googleapis.com/auth/firebase.database", "https://www.googleapis.com/auth/userinfo.email"]


class ErrorRTDB(Exception):
    def __init__(self, mensaje, estado=None):
        super().__init__(mensaje)
        self.estado = estado


def _a_dict(x):
    """Firebase convierte claves enteras consecutivas en listas: lo normalizamos a dict."""
    if isinstance(x, list):
        return {str(i): v for i, v in enumerate(x) if v is not None}
    return x


# ---------------------------------------------------------------- fechas legibles en la base
# Los instantes se guardan como milisegundos (así se ordenan y se consultan por rango), pero en la consola de Firebase eso no se entiende.
# Por eso, al escribir, cada campo con un instante recibe al lado su versión legible en hora de Chile: «creado_en» -> «creado_en_legible»,
# y cada medición o ubicación lleva su «fecha_hora» (sale de su clave). Quien lee ignora estos campos extra.
_SIN_ANOTAR = ("relay/",)          # peticiones temporales de la app: no vale la pena
_CLAVE_CON_INSTANTE = re.compile(r"^(mediciones|ubicaciones)/[^/]+/(\d{13})")


# Códigos -> nombres: junto a cada campo que guarda un código (usuario_id, sensor_id, creada_por…) se agrega «<campo>_legible» con el nombre claro.
_COLECCION_DE = {"usuario_id": "usuarios", "tecnico_id": "usuarios", "propietario_id": "usuarios", "por": "usuarios", "uid": "usuarios",
                 "instalacion_id": "instalaciones", "cultivo_id": "cultivos", "dispositivo_id": "dispositivos", "sensor_id": "sensores",
                 "planta_id": "plantas", "equipo_id": "equipos", "tipo_sensor_id": "tipos_sensor"}
_ENTIDAD_DE = {"usuario": "usuarios", "dispositivo": "dispositivos", "sensor": "sensores", "instalacion": "instalaciones", "cultivo": "cultivos"}
_LISTAS_DE_IDS = {"instalaciones": "instalaciones", "dispositivos": "dispositivos", "cultivos": "cultivos"}


def nombre_de(coleccion, id_):
    """Nombre claro de un registro, o None si no se sabe (nunca falla: un nombre faltante no debe impedir guardar)."""
    try:
        from core import repo
        r = repo.col(coleccion).get(id_)
        if not r:
            return None
        if coleccion == "usuarios":
            return f"{r.get('nombre', '')} ({r.get('rol', '')})".strip()
        if coleccion == "dispositivos":
            return r.get("codigo")
        if coleccion == "sensores":
            d = repo.col("dispositivos").get(r.get("dispositivo_id"), {}).get("codigo")
            return f"{r.get('nombre') or r.get('codigo')}" + (f" [{d}]" if d else "")
        return r.get("nombre") or r.get("codigo")
    except Exception:  # noqa: BLE001
        return None


def _anotar_registro(d):
    if not isinstance(d, dict) or ".sv" in d:
        return d
    salida, extra = {}, {}
    for k, v in d.items():
        if isinstance(v, dict):
            v = _anotar_registro(v)
        salida[k] = v
        if str(k).endswith("_legible"):
            continue
        if es_ms(v):
            extra[f"{k}_legible"] = fecha_legible(v)
        elif isinstance(v, str) and v:
            col = _COLECCION_DE.get(k) or ("usuarios" if str(k).endswith("_por") else None)
            if k == "entidad_id":
                col = _ENTIDAD_DE.get(d.get("entidad"))
            n = nombre_de(col, v) if col else None
            if n:
                extra[f"{k}_legible"] = n
        elif k in _LISTAS_DE_IDS and isinstance(v, dict) and v and all(x is True for x in v.values()):
            nombres = [n for n in (nombre_de(_LISTAS_DE_IDS[k], i) for i in v) if n]
            if nombres:
                extra[f"{k}_legible"] = ", ".join(sorted(nombres))
    salida.update(extra)
    return salida


def anotar_fechas(mapa):
    """Devuelve una copia de {ruta: valor} con las fechas legibles agregadas (nunca modifica el original)."""
    salida = {}
    for ruta, v in mapa.items():
        if v is None or ruta.startswith(_SIN_ANOTAR):
            salida[ruta] = v
            continue
        if isinstance(v, dict):
            v = _anotar_registro(v)
            m = _CLAVE_CON_INSTANTE.match(ruta)
            if m and ruta.count("/") == 2 and "fecha_hora" not in v and ".sv" not in v:
                v = {**v, "fecha_hora": fecha_legible(int(m.group(2)))}
        elif es_ms(v) and "/" in ruta and not ruta.endswith("_legible"):
            salida[f"{ruta}_legible"] = fecha_legible(v)
        salida[ruta] = v
    return salida


class ClienteRTDB:
    def __init__(self, url, credenciales=None, modo="local"):
        self.url = url.rstrip("/")
        self.modo = modo
        self._credenciales = None
        self._local = threading.local()
        if credenciales:
            from google.oauth2 import service_account
            self._credenciales = service_account.Credentials.from_service_account_file(credenciales, scopes=SCOPES)

    def _sesion(self):
        s = getattr(self._local, "s", None)
        if s is None:
            if self._credenciales is not None:
                from google.auth.transport.requests import AuthorizedSession
                s = AuthorizedSession(self._credenciales)
            else:
                s = requests.Session()
            self._local.s = s
        return s

    def _pedir(self, metodo, path, params=None, cuerpo=None):
        url = f"{self.url}/{path.strip('/')}.json" if path.strip("/") else f"{self.url}/.json"
        for intento in (1, 2):
            try:
                r = self._sesion().request(metodo, url, params=params, json=cuerpo, timeout=15)
                break
            except (requests.ConnectionError, requests.Timeout) as e:
                if intento == 2:
                    raise ErrorRTDB(f"No se pudo conectar con la base de datos ({e.__class__.__name__}).") from e
                time.sleep(0.3)
            except Exception as e:  # noqa: BLE001  (errores de autenticación de google-auth)
                nombre = e.__class__.__name__
                if "Refresh" in nombre or "Auth" in nombre or "Transport" in nombre:
                    raise ErrorRTDB(f"Firebase rechazó las credenciales o no hubo conexión para autenticarse ({nombre}). "
                                    "Revisa AQ_FIREBASE_URL y el archivo de credenciales.") from e
                raise
        if r.status_code >= 400:
            raise ErrorRTDB(f"Firebase respondió {r.status_code}: {r.text[:200]}", r.status_code)
        return r.json() if r.content else None

    # ---------------------------------------------------------------- lectura
    def get(self, path, defecto=None):
        v = _a_dict(self._pedir("GET", path))
        return defecto if v is None else v

    def rango(self, path, desde=None, hasta=None, ultimos=None, primeros=None):
        """Hijos ordenados por clave. Devuelve lista [(clave, valor)] ordenada ascendente."""
        import json as _j
        params = {"orderBy": '"$key"'}
        if desde is not None:
            params["startAt"] = _j.dumps(desde)
        if hasta is not None:
            params["endAt"] = _j.dumps(hasta)
        if ultimos:
            params["limitToLast"] = int(ultimos)
        if primeros:
            params["limitToFirst"] = int(primeros)
        d = _a_dict(self._pedir("GET", path, params)) or {}
        return sorted(d.items())

    def claves(self, path):
        d = self._pedir("GET", path, {"shallow": "true"}) or {}
        return sorted(d) if isinstance(d, dict) else []

    # ---------------------------------------------------------------- escritura
    def set(self, path, valor):
        self._pedir("PUT", path, cuerpo=anotar_fechas({path: valor})[path])

    def update(self, mapa):
        """Escritura atómica multi-ruta: {"a/b": 1, "c/d": None (borra)}."""
        if mapa:
            self._pedir("PATCH", "", cuerpo=anotar_fechas(mapa))

    def borrar(self, path):
        self._pedir("DELETE", path)


_cliente = None
_candado = threading.Lock()


def rtdb() -> ClienteRTDB:
    global _cliente
    if _cliente is not None:
        return _cliente
    with _candado:
        if _cliente is None:
            url = settings.AQ["FIREBASE_URL"]
            if url:
                cred = settings.AQ["FIREBASE_CREDENCIALES"]
                if not Path(cred).exists():
                    raise ErrorRTDB(f"Falta el archivo de credenciales de Firebase: {cred}")
                _cliente = ClienteRTDB(url, cred, "firebase")
                log.info("Base de datos: Firebase Realtime Database (%s)", url)
            else:
                from core.emulador import iniciar_emulador
                local = iniciar_emulador(settings.AQ["RTDB_LOCAL_ARCHIVO"], settings.AQ["RTDB_LOCAL_PUERTO"])
                _cliente = ClienteRTDB(local, None, "local")
                log.info("Base de datos: modo LOCAL compatible con Firebase (%s). Configura AQ_FIREBASE_URL para usar la nube.", local)
    return _cliente


def reiniciar_cliente():
    global _cliente
    _cliente = None
