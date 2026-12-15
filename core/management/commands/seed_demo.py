"""Datos de demostración en Firebase RTDB. TODO es simulado (referencia pedagógica, no son datos reales de AquaPlants).

Regla del proyecto: UN DISPOSITIVO POR CULTIVO. Cada cultivo tiene su dispositivo AquaBrain, sus plantas, sus niveles
de operación y sus propias reglas de alerta (una lechuga y un tomate no necesitan el mismo caudal ni los mismos nutrientes).

Solo siembra si la base está vacía. Las contraseñas se generan al azar (no hay credenciales por defecto) y se guardan en
data/credenciales-demo.txt; los secretos de los dispositivos virtuales, en data/dispositivos-demo.json.
"""
import json
import math
import os
import random
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from core import acceso, repo, seguridad
from core.leeme_base import LEEME
from core.rtdb import rtdb
from core.util import ahora_ms, clave_ms

# código, nombre, unidad, límite mínimo, límite máximo de validación
TIPOS = [
    ("caudal", "Caudal", "L/min", 0, None),
    ("consumo_hidrico", "Consumo hídrico", "mL/planta/día", 0, None),
    ("nutrientes", "Nutrientes (conductividad EC)", "mS/cm", 0, None),
    ("fotoperiodo", "Fotoperiodo", "h", 0, 24),
    ("parametro_cultivo", "Parámetro de cultivo", "u", None, None),
    # sensores ampliados: agua, luz, nutrientes por elemento, pH y gases contaminantes
    ("nivel_agua", "Nivel de agua", "%", 0, 100),
    ("luz_intensidad", "Intensidad de luz (PPFD)", "µmol/m²/s", 0, None),
    ("nitrogeno", "Nitrógeno (N)", "mg/L", 0, None),
    ("fosforo", "Fósforo (P)", "mg/L", 0, None),
    ("potasio", "Potasio (K)", "mg/L", 0, None),
    ("ph", "pH de la solución", "pH", 0, 14),
    ("co2", "CO₂ ambiental", "ppm", 0, None),
    ("amoniaco", "Amoníaco (NH₃)", "ppm", 0, None),
    ("temperatura", "Temperatura de la solución", "°C", -10, 60),
    # sensores del prototipo AquaBrain analizado en el ES1 (AHT10: temperatura y humedad del ambiente)
    ("humedad", "Humedad ambiental", "%", 0, 100),
    ("temperatura_ambiente", "Temperatura ambiente", "°C", -20, 60),
]
SENSORES = [("CAU1", "caudal"), ("CON1", "consumo_hidrico"), ("NUT1", "nutrientes"), ("FOT1", "fotoperiodo"), ("PAR1", "parametro_cultivo"),
            ("NIV1", "nivel_agua"), ("LUZ1", "luz_intensidad"), ("NIT1", "nitrogeno"), ("FOS1", "fosforo"), ("POT1", "potasio"),
            ("PH1", "ph"), ("CO21", "co2"), ("NH31", "amoniaco"), ("TEM1", "temperatura"),
            ("HUM1", "humedad"), ("TAM1", "temperatura_ambiente")]
# Ubicación de cada instalación (RF-01: nombre y ubicación).
UBICACIONES = {"INV-NORTE": "Sector norte, invernadero 1 (simulado)", "INV-SUR": "Sector sur, invernadero 2 (simulado)"}

# ---------------------------------------------------------------------------------------------------------------------------------
# Valores de referencia por cultivo, tomados del informe «Evaluación 3: Implementación» (tablas 12 a 15, con sus fuentes allí citadas).
# Cada entrada es un rango (mínimo, máximo) o un valor único. Cuando el informe da un solo valor, la banda de alerta se arma con una
# tolerancia explícita (TOLERANCIA); cuando da dos etapas (frutilla: vegetativo y fructificación) se usa el rango que cubre ambas.
# Dejó de usarse el genérico que era igual para todos. Quedan aparte, solo como simulación (el informe lo dice así): el caudal en L/min,
# el amoníaco, el CO₂ y el nivel del estanque, porque dependen del diseño del sistema y no de la especie.
REFERENCIAS = {
    "Lechuga": {"ph": (5.0, 7.0), "ec": (1.5, 2.5), "t_solucion": (18, 25), "t_ambiente": (18, 27), "humedad": (45, 80), "fotoperiodo": (14, 17),
                "ppfd": (150, 250), "n": 200, "p": 50, "k": 300, "consumo": 87.5},                       # consumo: referencia 75–100 mL/planta/día
    "Albahaca": {"ph": (5.5, 6.5), "ec": (1.1, 1.6), "t_solucion": (18, 24), "t_ambiente": (18, 30), "humedad": (50, 85), "fotoperiodo": 16,
                 "ppfd": (80, 250), "n": 210, "p": 80, "k": 275, "consumo": 502},                         # 502: máximo diario informado (días 42–48)
    "Tomate cherry": {"ph": (5.5, 6.5), "ec": (1.6, 4.2), "t_solucion": (18, 27), "t_ambiente": None, "humedad": (50, 80), "fotoperiodo": 15,
                      "ppfd": (50, 200), "n": 225, "p": 50, "k": 321, "consumo": 685.4},                  # EC: 1,6 vegetativo a 4,2 fructificación (formulación citada); consumo 603,2–767,6
    "Frutilla": {"ph": 6.0, "ec": (1.8, 2.0), "t_solucion": (18, 30), "t_ambiente": (18, 30), "humedad": (40, 80), "fotoperiodo": (12, 16),
                 "ppfd": (115, 350), "n": (182, 207), "p": (65, 82), "k": (184, 301), "consumo": 215.9},  # N, P, K: de fructificación a vegetativo
}
TOLERANCIA = {"ph": 0.5, "fotoperiodo": 2, "nutriente_relativa": 0.20}      # solo cuando el informe da un valor único
CAUDAL = {"Lechuga": 2.0, "Albahaca": 2.4, "Tomate cherry": 3.2, "Frutilla": 2.2}      # L/min: solo simulación (depende del diseño del sistema)
# Variación normal de cada lectura (onda lenta, azar) como fracción del valor: las que tienen una banda angosta varían menos.
RUIDO = {"ph": (0.02, 0.01), "nutrientes": (0.03, 0.02), "fotoperiodo": (0.04, 0.02), "nitrogeno": (0.04, 0.02), "fosforo": (0.04, 0.02), "potasio": (0.04, 0.02)}


def ruido(tipo):
    return RUIDO.get(tipo, (0.08, 0.04))


def _banda(v, abs_=0.0, rel=0.0):
    if isinstance(v, tuple):
        return v
    d = abs_ or v * rel
    return (round(v - d, 2), round(v + d, 2))


def _medio(r):
    return round((r[0] + r[1]) / 2, 2) if isinstance(r, tuple) else r


def ficha_cultivo(nombre):
    """Niveles normales y bandas de alerta de un cultivo a partir de REFERENCIAS."""
    ref = REFERENCIAS[nombre]
    rangos = {"ph": _banda(ref["ph"], TOLERANCIA["ph"]), "ec": ref["ec"], "t_solucion": ref["t_solucion"], "t_ambiente": ref["t_ambiente"], "humedad": ref["humedad"],
              "fotoperiodo": _banda(ref["fotoperiodo"], TOLERANCIA["fotoperiodo"]), "ppfd": ref["ppfd"],
              **{k: _banda(ref[k], rel=TOLERANCIA["nutriente_relativa"]) for k in ("n", "p", "k")}}
    return {"caudal": CAUDAL[nombre], "consumo_hidrico": ref["consumo"], "nutrientes": _medio(rangos["ec"]), "fotoperiodo": _medio(rangos["fotoperiodo"]),
            "parametro_cultivo": _medio(rangos["ph"]), "nivel_agua": 80, "luz_intensidad": _medio(rangos["ppfd"]), "nitrogeno": _medio(rangos["n"]),
            "fosforo": _medio(rangos["p"]), "potasio": _medio(rangos["k"]), "ph": _medio(rangos["ph"]), "co2": 750, "amoniaco": 2.0,
            "temperatura": _medio(rangos["t_solucion"]), "humedad": _medio(rangos["humedad"]),
            "temperatura_ambiente": _medio(rangos["t_ambiente"]) if rangos["t_ambiente"] else 22.0, "rangos": rangos}


# Instalación -> cultivos (los niveles salen de ficha_cultivo).
INSTALACIONES = [
    ("INV-NORTE", "Invernadero Norte", "Módulo de hojas verdes y aromáticas", [
        {"nombre": "Lechuga", "descripcion": "Lactuca sativa (variedad costina)", "dispositivo": "AQB-01",
         "plantas": ["Lechuga costina 1", "Lechuga costina 2", "Lechuga costina 3", "Lechuga costina 4"], "niveles": ficha_cultivo("Lechuga")},
        {"nombre": "Albahaca", "descripcion": "Ocimum basilicum", "dispositivo": "AQB-02",
         "plantas": ["Albahaca genovesa 1", "Albahaca genovesa 2", "Albahaca genovesa 3"], "niveles": ficha_cultivo("Albahaca")},
    ]),
    ("INV-SUR", "Invernadero Sur", "Módulo de cultivos de fruto", [
        {"nombre": "Tomate cherry", "descripcion": "Solanum lycopersicum var. cerasiforme", "dispositivo": "AQB-03",
         "plantas": ["Tomate cherry 1", "Tomate cherry 2", "Tomate cherry 3"], "niveles": ficha_cultivo("Tomate cherry")},
        {"nombre": "Frutilla", "descripcion": "Fragaria × ananassa", "dispositivo": "AQB-04",
         "plantas": ["Frutilla albión 1", "Frutilla albión 2", "Frutilla albión 3"], "niveles": ficha_cultivo("Frutilla")},
    ]),
]


def niveles_completos(n):
    """Niveles normales de TODOS los sensores de un cultivo. Los que falten se derivan de los demás (compatibilidad con cultivos creados a mano)."""
    por_defecto = {"nivel_agua": 80, "luz_intensidad": round(n["fotoperiodo"] * 1.6, 1), "nitrogeno": round(n["nutrientes"] * 0.22),
                   "fosforo": round(n["nutrientes"] * 0.07), "potasio": round(n["nutrientes"] * 0.30), "ph": n["parametro_cultivo"],
                   "co2": 750, "amoniaco": 2.0, "temperatura": 21.0, "humedad": 65, "temperatura_ambiente": 20.0}
    return {**por_defecto, **n}


def _rangos_por_defecto(n):
    """Cultivos sin ficha (creados a mano): bandas alrededor del nivel normal, como antes."""
    return {"ph": (round(n["ph"] - 0.8, 1), round(n["ph"] + 0.8, 1)), "ec": (round(n["nutrientes"] * 0.75, 2), round(n["nutrientes"] * 1.25, 2)),
            "t_solucion": (15, 27), "t_ambiente": (None, 32), "humedad": (40, 85), "fotoperiodo": (n["fotoperiodo"] - 4, n["fotoperiodo"] + 4),
            "ppfd": (round(n["luz_intensidad"] * 0.6, 1), round(n["luz_intensidad"] * 1.5, 1)), "n": (round(n["nitrogeno"] * 0.7), None),
            "p": (round(n["fosforo"] * 0.7), None), "k": (round(n["potasio"] * 0.7), None)}


def _reglas_del_cultivo(nombre, niveles):
    """Umbrales propios del cultivo (sensor, nombre, operador, umbral[, severidad]). Salen de la ficha del informe (niveles["rangos"]):
    «bajo» es el mínimo del rango y «alto» el máximo. Si una variable no tiene rango en el informe (tomate: temperatura ambiente) no genera
    alerta de ese lado. Los niveles de agua ≤10 % y ≤5 % son los de la app de prueba AquaBrain_2026 analizada en el ES1; el caudal, el
    amoníaco, el CO₂ y el nivel del estanque son operacionales (no dependen de la especie)."""
    n = niveles_completos(niveles)
    g = n.get("rangos") or _rangos_por_defecto(n)
    lista = [("CAU1", f"{nombre}: caudal bajo", "<", round(n["caudal"] * 0.6, 2)),
             ("CAU1", f"{nombre}: caudal alto", ">", round(n["caudal"] * 1.6, 2)),
             ("NUT1", f"{nombre}: nutrientes bajos", "<", g["ec"][0]),
             ("NUT1", f"{nombre}: nutrientes altos", ">", g["ec"][1]),
             ("FOT1", f"{nombre}: exceso de luz", ">", g["fotoperiodo"][1]),
             ("FOT1", f"{nombre}: pocas horas de luz", "<", g["fotoperiodo"][0]),
             ("NIV1", f"{nombre}: nivel de agua bajo", "<", 40),
             ("NIV1", f"{nombre}: exceso de agua (desborde)", ">", 95),
             ("NIV1", f"{nombre}: nivel de agua crítico (≤10 %)", "<=", 10, "advertencia"),
             ("NIV1", f"{nombre}: emergencia de agua (≤5 %)", "<=", 5, "emergencia"),
             ("LUZ1", f"{nombre}: falta de luz solar", "<", g["ppfd"][0]),
             ("LUZ1", f"{nombre}: exceso de luz solar", ">", g["ppfd"][1]),
             ("NIT1", f"{nombre}: falta de nitrógeno (N)", "<", g["n"][0]),
             ("FOS1", f"{nombre}: falta de fósforo (P)", "<", g["p"][0]),
             ("POT1", f"{nombre}: falta de potasio (K)", "<", g["k"][0]),
             ("PH1", f"{nombre}: pH demasiado ácido", "<", g["ph"][0]),
             ("PH1", f"{nombre}: pH demasiado alcalino", ">", g["ph"][1]),
             ("CO21", f"{nombre}: gas contaminante CO₂ alto", ">", 1200),
             ("NH31", f"{nombre}: gas contaminante amoníaco alto", ">", 10),
             ("TEM1", f"{nombre}: temperatura de la solución alta", ">", g["t_solucion"][1]),
             ("TEM1", f"{nombre}: temperatura de la solución baja", "<", g["t_solucion"][0]),
             ("HUM1", f"{nombre}: humedad ambiental baja", "<", g["humedad"][0]),
             ("HUM1", f"{nombre}: humedad ambiental alta", ">", g["humedad"][1]),
             ("TAM1", f"{nombre}: riesgo de helada (temperatura ambiente baja)", "<", 5, "emergencia")]
    if g["t_ambiente"] and g["t_ambiente"][1] is not None:
        lista.insert(-1, ("TAM1", f"{nombre}: temperatura ambiente alta", ">", g["t_ambiente"][1]))
    return lista


def sembrar():
    """Escribe todo el catálogo y 24 h de histórico. Devuelve (credenciales, dispositivos_para_el_simulador)."""
    ahora = ahora_ms()
    mapa = {f"parametros/{k}": {"valor": v[0]} for k, v in repo.PARAMETROS_INICIALES.items()}
    mapa["_leeme"] = LEEME
    from core.migraciones import nombres
    mapa.update({f"_migraciones/{n}": {"aplicada_en": ahora, "registros": 0} for n in nombres()})        # una base nueva ya nace con todo aplicado
    nombres, unidades = {}, {}
    for codigo, nombre, unidad, vmin, vmax in TIPOS:
        mapa[f"tipos_sensor/{codigo}"] = {"codigo": codigo, "nombre": nombre, "tipo_variable": codigo, "unidad": unidad,
                                          **({"valor_min": vmin} if vmin is not None else {}), **({"valor_max": vmax} if vmax is not None else {})}
        nombres[codigo], unidades[codigo] = nombre, unidad

    dispositivos_demo, contadores, ids_inst = [], {}, {}
    for k, (codigo_inst, nombre_inst, desc_inst, cultivos) in enumerate(INSTALACIONES):
        iid = repo.nuevo_id()
        ids_inst[codigo_inst] = iid
        mapa[f"instalaciones/{iid}"] = {"codigo": codigo_inst, "nombre": nombre_inst, "descripcion": desc_inst, "activa": True,
                                        "ubicacion": UBICACIONES.get(codigo_inst, ""), "creada_en": ahora}
        for c in cultivos:
            cid, did, secreto = repo.nuevo_id(), repo.nuevo_id(), seguridad.token_aleatorio(32)
            mapa[f"cultivos/{cid}"] = {"instalacion_id": iid, "nombre": c["nombre"], "descripcion": c["descripcion"], "activo": True}
            for p, nombre_planta in enumerate(c["plantas"], 1):
                mapa[f"plantas/{repo.nuevo_id()}"] = {"cultivo_id": cid, "codigo": f"P{p}", "nombre": nombre_planta, "activa": True}
            mapa[f"dispositivos/{did}"] = {
                "instalacion_id": iid, "cultivo_id": cid, "codigo": c["dispositivo"], "nombre": f"AquaBrain · {c['nombre']}",
                "secreto_cif": seguridad.cifrar(secreto, f"dispositivo:{did}"), "activo": True, "estado_conexion": "en_linea",
                "ultima_comunicacion": ahora, "calidad_enlace": 85, "creado_en": ahora}
            sensores_sim, ids_sensor = [], {}
            for cod, tipo in SENSORES:
                sid = repo.nuevo_id()
                ids_sensor[cod] = sid
                mapa[f"sensores/{sid}"] = {"dispositivo_id": did, "tipo_sensor_id": tipo, "codigo": cod,
                                           "nombre": f"{nombres[tipo]} · {c['nombre']}", "activo": True}
                base = niveles_completos(c["niveles"])[tipo]
                sensores_sim.append({"id_sensor": cod, "tipo_variable": tipo, "unidad": unidades[tipo], "base": base})
                valor = base
                for m in range(144):                                   # 24 h, una medición cada 10 min
                    t = ahora - 300_000 - 600_000 * (143 - m)
                    a_, j_ = ruido(tipo)
                    valor = base * (1 + math.sin((m + k * 7) / 14) * a_ + (random.random() - 0.5) * j_)
                    mapa[f"mediciones/{sid}/{clave_ms(t)}"] = {"valor": round(valor, 3), "estado_conexion": "conectado", "origen": "semilla"}
                    hora = datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y%m%d%H")
                    contadores[(iid, hora)] = contadores.get((iid, hora), 0) + 1
                mapa[f"ultima/{sid}"] = {"medido_en": ahora - 300_000, "valor": round(valor, 3), "estado_conexion": "conectado"}
            for cod_sensor, nombre_regla, op, umbral, *sev in _reglas_del_cultivo(c["nombre"], c["niveles"]):
                mapa[f"reglas/{repo.nuevo_id()}"] = {"nombre": nombre_regla, "sensor_id": ids_sensor[cod_sensor], "operador": op,
                                                     "umbral": umbral, "activa": True, **({"severidad": sev[0]} if sev else {})}
            dispositivos_demo.append({"id_sistema": codigo_inst, "id_dispositivo": c["dispositivo"], "secreto": secreto,
                                      "cultivo": c["nombre"], "sensores": sensores_sim})
    for (iid, hora), n in contadores.items():
        mapa[f"contadores/{iid}/{hora}"] = n

    claves = list(mapa)
    for i in range(0, len(claves), 1000):                              # lotes: una escritura atómica por cada 1000 rutas
        rtdb().update({c: mapa[c] for c in claves[i:i + 1000]})

    credenciales = []
    for email, nombre, rol, insts in [("admin@aquaplants.demo", "Administrador Demo", "administrador", []),
                                      ("supervisor@aquaplants.demo", "Supervisor Demo", "supervisor", []),
                                      ("encargado@aquaplants.demo", "Encargado Demo", "encargado_cultivo", ["INV-NORTE"]),
                                      ("tecnico@aquaplants.demo", "Técnico Demo (servicio técnico)", "tecnico", [])]:
        pw = acceso.clave_demo() or seguridad.generar_password_demo()
        repo.crear_usuario(email, nombre, rol, seguridad.hash_password(pw), [ids_inst[i] for i in insts])
        credenciales.append({"email": email, "rol": rol, "password": pw})
    repo.invalidar()
    return credenciales, dispositivos_demo


def completar_sensores():
    """Agrega, SIN borrar nada, los sensores y reglas nuevos (agua, luz, N-P-K, pH, gases) a una base ya sembrada.
    Idempotente: lo que ya existe no se repite. También actualiza data/dispositivos-demo.json para que la simulación los envíe.
    Devuelve cuántos registros agregó."""
    if not rtdb().get("usuarios"):
        return 0
    repo.invalidar("dispositivos", "sensores", "reglas", "tipos_sensor")
    por_codigo = {c["dispositivo"]: (c["nombre"], c["niveles"], k) for k, (_, _, _, cultivos) in enumerate(INSTALACIONES) for c in cultivos}
    info_tipo = {t[0]: t for t in TIPOS}
    tipos, sensores, reglas = rtdb().get("tipos_sensor") or {}, rtdb().get("sensores") or {}, rtdb().get("reglas") or {}
    ahora, mapa, agregados, contadores, sim = ahora_ms(), {}, 0, {}, {}
    for codigo, nombre, unidad, vmin, vmax in TIPOS:
        if codigo not in tipos:
            mapa[f"tipos_sensor/{codigo}"] = {"codigo": codigo, "nombre": nombre, "tipo_variable": codigo, "unidad": unidad,
                                              **({"valor_min": vmin} if vmin is not None else {}), **({"valor_max": vmax} if vmax is not None else {})}
            agregados += 1
    for iid_, inst in (rtdb().get("instalaciones") or {}).items():              # RF-01: ubicación de la instalación
        if isinstance(inst, dict) and not inst.get("ubicacion") and inst.get("codigo") in UBICACIONES:
            mapa[f"instalaciones/{iid_}/ubicacion"] = UBICACIONES[inst["codigo"]]
            agregados += 1
    for did, d in (rtdb().get("dispositivos") or {}).items():
        if not isinstance(d, dict) or d.get("codigo") not in por_codigo or not d.get("instalacion_id"):
            continue
        cultivo, niveles, k = por_codigo[d["codigo"]]
        niv, iid = niveles_completos(niveles), d["instalacion_id"]
        ids = {sv.get("codigo"): sid for sid, sv in sensores.items() if sv.get("dispositivo_id") == did}
        for cod, tipo in SENSORES:
            base = niv[tipo]
            if cod not in ids:
                sid = repo.nuevo_id()
                ids[cod] = sid
                mapa[f"sensores/{sid}"] = {"dispositivo_id": did, "tipo_sensor_id": tipo, "codigo": cod,
                                           "nombre": f"{info_tipo[tipo][1]} · {cultivo}", "activo": True}
                valor = base
                for m in range(144):                                   # 24 h de histórico, una medición cada 10 min
                    t = ahora - 300_000 - 600_000 * (143 - m)
                    a_, j_ = ruido(tipo)
                    valor = base * (1 + math.sin((m + k * 7) / 14) * a_ + (random.random() - 0.5) * j_)
                    mapa[f"mediciones/{sid}/{clave_ms(t)}"] = {"valor": round(valor, 3), "estado_conexion": "conectado", "origen": "semilla"}
                    hora = datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y%m%d%H")
                    contadores[(iid, hora)] = contadores.get((iid, hora), 0) + 1
                mapa[f"ultima/{sid}"] = {"medido_en": ahora - 300_000, "valor": round(valor, 3), "estado_conexion": "conectado"}
                agregados += 1
            sim.setdefault(d["codigo"], []).append({"id_sensor": cod, "tipo_variable": tipo, "unidad": info_tipo[tipo][2], "base": base})
        hechas = {(r.get("sensor_id"), r.get("nombre")) for r in reglas.values()}
        for cod_sensor, nombre_regla, op, umbral, *sev in _reglas_del_cultivo(cultivo, niveles):
            if (ids[cod_sensor], nombre_regla) not in hechas:
                mapa[f"reglas/{repo.nuevo_id()}"] = {"nombre": nombre_regla, "sensor_id": ids[cod_sensor], "operador": op,
                                                     "umbral": umbral, "activa": True, **({"severidad": sev[0]} if sev else {})}
                agregados += 1
    for (iid, hora), n in contadores.items():
        mapa[f"contadores/{iid}/{hora}"] = {".sv": {"increment": n}}
    claves = list(mapa)
    for i in range(0, len(claves), 1000):
        rtdb().update({c: mapa[c] for c in claves[i:i + 1000]})
    archivo = Path(settings.AQ["DATA_DIR"]) / "dispositivos-demo.json"
    if sim and archivo.exists():                                       # la simulación debe enviar también los sensores nuevos
        config = json.loads(archivo.read_text(encoding="utf-8"))
        cambio = False
        for dev in config:
            tengo = {x["id_sensor"] for x in dev.get("sensores", [])}
            for x in sim.get(dev.get("id_dispositivo"), []):
                if x["id_sensor"] not in tengo:
                    dev.setdefault("sensores", []).append(x)
                    cambio = True
        if cambio:
            archivo.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    repo.invalidar()
    return agregados


class Command(BaseCommand):
    help = "Crea datos de demostración en la base (solo si está vacía)."

    def handle(self, *args, **options):
        if rtdb().get("usuarios"):
            self.stdout.write("La base ya tiene datos: no se siembra de nuevo.")
            return
        credenciales, dispositivos = sembrar()
        carpeta = Path(settings.AQ["DATA_DIR"])
        for ruta, contenido in ((carpeta / "dispositivos-demo.json", json.dumps(dispositivos, indent=2, ensure_ascii=False)),
                                (carpeta / "credenciales-demo.txt",
                                 "".join(f"{c['rol']}\t{c['email']}\t{c['password']}\n" for c in credenciales))):
            ruta.write_text(contenido, encoding="utf-8")
            try:
                os.chmod(ruta, 0o600)
            except OSError:
                pass
        for vieja in (carpeta / "simulador-local").glob("cola-*.json"):      # colas de una siembra anterior: sus sensores ya no existen
            try:
                vieja.unlink()
            except OSError:
                pass
        self.stdout.write(self.style.SUCCESS("\n=== Credenciales de demostración ==="))
        for c in credenciales:
            self.stdout.write(f"{c['rol']:<18} {c['email']:<30} {c['password']}")
        self.stdout.write(f"\nTambién en {carpeta / 'credenciales-demo.txt'}")


# ------------------------------------------------------------------ actualización de una base ya sembrada con los valores del informe
# Niveles que usaba la versión anterior (genéricos), para convertir el histórico de las variables que cambiaron de unidad.
_ANTIGUOS = {"Lechuga": (700, 14), "Albahaca": (900, 16), "Tomate cherry": (1500, 14), "Frutilla": (1100, 12)}      # (nutrientes ppm, fotoperiodo h)
_CAMBIO_DE_UNIDAD = {"nutrientes": ("Nutrientes (conductividad EC)", "mS/cm"), "luz_intensidad": ("Intensidad de luz (PPFD)", "µmol/m²/s"),
                     "consumo_hidrico": ("Consumo hídrico", "mL/planta/día"), "nitrogeno": ("Nitrógeno (N)", "mg/L"),
                     "fosforo": ("Fósforo (P)", "mg/L"), "potasio": ("Potasio (K)", "mg/L")}
TIPOS_ESCALA = ("nutrientes", "luz_intensidad", "consumo_hidrico")          # los que cambiaron de unidad (la escala de sus valores cambió)


def normalizar_escala():
    """Corrige valores guardados en la escala antigua o mal convertida (p. ej. EC en 700 en vez de 2,0). Toma como referencia el nivel normal del
    cultivo y reescala solo los valores que quedan fuera de [¼, 4] veces ese nivel, por grupos (muy altos y muy bajos por separado). Los
    escenarios de falla (35 % a 240 %) quedan dentro y no se tocan. Idempotente."""
    c, tocados = rtdb(), 0
    repo.invalidar("dispositivos", "sensores")
    por_codigo = {x["dispositivo"]: niveles_completos(x["niveles"]) for _, _, _, cultivos in INSTALACIONES for x in cultivos}
    tipo_de = dict(SENSORES)
    sensores = c.get("sensores") or {}
    for did, d in (c.get("dispositivos") or {}).items():
        base = por_codigo.get(d.get("codigo")) if isinstance(d, dict) else None
        if not base:
            continue
        for sid, sen in sensores.items():
            tipo = tipo_de.get(sen.get("codigo"))
            if sen.get("dispositivo_id") != did or tipo not in TIPOS_ESCALA or not base.get(tipo):
                continue
            objetivo, mal, cursor = base[tipo], {"alto": [], "bajo": []}, ""
            while True:
                filas = c.rango(f"mediciones/{sid}", desde=cursor or None, primeros=5000)
                for k, v in filas:
                    x = v.get("valor", v.get("v")) if isinstance(v, dict) else None
                    if x is None or x <= 0:
                        continue
                    r = x / objetivo
                    if r > 4 or r < 0.25:
                        mal["alto" if r > 4 else "bajo"].append((k, x, "valor" if "valor" in v else "v"))
                if len(filas) < 5000:
                    break
                cursor = filas[-1][0] + "0"
            for grupo in mal.values():
                if not grupo:
                    continue
                valores = sorted(x for _, x, _ in grupo)
                factor = objetivo / valores[len(valores) // 2]
                cambios = {f"mediciones/{sid}/{k}/{campo}": round(x * factor, 3) for k, x, campo in grupo}
                claves = list(cambios)
                for i in range(0, len(claves), 1500):
                    c.update({k: cambios[k] for k in claves[i:i + 1500]})
                tocados += len(claves)
            x = (c.get(f"ultima/{sid}") or {}).get("valor")
            if x and not 0.25 <= x / objetivo <= 4:
                c.update({f"ultima/{sid}/valor": round(objetivo, 3)})
                tocados += 1
    return tocados


def ajustar_valores_cultivo():
    """Pone en una base YA sembrada los valores de referencia del informe: unidades de las variables, umbrales de cada cultivo y niveles que
    envía la simulación. El histórico de nutrientes (ahora EC), luz (ahora PPFD) y consumo (ahora mL/planta/día) se convierte a la nueva escala.
    Idempotente. Devuelve cuántos registros tocó."""
    if not rtdb().get("usuarios"):
        return 0
    repo.invalidar("dispositivos", "sensores", "reglas", "tipos_sensor", "cultivos")
    c, tocados, mapa = rtdb(), 0, {}
    tipos = c.get("tipos_sensor") or {}
    for codigo, (nombre, unidad) in _CAMBIO_DE_UNIDAD.items():
        if codigo in tipos and (tipos[codigo].get("unidad") != unidad or tipos[codigo].get("nombre") != nombre):
            mapa[f"tipos_sensor/{codigo}/unidad"], mapa[f"tipos_sensor/{codigo}/nombre"] = unidad, nombre
            tocados += 1
    sensores, reglas = c.get("sensores") or {}, c.get("reglas") or {}
    por_codigo = {x["dispositivo"]: (x["nombre"], x["niveles"]) for _, _, _, cultivos in INSTALACIONES for x in cultivos}
    config = {}
    for did, d in (c.get("dispositivos") or {}).items():
        if not isinstance(d, dict) or d.get("codigo") not in por_codigo:
            continue
        cultivo, niv = por_codigo[d["codigo"]]
        base = niveles_completos(niv)
        ids = {s.get("codigo"): sid for sid, s in sensores.items() if s.get("dispositivo_id") == did}
        for cod, tipo in SENSORES:
            sid = ids.get(cod)
            if not sid:
                continue
            nombre_tipo = (_CAMBIO_DE_UNIDAD.get(tipo) or (None,))[0]
            if nombre_tipo and sensores[sid].get("nombre", "").split(" · ")[0] != nombre_tipo:
                mapa[f"sensores/{sid}/nombre"] = f"{nombre_tipo} · {cultivo}"
                tocados += 1
            config[(d["codigo"], cod)] = (tipo, base[tipo])
        existentes = {(r.get("sensor_id"), r.get("nombre")): rid for rid, r in reglas.items()}
        nuevas = {}
        for cod_sensor, nombre_regla, op, umbral, *sev in _reglas_del_cultivo(cultivo, niv):
            sid = ids.get(cod_sensor)
            if not sid:
                continue
            nuevas[(sid, nombre_regla)] = True
            rid = existentes.get((sid, nombre_regla))
            if rid:
                r = reglas[rid]
                if r.get("umbral") != umbral or r.get("operador") != op or not r.get("activa", True):
                    mapa[f"reglas/{rid}/umbral"], mapa[f"reglas/{rid}/operador"], mapa[f"reglas/{rid}/activa"] = umbral, op, True
                    tocados += 1
            else:
                mapa[f"reglas/{repo.nuevo_id()}"] = {"nombre": nombre_regla, "sensor_id": sid, "operador": op, "umbral": umbral, "activa": True,
                                                     **({"severidad": sev[0]} if sev else {})}
                tocados += 1
        for (sid, nombre_regla), rid in existentes.items():              # reglas del cultivo que el informe no respalda (sin fuente): no deben alertar
            if sid in ids.values() and nombre_regla.startswith(f"{cultivo}: ") and (sid, nombre_regla) not in nuevas and reglas[rid].get("activa", True):
                mapa[f"reglas/{rid}/activa"] = False
                tocados += 1
    claves = list(mapa)
    for i in range(0, len(claves), 1000):
        c.update({k: mapa[k] for k in claves[i:i + 1000]})
    archivo = Path(settings.AQ["DATA_DIR"]) / "dispositivos-demo.json"          # la simulación envía los niveles de cada cultivo
    if archivo.exists():
        cfg, cambio = json.loads(archivo.read_text(encoding="utf-8")), False
        for dev in cfg:
            for x in dev.get("sensores", []):
                nuevo = config.get((dev.get("id_dispositivo"), x.get("id_sensor")))
                if nuevo and (x.get("base") != nuevo[1] or x.get("unidad") != (_CAMBIO_DE_UNIDAD.get(nuevo[0]) or (0, x.get("unidad")))[1]):
                    x["base"] = nuevo[1]
                    if nuevo[0] in _CAMBIO_DE_UNIDAD:
                        x["unidad"] = _CAMBIO_DE_UNIDAD[nuevo[0]][1]
                    cambio = True
        if cambio:
            archivo.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
            tocados += 1
    if tocados:
        for vieja in (Path(settings.AQ["DATA_DIR"]) / "simulador-local").glob("cola-*.json"):      # mediciones en cola con las unidades antiguas
            try:
                vieja.unlink()
            except OSError:
                pass
    repo.invalidar()
    return tocados + normalizar_escala()
