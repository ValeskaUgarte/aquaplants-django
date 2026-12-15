"""Cambios de datos que se aplican UNA sola vez a una base ya existente (la marca queda en `_migraciones/{nombre}`)."""
import logging

from core.rtdb import rtdb
from core.util import ahora_ms

log = logging.getLogger("aquaplants.migraciones")


def _pendientes():
    from core.management.commands.legibilizar_base import legibilizar
    from core.management.commands.seed_demo import ajustar_valores_cultivo, normalizar_escala
    return [("valores_cultivo_informe_v1", ajustar_valores_cultivo), ("base_legible_v1", legibilizar),
            ("escala_variables_v2", normalizar_escala), ("nombres_legibles_v2", lambda: legibilizar(con_mediciones=False))]


def nombres():
    """Las que una base recién sembrada ya cumple (la de nombres se aplica en el primer arranque, cuando ya existen los registros)."""
    return ["valores_cultivo_informe_v1", "base_legible_v1", "escala_variables_v2"]


def aplicar_pendientes(escribir=print):
    """Ejecuta las que faltan. Un fallo no impide que el servidor arranque (se reintenta en el próximo inicio)."""
    if not rtdb().get("usuarios"):
        return
    for nombre, fn in _pendientes():
        if rtdb().get(f"_migraciones/{nombre}"):
            continue
        try:
            escribir(f"[datos] Actualizando la base: {nombre} (solo se hace una vez)...")
            n = fn()
            rtdb().set(f"_migraciones/{nombre}", {"aplicada_en": ahora_ms(), "registros": n})
            escribir(f"[datos] Listo: {n} registros.")
        except Exception as e:  # noqa: BLE001
            log.exception("Migración %s falló", nombre)
            escribir(f"[datos] No se pudo aplicar {nombre}: {e}")


def refrescar_diccionario():
    from core import diccionario
    diccionario.actualizar()
