# Plan de mantención de AquaPlants / AquaBrain

Objetivo: que la solución siga funcionando, segura y útil después de la entrega, y que pueda crecer (más cultivos, más
clientes, dispositivos físicos reales) sin rehacerla. Todo lo que aquí se nombra existe en el proyecto o es una
actividad con responsable y frecuencia definidos.

## 1. Tipos de mantención

| Tipo | Qué cubre | Ejemplos en AquaPlants |
| --- | --- | --- |
| **Correctiva** | Arreglar errores | Alerta que no se resuelve, pantalla en blanco, dato mal convertido |
| **Preventiva** | Evitar fallas antes de que ocurran | Respaldos, revisión de la cadena de auditoría, pruebas automáticas, análisis de dependencias |
| **Adaptativa** | Seguir funcionando cuando cambia el entorno | Nuevas versiones de Python/Django, cambios en Firebase, nuevas versiones de Android, cambios de ley |
| **Evolutiva** | Agregar o mejorar funciones | Nuevo cultivo, nuevo tipo de sensor, lectura por Bluetooth, agregados por hora y por día |
| **De los equipos** | Cuidar el hardware AquaBrain | Calibración de sensores, limpieza de la sonda de pH/EC, revisión de conectividad |

## 2. Roles y responsabilidades

| Rol | Responsable de | Herramientas |
| --- | --- | --- |
| **Administrador del sistema** | Usuarios, dispositivos, reglas y parámetros; revisar alertas del sistema; ejecutar y guardar respaldos; verificar auditoría | Consola `/admin`, Administración, comandos `respaldo` y `restablecer_acceso` |
| **Desarrollador** | Corregir errores, actualizar dependencias, publicar versiones, mantener documentación y pruebas | Git, `python manage.py test core`, `pip-audit`, GitHub |
| **Técnico de servicio** | Visitas a terreno, calibración y reemplazo de sensores, atención de solicitudes | App Android, módulo de mantenciones y órdenes de trabajo |
| **Supervisor / encargado de cultivo** | Reportar fallas, reconocer y resolver alertas, pedir técnico | Web y app |
| **Cliente particular** | Pedir técnico, mantener sus equipos encendidos y con red | App y web |

## 3. Calendario de actividades

| Frecuencia | Actividad | Responsable | Cómo se hace / evidencia |
| --- | --- | --- | --- |
| Continua | Detección de dispositivos sin comunicación y de datos fuera de rango | Sistema | `core/monitor.py` genera alertas y eventos solos |
| Continua | Respaldo diario automático (se conservan los últimos 14) | Sistema | `core/respaldo.py`, carpeta `data/respaldos/` |
| Diaria | Revisar alertas abiertas y dispositivos sin comunicación | Administrador / encargado | Panel general |
| Semanal | Revisar eventos rechazados (firmas, datos erróneos) y alertas repetidas | Administrador | Pantalla de eventos y auditoría |
| Semanal | Copiar el último respaldo y `data/clave-cifrado.key` a un lugar seguro distinto del servidor | Administrador | Copia manual o programada; sin la clave los secretos de dispositivos no sirven |
| Mensual | **Verificar la cadena de auditoría** | Administrador | Pantalla «Auditoría» → verificación de integridad |
| Mensual | Análisis de vulnerabilidades de dependencias y actualización de parches | Desarrollador | `pip-audit`; luego pruebas automáticas |
| Mensual | **Probar una restauración** del último respaldo en un entorno aparte | Administrador | `python manage.py respaldo --verificar ARCHIVO` y restauración de prueba |
| Mensual | Revisar tamaño de la base y retención de históricos | Administrador | Parámetro `retencion_historicos_dias` (ver sección 6) |
| Trimestral | Calibración y limpieza de sensores de cada equipo | Técnico | Orden de trabajo de tipo «mantención» por equipo |
| Trimestral | Rotar secretos de dispositivos y revisar cuentas inactivas | Administrador | Administración → Dispositivos / Usuarios |
| Semestral | Actualización mayor de Python/Django/Android (Gradle) con pruebas completas | Desarrollador | Rama aparte, pull request, pruebas, accesibilidad |
| Semestral | Revisar umbrales por cultivo con un agrónomo o con el informe vigente | Administrador | `REFERENCIAS` en `seed_demo.py` y reglas en Administración |
| Anual | Revisión de normativa (datos personales, ciberseguridad) y de este plan | Administrador y desarrollador | `docs/normativas-estandares.md` |

## 4. Gestión de errores (correctiva)

1. **Registro**: cada falla se anota como *issue* en GitHub (o tarjeta Trello) con pasos para repetirla, rol afectado y captura.
2. **Clasificación y plazo objetivo**

| Severidad | Descripción | Plazo de respuesta | Plazo de solución |
| --- | --- | --- | --- |
| Crítica | Nadie puede ingresar, se pierden datos, falla de seguridad | 4 horas | 1 día hábil |
| Alta | Una función principal no sirve (ingesta, alertas, app en blanco) | 1 día hábil | 3 días hábiles |
| Media | Función secundaria o dato incorrecto con alternativa | 3 días hábiles | Próxima versión |
| Baja | Textos, estética, mejoras menores | Próxima revisión | Cuando haya espacio |

3. **Corrección** en una rama, con una prueba automática que reproduzca el error, revisión por otra persona y recién entonces se une a `main`.
4. **Cierre**: se registra en `CHANGELOG.md` y se avisa a quien reportó.

Ejemplos reales ya resueltos: cola local de 36.000 mediciones que dejaba todos los equipos «sin comunicación», confirmaciones de solución que se borraban al refrescar, valores de sensores con escala equivocada (migración `escala_variables_v2`) y la pantalla en blanco de la app por una constante duplicada.

## 5. Actualizaciones y control de cambios (preventiva y adaptativa)

* **Versionado**: números `MAYOR.MENOR.PARCHE` (SemVer). Parche = corrección; menor = función nueva compatible; mayor = cambio que exige actuar.
* **Ramas**: `main` siempre funcional; trabajo en ramas `fix/…` y `feat/…`; cambios por *pull request* revisado por otra persona.
* **Puerta de calidad antes de unir**: `python manage.py test core` sin fallas, `pip-audit` sin hallazgos y revisión de accesibilidad (`tools/auditoria_accesibilidad.js`) sin errores.
* **Migraciones de datos**: cualquier cambio en la forma de guardar datos se hace con una migración idempotente registrada en `_migraciones/` (ya aplican `valores_cultivo_informe_v1`, `base_legible_v1`, `escala_variables_v2`, `nombres_legibles_v2`); se ejecutan solas al iniciar y no repiten trabajo.
* **Dependencias**: versiones mínimas fijadas en `requirements.txt`; se actualiza un paquete a la vez y se prueba.
* **Aplicación Android**: la interfaz se copia desde `web/static`; cada versión web nueva requiere recompilar y publicar la app.

## 6. Escalabilidad y optimización (evolutiva)

| Punto de crecimiento | Situación actual | Acción prevista |
| --- | --- | --- |
| Servidor | Un solo servidor Django; en la nube, latencia a Firebase (p95 ≈ 1,7 s en la prueba de carga) | Desplegar Django en la misma región que Firebase; agrupar lecturas de reglas y catálogo en una sola escritura |
| Históricos largos | Consultas de 7 días devuelven las últimas 20.000 mediciones | Guardar agregados por hora y por día al registrar cada medición |
| Tamaño de la base | ≈15 MB por día con la simulación encendida | Fijar `retencion_historicos_dias`; pasar a un plan de pago si crece; exportar históricos antiguos con el respaldo |
| Más clientes particulares | Cada cliente tiene su instalación aislada | Revisar costos de Firebase por cliente; límites por IP y por dispositivo ya existen |
| Hardware real | Dispositivos simulados con el mismo protocolo firmado | Programar el ESP32 según `docs/api.md`; pausar la simulación |
| Nuevos cultivos / sensores | Valores por cultivo en `REFERENCIAS`; tipos de sensor en el catálogo | Agregar el cultivo y sus umbrales desde Administración; documentar la fuente |

## 7. Respaldo y recuperación (continuidad)

* **Qué se respalda**: todo el contenido de la base (usuarios, catálogo, mediciones, alertas, auditoría). No se respaldan sesiones abiertas ni el relé (son temporales).
* **Cuándo**: automáticamente cada 24 h mientras el servidor esté encendido, y a pedido con `python manage.py respaldo`.
* **Dónde**: `data/respaldos/respaldo-AAAAMMDD-HHMMSS-mmm.json.gz` (permisos solo del dueño). Se guardan los últimos 14.
* **Objetivos**: pérdida máxima de datos de 24 h (RPO) y recuperación en menos de 1 hora (RTO) si el respaldo y la clave están disponibles.
* **Restaurar**: `python manage.py respaldo --restaurar ARCHIVO --confirmar`. Las personas deben ingresar de nuevo.
* **Comprobar**: `python manage.py respaldo --verificar ARCHIVO` y la prueba mensual de restauración.
* **Importante**: el archivo `data/clave-cifrado.key` debe guardarse aparte; sin ella los secretos de los dispositivos y del segundo factor no se pueden descifrar.

## 8. Seguridad en la operación

* Revisar mensualmente cuentas y roles; desactivar usuarios que ya no corresponden.
* Rotar el secreto de un dispositivo si se pierde o se cambia de dueño (Administración → Dispositivos).
* `python manage.py restablecer_acceso` recupera el acceso del administrador sin tocar los datos.
* Ante un incidente: contener (desactivar cuenta o equipo), investigar con la auditoría, restaurar si hace falta, avisar a las personas afectadas y dejar el informe en el repositorio.

## 9. Indicadores de la mantención

| Indicador | Meta |
| --- | --- |
| Disponibilidad de dispositivos en línea | ≥ 95 % del tiempo |
| Alertas críticas sin atender | 0 al cierre del día |
| Pruebas automáticas aprobadas | 100 % antes de cada versión |
| Vulnerabilidades conocidas en dependencias | 0 |
| Respaldos verificados | Al menos 1 restauración de prueba al mes |
| Errores críticos resueltos dentro del plazo | 100 % |
| Cadena de auditoría | Siempre «íntegra» |

## 10. Recursos

* **Personas**: 1 administrador (≈2 h por semana), 1 desarrollador (≈4 h por mes más las versiones), 1 técnico por visita a terreno.
* **Infraestructura**: servidor de aplicación en la nube (pendiente de contratar), Firebase Realtime Database, repositorio en GitHub, tablero Trello.
* **Presupuesto**: las horas indicadas son una estimación del equipo y se ajustan con la experiencia real; el costo de Firebase y del servidor depende del volumen de datos.
