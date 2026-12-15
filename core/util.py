import re
import time
from datetime import datetime, timezone


def ahora_ms() -> int:
    return int(time.time() * 1000)


def clave_ms(ms: int) -> str:
    """Clave RTDB ordenable cronológicamente (13 dígitos)."""
    return f"{int(ms):013d}"


def iso_a_ms(texto):
    """ISO 8601 (con Z u offset) -> milisegundos Unix. Lanza ValueError si no es válida."""
    if not isinstance(texto, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:.]+(Z|[+-]\d{2}:\d{2})", texto):
        raise ValueError("fecha inválida")
    dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def ms_a_iso(ms) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def es_ms(x):
    """¿Parece un instante en milisegundos Unix (años 2014 a 2099)?"""
    return isinstance(x, int) and not isinstance(x, bool) and 1_400_000_000_000 <= x <= 4_100_000_000_000


def fecha_legible(ms):
    """ms -> «2026-11-23 01:25:00» en hora de Chile (así se ve la fecha en Firebase)."""
    from zoneinfo import ZoneInfo
    return datetime.fromtimestamp(ms / 1000, ZoneInfo("America/Santiago")).strftime("%Y-%m-%d %H:%M:%S")


# Lectura de registros con nombres nuevos (valor, estado_conexion, origen, medido_en) o con los antiguos (v, e, o, ts, conexion).
def med_valor(m):
    return m["valor"] if "valor" in m else m["v"]


def med_estado(m):
    return m.get("estado_conexion", m.get("e", "conectado"))


def med_origen(m, defecto=None):
    return m.get("origen", m.get("o", defecto))


def ult_ts(u):
    return u["medido_en"] if "medido_en" in u else u["ts"]


def ult_estado(u):
    return u.get("estado_conexion", u.get("conexion"))


def iso(ms):
    """ms -> ISO 8601, o None si no hay valor."""
    return ms_a_iso(ms) if ms else None


def distancia_m(lat1, lng1, lat2, lng2):
    """Distancia en metros entre dos coordenadas (fórmula de haversine)."""
    import math
    p1, p2, dp, dl = math.radians(lat1), math.radians(lat2), math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371000 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
