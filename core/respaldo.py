"""Respaldo y restauración de la base de datos (Firebase o modo local).

El plan gratuito de Firebase no incluye respaldos automáticos, así que el propio sistema los hace:
un archivo comprimido por día en data/respaldos/, conservando los últimos N.

No se respaldan las sesiones abiertas ni el relé de la app (son temporales: al restaurar, la gente vuelve a ingresar).
Los secretos de los dispositivos van cifrados; sin data/clave-cifrado.key no se pueden usar, así que ese archivo
también debe guardarse (aparte y en un lugar seguro).
"""
import gzip
import json
import logging
import os
import time
from pathlib import Path

from django.conf import settings

from core.rtdb import rtdb
from core.util import fecha_legible

log = logging.getLogger("aquaplants.respaldo")
EFIMEROS = {"sesiones", "sesiones_usuario", "relay"}
PREFIJO = "respaldo-"


def carpeta() -> Path:
    p = Path(settings.AQ["DATA_DIR"]) / "respaldos"
    p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p, 0o700)
    except OSError:
        pass
    return p


def listar():
    return sorted(carpeta().glob(f"{PREFIJO}*.json.gz"))


def _leer_base(con_mediciones):
    c = rtdb()
    datos = {}
    for nodo in c.claves(""):
        if nodo in EFIMEROS or (nodo == "mediciones" and not con_mediciones):
            continue
        if nodo == "mediciones":
            datos[nodo] = {sid: c.get(f"mediciones/{sid}", {}) for sid in c.claves("mediciones")}
        else:
            datos[nodo] = c.get(nodo, {})
    return datos


def crear(con_mediciones=True, conservar=14):
    """Crea el archivo de respaldo y borra los más antiguos. Devuelve (ruta, nodos, bytes)."""
    ahora = int(time.time() * 1000)
    datos = _leer_base(con_mediciones)
    meta = {"creado_en": ahora, "creado_en_legible": fecha_legible(ahora), "con_mediciones": con_mediciones, "nodos": sorted(datos)}
    ruta = carpeta() / f"{PREFIJO}{time.strftime('%Y%m%d-%H%M%S')}-{ahora % 1000:03d}.json.gz"
    tmp = ruta.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump({"_respaldo": meta, "datos": datos}, f, ensure_ascii=False)
    os.replace(tmp, ruta)
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass
    for viejo in listar()[:-max(1, conservar)]:
        viejo.unlink(missing_ok=True)
    log.info("Respaldo creado: %s (%d nodos)", ruta.name, len(datos))
    return ruta, len(datos), ruta.stat().st_size


def verificar(ruta):
    """Abre el archivo y comprueba que se pueda leer. Devuelve los metadatos."""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        d = json.load(f)
    if "_respaldo" not in d or "datos" not in d:
        raise ValueError("El archivo no es un respaldo de AquaPlants.")
    return d["_respaldo"], d["datos"]


def restaurar(ruta):
    """Reemplaza, nodo por nodo, lo guardado por el contenido del respaldo (no toca sesiones ni relé)."""
    meta, datos = verificar(ruta)
    c = rtdb()
    for nodo, valor in datos.items():
        if nodo == "mediciones":
            for sid, med in valor.items():
                c.set(f"mediciones/{sid}", med)
        else:
            c.set(nodo, valor)
    return meta, len(datos)


def respaldo_diario_pendiente(horas=24):
    if os.environ.get("AQ_RESPALDO_AUTOMATICO", "1") == "0":   # p. ej. en Render: su disco se borra en cada reinicio
        return False
    r = listar()
    return not r or time.time() - r[-1].stat().st_mtime > horas * 3600
