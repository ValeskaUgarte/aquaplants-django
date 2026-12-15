"""Deja legible una base YA existente: agrega fechas y horas, y reemplaza los nombres abreviados (v, e, o, ts, p, conexion) por nombres completos.

No borra datos ni cambia valores. Se puede repetir sin problema (solo toca lo que falta).
Uso:  python manage.py legibilizar_base
"""
from django.core.management.base import BaseCommand

from core.leeme_base import LEEME
from core.rtdb import anotar_fechas, rtdb
from core.util import es_ms

OMITIR = {"relay", "mediciones", "_leeme", "_diccionario", "_migraciones"}


def _medicion_nueva(v):
    if "valor" in v and "origen" in v and "fecha_hora" in v:
        return None
    return {"valor": v["valor"] if "valor" in v else v.get("v"), "estado_conexion": v.get("estado_conexion", v.get("e", "conectado")),
            "origen": v.get("origen", v.get("o") or "dispositivo")}


def _lote(c, mapa, tamano=1500):
    claves = list(mapa)
    for i in range(0, len(claves), tamano):
        c.update({k: mapa[k] for k in claves[i:i + tamano]})
    return len(claves)


def legibilizar(con_mediciones=True):
    """Agrega fecha y hora legibles y nombres completos a todo lo ya guardado. Devuelve cuántos registros tocó."""
    c, cambios = rtdb(), 0
    # 1) mediciones (lo más voluminoso): sensor por sensor, en páginas
    for sid in (c.claves("mediciones") if con_mediciones else []):
        cursor = ""
        while True:
            filas = c.rango(f"mediciones/{sid}", desde=cursor or None, primeros=5000)
            if not filas:
                break
            mapa = {}
            for k, v in filas:
                if not isinstance(v, dict):
                    continue
                nuevo = _medicion_nueva(v)
                if nuevo is not None:
                    mapa[f"mediciones/{sid}/{k}"] = nuevo
            cambios += _lote(c, mapa)
            if len(filas) < 5000:
                break
            cursor = filas[-1][0] + "0"
    # 2) última lectura y ubicaciones: nombres completos
    mapa = {}
    for sid, u in (c.get("ultima") or {}).items():
        if isinstance(u, dict) and "ts" in u:
            mapa[f"ultima/{sid}"] = {"medido_en": u["ts"], "valor": u.get("valor"), "estado_conexion": u.get("conexion", "conectado")}
    for did, puntos in (c.get("ubicaciones") or {}).items():
        for k, v in (puntos or {}).items():
            if isinstance(v, dict) and ("p" in v or "o" in v):
                mapa[f"ubicaciones/{did}/{k}"] = {"lat": v.get("lat"), "lng": v.get("lng"), "precision": v.get("precision", v.get("p")),
                                                  "origen": v.get("origen", v.get("o"))}
    cambios += _lote(c, mapa)
    # 3) el resto de las colecciones: fecha legible junto a cada instante
    for coleccion in c.claves(""):
        if coleccion in OMITIR:
            continue
        datos = c.get(coleccion)
        if not isinstance(datos, dict):
            continue
        mapa = {}
        for k, v in datos.items():
            if isinstance(v, dict):
                nuevo = anotar_fechas({f"{coleccion}/{k}": v})[f"{coleccion}/{k}"]
                if nuevo != v:
                    mapa[f"{coleccion}/{k}"] = nuevo
        cambios += _lote(c, mapa)
    c.set("_leeme", LEEME)
    from core import diccionario
    diccionario.actualizar()
    return cambios


class Command(BaseCommand):
    help = "Agrega fecha y hora legibles y nombres completos a los datos ya guardados en la base."

    def handle(self, *args, **options):
        cambios = legibilizar()
        self.stdout.write(self.style.SUCCESS(f"Listo: {cambios} registros actualizados. Ahora la consola de Firebase muestra fechas y nombres completos."))
