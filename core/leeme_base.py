"""Texto explicativo que se guarda en la propia base (nodo «_leeme») para quien abra la consola de Firebase."""

LEEME = {
    "_titulo": "AquaPlants: cómo leer esta base de datos",
    "fechas": "Todas las fechas legibles están en hora de Chile (America/Santiago) con formato AAAA-MM-DD HH:MM:SS. "
              "Cada instante se guarda dos veces: en milisegundos (para ordenar y consultar rápido) y en un campo hermano que termina en «_legible».",
    "mediciones": "mediciones/{sensor}/{instante en ms}: una lectura de un sensor. Campos: valor, estado_conexion (conectado o diferido), "
                  "origen (dispositivo, manual o semilla) y fecha_hora (la misma clave, escrita como fecha).",
    "ultima": "ultima/{sensor}: la última lectura de cada sensor (valor, medido_en y medido_en_legible, estado_conexion).",
    "ubicaciones": "ubicaciones/{dispositivo}/{instante}: posición GPS del dispositivo (lat, lng, precision en metros, origen, fecha_hora).",
    "usuarios": "usuarios/{id}: cuentas. rol = administrador, supervisor, encargado_cultivo, tecnico o cliente. La contraseña solo se guarda cifrada (hash).",
    "instalaciones": "instalaciones/{id}: lugares con cultivos (codigo, nombre, ubicacion). Si tiene propietario_id es el hogar de un cliente particular.",
    "cultivos": "cultivos/{id}: cada cultivo pertenece a una instalacion_id y tiene un solo dispositivo.",
    "dispositivos": "dispositivos/{id}: equipos AquaBrain (codigo, instalacion_id, cultivo_id, estado_conexion, ultima_comunicacion y su versión legible).",
    "sensores": "sensores/{id}: cada sensor de un dispositivo (codigo, tipo_sensor_id).",
    "tipos_sensor": "tipos_sensor/{codigo}: variable que mide (nombre, unidad, valor_min y valor_max permitidos).",
    "reglas": "reglas/{id}: regla de alerta (sensor_id, operador, umbral, severidad, activa).",
    "alertas": "alertas/{fecha_aleatorio}: alertas generadas (estado, problema, severidad, creada_en y su versión legible, bitácora).",
    "notificaciones": "notificaciones/{usuario}/{id}: bandeja de avisos de cada usuario.",
    "auditoria": "auditoria/{id}: registro encadenado de acciones (quién, qué y cuándo).",
}
