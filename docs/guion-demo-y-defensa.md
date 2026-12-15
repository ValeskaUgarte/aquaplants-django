# Guion de demostración y defensa

Duración sugerida: 12 a 15 minutos de demostración + preguntas. Cada paso dice qué mostrar, qué decir y qué criterio de la rúbrica cubre.

## Antes de empezar (5 minutos antes)
1. `python manage.py runserver` y esperar el mensaje con las direcciones. Las claves están en `data/credenciales-demo.txt`.
2. Abrir en el navegador: la web (administrador) y, en otra ventana angosta, `/movil` (encargado). Tener Firebase abierto en otra pestaña.
3. Tener el teléfono con la app instalada o el emulador listo.
4. Plan B si no hay internet: el sistema arranca en modo local sin Firebase (mismo código).

## Demostración (flujo recomendado)
| # | Qué hacer | Qué decir | Criterio |
| --- | --- | --- | --- |
| 1 | Ingresar como **administrador**. Mostrar nombre y rol en la barra superior | «Cada persona ve quién es y qué rol tiene» | Funcionalidad |
| 2 | Panel general: instalaciones → cultivos → dispositivo, lecturas en vivo | «Un dispositivo por cultivo; cada cultivo tiene sus propios valores del informe» | Funcionalidad / Propuesta de valor |
| 3 | Abrir un cultivo (lechuga y luego tomate) y mostrar umbrales distintos en el histórico | «Los umbrales salen del informe: pH, EC, temperatura, humedad, luz» | Funcionalidad |
| 4 | **Simulación**: provocar «falta de nutrientes» (el botón queda marcado) | «La simulación usa el mismo protocolo firmado que un dispositivo real» | Funcionalidad |
| 5 | Ver la alerta aparecer; ingresar como **encargado** en `/movil`, reconocerla y dar la solución | «Estados: activa → reconocida → resuelta; se resuelve sola al normalizarse» | Funcionalidad |
| 6 | Cortar la red del dispositivo y mostrar «sin comunicación» y luego la reconexión con datos diferidos | «Cola local, reintentos, sin duplicados» | Funcionalidad / Resultados |
| 7 | Entrar como **cliente** (`cliente@aquaplants.demo`): solo ve lo suyo y pide un técnico | «Un cliente particular es independiente de la empresa» | Funcionalidad |
| 8 | Entrar como **técnico**: ver y aceptar la solicitud, ubicación y estadísticas | «Servicio técnico con órdenes de trabajo» | Funcionalidad |
| 9 | Mostrar **Auditoría** y su verificación de integridad | «Cualquier alteración rompe la cadena de hashes» | Normativas |
| 10 | Mi cuenta → *Ver y descargar mis datos*; mostrar «Eliminar mi cuenta» (sin ejecutarlo) | «Derechos de acceso y supresión de la Ley 21.719» | Normativas |
| 11 | En Firebase: mostrar una medición con fecha/hora, nombres junto a los códigos y `_diccionario` | «La base es legible: fechas, nombres y diccionario» | Documentación |
| 12 | Terminal: `python manage.py respaldo` y `--listar` | «Respaldo y restauración; está en el plan de mantención» | Plan de mantención |

## Resultados para mostrar (cifras reales del proyecto)
* Pruebas automáticas: ver la última ejecución de `python manage.py test core` (todas aprobadas).
* Accesibilidad: axe-core, 0 incumplimientos WCAG 2.1 AA en 15 vistas (web y app).
* Carga: en servidor local, 99,6 % de las peticiones bajo 1 s; con Firebase en la nube p95 de 1,7 s (meta < 1 s: **no cumplida**, causa y mejora en el plan de mantención).
* Seguridad: `pip-audit` sin vulnerabilidades; acceso directo a `usuarios.json` rechazado.
* Hallazgos: 11 registrados en la ES3; los críticos están resueltos y los abiertos están declarados con su mejora.

## Preguntas probables y cómo responder
| Pregunta | Respuesta breve |
| --- | --- |
| ¿Por qué Firebase y no SQL? | Datos en tiempo real, la app Android sincroniza sin servidor propio, plan gratuito para el prototipo. Las relaciones se reemplazan con índices e ids; Django es la única puerta de entrada |
| ¿Por qué los códigos largos en Firebase? | Son claves internas únicas; la app muestra siempre nombres. Para leerlos se agregó un nombre al lado de cada código y el nodo `_diccionario` |
| ¿Qué pasa si se cae Internet? | Los dispositivos guardan en cola local y reenvían marcados como diferidos; la app avisa «sin comunicación» |
| ¿Cómo evitan que alguien falsifique un dispositivo? | Firma HMAC-SHA256, ventana de ±300 s y nonce de un solo uso |
| ¿Cómo protegen las contraseñas? | scrypt con sal, 12+ caracteres, bloqueo progresivo y segundo factor opcional |
| ¿Es seguro que el cliente use el mismo sistema? | Cada cliente tiene su instalación aislada; el supervisor de la empresa no la ve |
| ¿Los valores de los cultivos son reales? | Son los del informe de la ES3, de referencia pedagógica; cualquier ajuste se hace en Administración |
| ¿Qué cambia con dispositivos físicos? | Se programa el ESP32 según `docs/api.md` y se pausa la simulación; web, app y base no cambian |
| ¿Qué no está terminado? | HTTPS propio y despliegue en la nube, agregados para históricos largos, Bluetooth, certificación; está declarado en el plan de mantención |
| ¿Cómo se mantiene en el tiempo? | `docs/plan-mantencion.md`: roles, frecuencias, respaldos, actualizaciones, escalabilidad e indicadores |
| ¿Qué normas cumplen? | Alineado con Ley 19.628/21.719, ISO 27001 (controles), OWASP Top 10 y WCAG 2.1 AA; sin certificación externa (`docs/normativas-estandares.md`) |
| ¿Quién hizo qué? | Responder con el reparto real del equipo y mostrar los commits propios: cada integrante debe poder explicar el módulo que defiende |

## Consejos para la exposición oral
* Abrir con el problema (cultivos sin monitoreo ni alertas) y cerrar con el impacto, no con el código.
* Usar términos técnicos precisos: ingesta firmada, relé, cadena de hashes, rol, umbral, histórico.
* Mostrar una falla controlada (simulación) en vez de solo pantallas estáticas.
* Si algo falla en vivo, decirlo, explicar la causa y pasar al plan B.
