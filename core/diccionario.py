"""Nodo `_diccionario`: traduce cada código de Firebase a su nombre claro, para quien lea la base en la consola.
Ejemplo: _diccionario/sensores/02571c55… = «Nivel de agua · Lechuga [AQB-01]»."""
from core import repo
from core.rtdb import nombre_de, rtdb

COLECCIONES = ("instalaciones", "cultivos", "dispositivos", "sensores", "plantas", "usuarios", "equipos")


def construir():
    repo.invalidar()
    salida = {}
    for col in COLECCIONES:
        filas = repo.col(col) if col != "equipos" else (rtdb().get("equipos") or {})
        if col == "equipos":
            filas = {k: v for k, v in filas.items() if isinstance(v, dict)}
        salida[col] = {i: (nombre_de(col, i) if col != "equipos" else f"{r.get('nombre', '')} ({r.get('plataforma', '')})") or i for i, r in filas.items()}
        if col == "usuarios":
            salida[col] = {i: f"{salida[col][i]} · {filas[i].get('email', '')}" for i in filas}
    salida["_ayuda"] = "Cada código de las otras secciones (por ejemplo mediciones/{sensor}/…) se traduce aquí a su nombre."
    return salida


def actualizar():
    try:
        rtdb().set("_diccionario", construir())
    except Exception:  # noqa: BLE001
        pass
