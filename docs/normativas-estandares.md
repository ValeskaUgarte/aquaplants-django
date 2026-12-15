# Normativas y estándares aplicados

Este documento relaciona lo que exige o recomienda cada norma o estándar con lo que AquaPlants hace y **dónde se puede
comprobar**. Dice «alineado con» y no «certificado»: no se ha pasado por una auditoría externa. Lo que todavía falta se
declara al final.

## 1. Protección de datos personales (Chile)

Se tratan pocos datos personales: nombre, correo, contraseña (solo como hash), dirección del cliente (opcional), IP en la
auditoría y las acciones realizadas. Las mediciones de los cultivos no son datos personales por sí solas.

| Principio o derecho (Ley 19.628 y Ley 21.719) | Cómo se cumple | Dónde se ve |
| --- | --- | --- |
| Licitud y finalidad: solo datos necesarios | Se piden nombre y correo para la cuenta y el equipo; nada más es obligatorio | `core/vistas/clientes.py` |
| Seguridad de los datos | Contraseñas con scrypt, secretos cifrados (Fernet), roles, cookie `HttpOnly`, reglas de Firebase cerradas | `core/seguridad.py`, `firebase/database.rules.json` |
| Acceso y portabilidad | «Mi cuenta» → *Ver y descargar mis datos* entrega un JSON legible | `GET /api/mis-datos`, `core/vistas/privacidad.py` |
| Supresión | Cliente: «Eliminar mi cuenta» borra nombre, correo y contraseña y desactiva sus equipos; empresa: lo hace el administrador | `POST /api/mi-cuenta/eliminar` |
| Rectificación | Cambio de contraseña por la persona; nombre y correo por el administrador | Administración → Usuarios |
| Trazabilidad / responsabilidad | Auditoría encadenada con hash (un cambio rompe la cadena) y verificación en pantalla | `core/seguridad.py`, pantalla Auditoría |
| Minimización y conservación | Las sesiones vencidas se borran; los históricos se pueden acotar con `retencion_historicos_dias` | `core/monitor.py` |
| Aislamiento entre clientes | Cada cliente solo ve su instalación; supervisores de la empresa no ven equipos de clientes | `instalaciones_visibles()` en `core/http.py`; `test_cliente.py` |

## 2. ISO/IEC 27001:2022 (controles del Anexo A usados como guía)

| Control | Qué hace el proyecto |
| --- | --- |
| A.5.15 Control de acceso | Cuatro roles más cliente; permisos validados en el servidor en cada ruta (`@ruta(roles=…)`) |
| A.8.5 Autenticación segura | Contraseña de 12+ caracteres, bloqueo progresivo tras 5 intentos, segundo factor TOTP (RFC 6238) |
| A.8.13 Copias de seguridad | `core/respaldo.py`: respaldo diario comprimido, verificación y restauración (con prueba automática) |
| A.8.15 Registro de actividad | Auditoría inalterable de ingreso, cambios, simulaciones y descarga de datos |
| A.8.24 Criptografía | scrypt, Fernet, HMAC-SHA256 para dispositivos, HTTPS hacia Firebase |
| A.8.25 / A.8.28 Desarrollo seguro | Validación de entradas, CSP sin scripts en línea, pruebas automáticas de seguridad |
| A.8.8 Vulnerabilidades técnicas | `pip-audit` sin hallazgos (revisión mensual) |
| A.8.32 Gestión de cambios | Ramas, pull requests, pruebas y migraciones registradas (`docs/plan-mantencion.md`) |

## 3. OWASP Top 10 (2021)

| Riesgo | Control |
| --- | --- |
| A01 Control de acceso roto | Roles por ruta, alcance por instalación, CSRF en cada POST |
| A02 Fallas criptográficas | scrypt, Fernet, tokens de sesión de 256 bits guardados como SHA-256 |
| A03 Inyección | Esquemas de validación por ruta; DOM construido sin `innerHTML` |
| A05 Configuración insegura | Secretos por variables de entorno, `.env` y credenciales fuera del repositorio, cabeceras de seguridad |
| A07 Fallas de identificación | Mismo mensaje de error exista o no el correo, bloqueo, 2FA |
| A08 Integridad de datos | Firma HMAC con ventana de tiempo y nonce; auditoría encadenada |
| A09 Registro y monitoreo | Auditoría, eventos, alertas de dispositivos sin comunicación |

## 4. Accesibilidad web (WCAG 2.1 nivel AA)

Se ejecutó **axe-core** (reglas WCAG 2.0/2.1 A y AA) con `tools/auditoria_accesibilidad.js` sobre la web (administrador) y la app móvil (encargado y cliente): inicio de sesión, panel, alertas, simulación, estadísticas, cultivos y «Más». Resultado final: **0 incumplimientos** en las 15 vistas revisadas. En la primera pasada había fallos de contraste de color (estados «En línea», «Advertencia», «en vivo») y una lista de indicadores mal formada; se corrigieron. Una herramienta automática no encuentra todos los problemas, por eso además se revisaron a mano el foco con teclado.

## 5. Otros estándares técnicos

| Estándar | Uso |
| --- | --- |
| PEP 8 | Estilo del código Python, nombres del dominio en español |
| RFC 6238 (TOTP) · RFC 2104 (HMAC) | Segundo factor y firma de dispositivos |
| NIST SP 800-63B | Criterio de longitud de contraseña y bloqueo |
| HTTP semántico (RFC 9110) | Códigos 400, 401, 403, 404, 409, 413, 422, 429, 503 y errores con formato uniforme |
| SemVer · Keep a Changelog | Numeración de versiones y `CHANGELOG.md` |
| Twelve-Factor App | Configuración por variables de entorno, mismo código en modo local y en la nube |
| Ley 21.663 (Marco de Ciberseguridad) | Referencia de buenas prácticas; AquaPlants no es operador de servicios esenciales |

## 6. Lo que aún no está cubierto (declarado)

* No hay certificación ISO ni auditoría externa; el análisis es propio.
* Falta una política de privacidad firmada por la empresa y el nombre de un responsable del tratamiento: es un documento legal, no de software.
* La web se sirve por HTTP en el entorno local; en producción debe ir detrás de HTTPS (el sistema ya activa HSTS y cookie `__Host-` cuando corresponde).
* Los datos de los cultivos y los umbrales son de referencia pedagógica, no recomendación agronómica.
* La normativa cambia: la Ley 21.719 tiene plazos de entrada en vigencia propios; debe revisarse con asesoría legal antes de un uso comercial.
