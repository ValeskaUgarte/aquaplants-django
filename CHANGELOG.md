# Historial de cambios

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) · Versionado: SemVer.

## [1.1.0] — Evaluación 4
### Agregado
- Cliente particular: cuenta propia con su equipo, alertas independientes y solicitud de técnico; cliente demo listo para usar.
- Valores y mediciones propios de cada cultivo (lechuga, albahaca, tomate cherry, frutilla) según el informe, con unidades correctas.
- Base de datos legible: fecha y hora en cada registro, nombres completos de campos, nombres junto a cada código, `_diccionario` y `_leeme`.
- Respaldo y restauración de la base (`python manage.py respaldo`), con respaldo diario automático.
- Descargar mis datos y eliminar mi cuenta (Ley 19.628 / 21.719).
- Nombre y rol de la persona en la barra superior (web y app); botones de simulación quedan marcados.
- Auditoría de accesibilidad automatizada (`tools/auditoria_accesibilidad.js`).
- Documentación: plan de mantención, normativas y estándares, guion de demostración y defensa.
### Corregido
- App móvil en blanco por una constante declarada dos veces.
- Contraste de colores insuficiente en estados y en la cabecera de la app; lista de indicadores mal formada.
- Valores de sensores con escala equivocada en bases ya existentes (migración `escala_variables_v2`).
- Cadena de auditoría: ya no considera los campos solo de lectura (`*_legible`).
### Cambiado
- Migraciones de datos automáticas al iniciar el servidor, registradas en `_migraciones/`.

## [1.0.0] — Evaluación 3
- Implementación completa: ingesta firmada, alertas, monitor, roles, relé por Firebase, app Android, auditoría, pruebas automáticas.
