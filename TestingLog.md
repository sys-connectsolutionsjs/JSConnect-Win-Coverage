# TestingLog.md — Registro de pruebas y metodología

Fecha de creación: 2026-08-18 · Proyecto: JSConnect-Win-Coverage

## Metodología preferida: TDD (semáforo)
- **TDD** = Test-Driven Development: escribir el test PRIMERO (rojo: falla),
  ver la necesidad del cambio en el fallo, implementar lo mínimo para que deje
  de fallar y, al final, refactorizar. El test ya no genera el error (verde).
- Este proyecto usa este flujo: 1) test rojo, 2) implementación, 3) test verde.
- Comando de tests: `pytest` (o `python -m pytest -q`).
- Comando de lint: `ruff check .` (config en pyproject.toml, `target-version = "py312"`).
- Convención: cualquier cambio de comportamiento va acompañado de su test.

## Inventario de tests (795 en total en `main`, a 2026-12-09; 704 a 2026-11-03; el desglose de abajo es de 2026-10-02 salvo las filas marcadas 2026-10-28 o posteriores)

> 2026-10-30 (rastro por pasos, +3; campo oculto de Microsoft, +1; retirados 4 del reenvío con Enter):
> `test_autologin.py` pasa a 74.

> 2026-10-30 (formulario de WinForce en el autologin, +6; navegador rechazado, +4; puerta de acceso, +3;
> captura en cada fallo, +8; correo perdido, +5): `test_autologin.py` pasa a 70, `test_proxy.py` a 103 y
> `test_owner_app.py` a 70.

> 2026-10-28 (autologin + frenado configurable + carpeta de la extensión, +137): `test_autologin.py`
> nuevo (47); recontados en esa fecha `test_proxy.py` 101, `test_login_asistido.py` 35,
> `test_install_bat.py` 15, `test_owner_app.py` 69 y `test_instalar_extension.py` 9.

> 2026-10-02 (Windows 11, +23): `test_fingerprint.py` nuevo (5), `test_install_bat.py`
> +5, `test_proxy.py` +3, `test_login_asistido.py` +3, `test_config.py` +3,
> `test_owner_app.py` +3, `test_gui_activacion.py` +1, `test_secretos.py` 1
> reemplazado. Detalle en [`actualizacion-windows-11/cambios-por-archivo.md`](actualizacion-windows-11/cambios-por-archivo.md). Las
> cifras por archivo de la tabla son las del 2026-09-30 más esos incrementos.
| Archivo | Casos | Qué cubre |
|---|---|---|
| tests/conftest.py | (fixtures) | autouse: `keyring_en_memoria` (aísla el Credential Manager) + `avisos_capturados` (aísla el Event Log / webhook de la Etapa R) + `sin_config_yaml_real` (aísla el `config.yaml` de la PC; sin él la suite fallaba sin elevar en una PC con el proxy instalado) + **`bitacora_sesion_aislada` (aísla `logs/sesion_eventos.jsonl` en `tmp_path`) + `sin_espera_de_confirmacion` (pone `SESSION_CONFIRM_DELAY_SECONDS` en 0, 2026-09-29)** + `autologin_capturado` (sustituye `_lanzar_hilo`: ningún test abre Chromium ni hilos, 2026-10-28) |
| tests/test_autologin.py | 74 (2026-10-30) | **campo oculto `.moveOffScreen` en la pantalla del correo, traza por pasos sin secretos**; **correo perdido en Microsoft (se reescribe hasta 3 veces, sin apagar el autologin)**; **captura en cada fallo (conserva el tipo de error, ruta en el mensaje, últimas 20, nunca tapa el error real)**; **formulario de WinForce y puerta "Iniciar con Microsoft" antes de Microsoft (cada uno una sola vez, rechazo sin reintento, HTTP 410 = `NavegadorRechazadoError` y freno detenido, Chromium normal por defecto, 2026-10-30)**; **frenado configurable: `validar_freno` (2.º 1-5, 3.º desde el 2.º hasta 10, 4.º desde el 3.º hasta 15, fijo 1-20, sin fracciones), los 6 perfiles cumplen las reglas, `resolver_freno`, `esperas_de`, `tope_por_hora` (no corta un perfil válido: 14 intentos en la 1.ª hora con el recomendado), `configurar()` en vivo**; autologin desatendido (NUEVO 2026-10-28): `FrenoAutologin` con reloj falso (espera 0→2→10→30 min, tope por hora, pausa tras 2 muertes rápidas, credencial inválida hasta `reactivar()`, `estado()`), `login_automatico` con un navegador falso que simula las pantallas de Microsoft (SSO silencioso, usuario → contraseña → KMSI, contraseña/usuario rechazados sin reintento, contraseña enviada una sola vez, timeout con captura, cookie aún no autenticada, sin Playwright) y el CLI `--probar` (ventana visible, perfil temporal, no imprime la cookie ni la contraseña) |
| tests/test_fields.py | 7 | parseo de coordenadas y detección DNI/RUC/CE |
| tests/test_captura_guard.py | 4 | guard de instancia única de captura.py |
| tests/test_api.py | 23 | núcleo: login, cobertura, score, su parser, `validar_cookie_sesion()`, BOM/doble-encoding, **`validar_score` con `lat`/`lon` en `None` (payload en blanco, sin coordenadas)** |
| tests/test_prueba_core.py | 7 | lógica del arnés gráfico (flujo, errores, mocks) |
| tests/test_proxy.py | 129 (2026-12-09) | **asesores remotos (2026-12-09): desde la VPN solo el token personal (el compartido da 401), revocado da 401, LAN intacta, 429 por asesor (no cuenta `/api/version` ni `/api/capas`), bitácora sin DNI ni coordenadas**; **confirmación de muerte de 1 s (valor leído del código con `ast`, 2026-11-03)**; **respuesta HTML de WinForce comprobada como posible sesión muerta; 502 con detalle en el log**; **la consulta espera al autologin y se repite una vez (cobertura y score, 503 si no termina a tiempo, sin espera con frenado/pausa/intento fallido, endpoints `def`, 2026-10-30)**; **frenado: recomendado sin archivo, `configurar_freno` en vivo + persistencia en `autologin_freno.json` (reinicio), perfil con nombre ignora minutos, inválido no cambia nada, JSON corrupto → recomendado, `POST /local/freno` (admin key + loopback, 422 con el motivo), pausa en el aviso con los minutos del frenado**; **autologin en el proxy (2026-10-28): credencial en el keyring (`credentials_login`), muerte → autologin sin aviso / aviso si no hay credencial o está apagado, single-flight, reintento con espera, tope por hora, credencial inválida, pausa por muertes rápidas, keepalive que lo relanza, mensajes de aviso, `POST /local/credenciales` (admin key + loopback, sin eco) y `login_configurado`/`autologin` en `/health` y `/admin/status`**; proxy: keepalive "latido perezoso", `/local/*`, capa FastAPI (`/api/*`, `/health`, `/admin/*`), auth (token+IP, admin key **loopback-only desde 2026-09-21**), exception handlers, la **Etapa R** (bug de `_last_activity`, validación al arrancar, fail-fast 503, `_marcar_sesion_muerta/viva`), `/api/score` con `lat`/`lon` en `null` (2026-09-25) y **la reconfirmación `_confirmar_muerte()` antes de marcar sesión muerta + la bitácora `logs/sesion_eventos.jsonl` (2026-09-29)** |
| tests/test_client.py | 7 (2026-12-09) | **429 → `ProxyLimiteError` sin reintentos y el 401 con el motivo del proxy (2026-12-09)**; `ProxyClient`: 503 terminal → `ProxySesionCaducadaError` sin reintentos; `HealthResult.session_alive` (usa `httpx.MockTransport`); **`validar_score` sin coordenadas manda `null` en el body** |
| tests/test_config.py | 6 | `ProxyConfig` lee `config.yaml`; precedencia y `proxy_local_url` |
| tests/test_session_config.py | 6 | modo standalone: keyring `JSWinCoverage/session_cookie`, `validar_y_guardar`, `cliente_standalone` |
| tests/test_login_asistido.py | 35 (2026-10-28) | **`push_freno_autologin` (+ el 422 devuelve el motivo)**; | captura asistida y envío HTTP al proceso LocalSystem; **`rotate_creds --guardar-login` (`push_credencial_login`: admin key, sin permiso → "consola de Administrador", proxy apagado, HTTP error) y `usar_navegadores_compartidos()` (`.ms-playwright` para servicio y owner)** |
| tests/test_instalar_extension.py | 9 (2026-10-28) | **`preparar_build` (puerto de `config.yaml`, 8080 por defecto, reemplaza la carpeta vieja, error claro sin plantilla) y `main()` sin Chrome o con el `.crx` fallido deja la carpeta y devuelve 1**; empaquetado del `.crx`, id estable |
| tests/test_medir_keepalive.py | 9 | clasificación muerte/transitorio/indeterminado del medidor |
| tests/test_activation.py | 4 | llave pública real, firma por huella y diagnóstico de código incompleto |
| tests/test_generator.py | 3 | firma con PEM, error claro y ruta junto al `.exe` owner |
| tests/test_owner_app.py | 79 (2026-12-09) | **asesores remotos (2026-12-09): subcomando elevado `--asesores crear/listar/revocar`, nombre e id validados antes del UAC, `filas_asesores`**; **frenado desde la consola (`rangos_freno`, `ajustar_minutos`, `linea_de_tiempo_freno`, `perfiles_para_combo`, `describir_freno`, `guardar_freno_autologin` valida antes de UAC) y botón de la extensión (`ruta_extension_build` solo con la carpeta existente; sin ella → "Preparar carpeta"; subcomando elevado `--preparar-extension`)**; **autologin desde la consola (2026-10-28): `describir_autologin()` para cada estado de `/health` (sin configurar, sin bloque, sin proxy, activo, en curso, pausado con hora, contraseña rechazada, apagado, tope/espera), `guardar_credencial_autologin()` (UAC solo para la admin key, la contraseña no va al proceso elevado, vacíos sin UAC, UAC cancelado, error del proxy) y `_leer_health()`/`describir_proxy()`**; formato de huella, estado del servicio, `consultar_proxy` con `config.yaml` ilegible/inexistente (PermissionError, ValidationError), reinicio elevado del servicio (`comando_reinicio`, `reiniciar_servicio`: ok, UAC cancelado, fallo, sin PowerShell), el relanzo elevado para credenciales (`_comando_propio`, `_ejecutar_elevado`: ok, UAC cancelado, error propagado, temporal borrado — la ruta de salida va como argumento posicional, ya no por `-RedirectStandardOutput`, incompatible con `-Verb RunAs`; subcomandos `--leer-secretos`/`--rotar-secretos` de `main()` escriben a archivo) y **detección de IP de LAN para la "URL para los agentes"** (`detectar_ip_lan`: socket UDP, respaldo con `getaddrinfo`, descarte de loopback/APIPA, sin candidatas; `url_para_agentes`; `puerto_proxy_local`) |
| tests/test_gui_activacion.py | 37 | `activacion_vigente()` del agente + `clasificar_score()` (bordes de cada tramo, vendible, colores, valores inválidos) + `_ruta_recurso()` (repo/PyInstaller, logo y borrador existen) + `_recortar_margen()` |
| tests/test_install_bat.py | 17 (2026-10-30) | **quita la suspensión e hibernación con corriente (`[ENERGIA]`, sin numerar, sin tocar la batería, en el resumen; lee antes con `powercfg /q` y dice "ya estaba" si ya era 0, 2026-10-30)**; **pregunta `[AUTOLOGIN]` al final (por defecto No, sin numerar, corre `rotate_creds --guardar-login` desde `%REPO_ROOT%`, "ya estaba" si `/health` trae `login_configurado`)**; **Chromium en `validator_app\proxy\.ms-playwright` (variable antes de `playwright install`, `winsw.xml` generado y plantilla con `PLAYWRIGHT_BROWSERS_PATH`, 2026-10-28)**; guardas estáticas de `install_service.bat`/`uninstall_service.bat`: sin `)` sin escapar en `echo` dentro de bloques, ventana persistente + pregunta de tokens, carga manual de la extensión sin `exit`/`pause` en el paso 7, **numeración de pasos `[N/TOTAL]` consecutiva y con un solo TOTAL (guarda genérica), regla de firewall creada de forma idempotente con el puerto real y fallback si el firewall es de dominio, y `uninstall_service.bat` quita esa regla** |
| tests/test_tokens_agentes.py | 15 (2026-12-09) | `validator_app/proxy/tokens_agentes.py`: token una sola vez y solo el SHA-256 en el archivo, ACL por SID, revocar corta a uno solo (relectura por mtime), listado sin hash, nombres inválidos o duplicados, límite por minuto y por 24 h |
| tests/test_secretos.py | 12 | `validator_app/proxy/secretos.py`: lectura de `proxy_token`/`admin_key`, rotación preserva el resto de `config.yaml` y no toca el otro secreto, fallback de `icacls` a `Administrators`, `ruta_instalacion` vía `sc qc` con sus dos caminos de fallback y reconociendo la etiqueta del binPath tanto en inglés (`BINARY_PATH_NAME`) como en español (`NOMBRE_RUTA_BINARIO`) |
| tests/test_updater.py | 18 | `validator_app/updater/`: `hay_actualizacion()` elige el asset del agente por nombre exacto aunque el release traiga tambien el `.exe` del owner (y en cualquier orden), `None` si mismo commit o sin release; **`_commit_de_tag()` resuelve el SHA real del tag via `/commits/{tag}` en vez de `target_commitish` (que es la rama, no un SHA) — `None` si la resolucion falla, en vez de un falso positivo**; `extraer_checksum()` no cruza el hash del owner con el del agente cuando el release trae ambos; `aplicar_actualizacion()` feliz, checksum no coincide, sin exe congelado |
| tests/test_diagramas.py | 5 | guardas estáticas de `docs/diagramas/*.puml` (NUEVO 2026-09-27): `@startuml`/`@enduml` presentes, `!include _comun.puml`, `footer` de verificación, y que las clases citadas (`ValidatorAPI`, `ProxyValidatorAPI`, `ProxyClient`, `OwnerApp`) sigan existiendo en el código |
| tests/test_enlaces_docs.py | 3 | guardas de los enlaces entre `.md` (NUEVO 2026-10-21): hay documentos, ningún enlace markdown relativo a un `.md` está roto (salvo en `resumenes/`, inmutable) y `HistorialResumenes.md` enlaza cada snapshot de `resumenes/` |
| tests/test_tiles_mapa.py | 3 | tiles del mapa (NUEVO 2026-10-23): las peticiones de `tkintermapview` salen con `direccion.USER_AGENT` y no con `TkinterMapView` (bloqueado por OSM); envolver dos veces no anida |

Nota: `tools/probar_concurrencia.py` y `tools/probar_con_cookie.py` NO tienen
tests automáticos a propósito (piden credenciales y hacen peticiones reales); se
validan con `ruff` e import.

## Bitácora de la sesión de hoy (TDD aplicado)

### Sesión 2026-12-09 — tokens del proxy por asesor para los remotos por VPN (754 → 795 tests)
- **`tests/test_tokens_agentes.py`** (nuevo, +15): el token se devuelve una vez y en el archivo solo queda el
  SHA-256; icacls con SID; revocar corta a uno solo (relectura por mtime); el listado no expone el hash; nombres
  inválidos (comillas, `;`, salto de línea, >40) y duplicados; ventana por minuto y por 24 h. Rojo: el módulo no
  existía.
- **`tests/test_proxy.py`** (+12, fixture `remotos`):
  - desde `100.x` con token compartido → 401; con token personal → 200; revocado → 401; IP fuera de rango → 403;
  - la LAN con el token compartido sigue en 200;
  - 429 al pasar el tope (no cuenta `/api/version` ni `/api/capas` ni el token compartido);
  - la bitácora jsonl no trae DNI ni coordenadas;
  - valores por defecto de la configuración.
  - Rojo por `AttributeError` (faltaban `get_verificador_tokens` y los campos de config).
  - `conftest.py` aísla `TOKENS_AGENTES_PATH` y la bitácora (autouse), para que un test nunca lea los tokens
    reales de la PC del proxy.
- **`tests/test_client.py`** (+3): 429 → `ProxyLimiteError`, terminal y sin reintentos; el 401 muestra el
  `detail` del proxy.
- **`tests/test_capas_gui.py`** (+1): `linea_estado` ya no culpa a WinForce por un 429 o un token rechazado.
- **`tests/test_owner_app.py`** (+9):
  - subcomando elevado `--asesores crear/listar/revocar`;
  - nombre e id validados **antes** del UAC (van en el `-ArgumentList` de PowerShell);
  - `filas_asesores`.
  - **Trampa**: sin el subcomando, `main()` abría la consola real y el test se colgaba. El helper reemplaza
    `OwnerApp` por una función que falla.
- **`tests/test_build_ps1.py`** (+1): `tokens_agentes.json/.tmp` y `logs/consultas_remotas.jsonl` ignorados por git.
- Verificación visual: diálogo real con datos de ejemplo (filas en orden; la consola sigue en 650 × 836).

### Sesión 2026-11-03 — tarjetas del resultado, fraude informativo y confirmación de 1 s (683 → 703 tests)
- **Confirmación de muerte 3 s → 1 s** (`tests/test_proxy.py`, +1): el conftest pone la espera en 0, así que el
  test lee el valor de `server.py` con `ast`. Rojo con 3.0; verde con 1.0. Motivo: medido en vivo, 3 de los
  3.5 s de detección eran esa espera.
- **El fraude solo informa** (`tests/test_geo_reglas.py`, +3 y 4 ajustados): dentro de `FRAUDE` ahora sale
  VENDER, SIN_COBERTURA o SIN_CONFIRMAR, según WinForce, con `en_fraude`/`fraude_m`. Solo `CODIGOS BLOQUEADOS`
  sigue `BLOQUEADA`. Rojo por `AttributeError` (faltaban los campos); verde con `_decidir_sin_bloqueo()`.
- **Tarjetas** (`tests/test_capas_gui.py`, +34 y 13 retirados): `tarjeta_cobertura` (8 escenarios),
  `tarjeta_zona` (7), `tarjeta_score` (11), `linea_estado`, `detalle_para_copiar` (error exacto sin recortar)
  y `resumen_vertical` (panel del Mapa). Se retiraron los tests de `resumen_decision`, `veredicto_score`,
  `condiciones_de_venta`, `mensaje_sin_cobertura` y `motivo_cobertura`, porque esas funciones salieron.
- Verificación visual: ventana real con datos falsos (`_inicio` anulado) y captura de pantalla de dos casos.
- **Tarjetas en la página Mapa** (703 → 704): `tarjeta_score` gana los motivos `listo` y `consultando`, y
  `sin_documento` pasa a decir "ingresa un documento". Rojo y luego verde. Se borró `resumen_vertical` (y su
  test) porque el panel usa ahora el widget `gui/tarjetas.Tarjeta`, que es tkinter y se verifica con
  capturas: 5 casos del Mapa (normal, caducada, fraude con score, código bloqueado, confirma con soporte) y
  la página principal.

### Sesión 2026-10-30 — respuesta HTML de WinForce = posible sesión muerta (679 → 683 tests)
- **Problema** (tercera prueba, ~20:00, ya con la espera cargada): a las 19:59:43 la cookie pasó la
  validación del relogin y murió segundos después; `coordenada.php` devolvió la página de login y `_json`
  lanzó `APIError("Respuesta inesperada…")`. `_consultar()` solo reconocía `LoginError` o
  "sesion"/"expirada" → 502 tres veces, sin marcar la muerte. La detectó un `/health` a las 20:02:11.
- **Solución**: `_puede_ser_sesion_muerta()` suma "respuesta inesperada". Ante la sospecha, `_relogin_silent()`
  (con su confirmación); si la sesión sigue viva con la misma cookie se relanza el error original (sin
  reintento ciego); si murió, espera al autologin y reintenta una vez. Los handlers de 502 dejan
  `502 en <ruta>: <error>` en `winsw.err.log`.
- **Tests**: HTML con cookie muerta (cobertura y score) → autologin y reintento; con cookie viva → mismo
  error y una sola llamada; el 502 queda en el log.

### Sesión 2026-10-30 — clave vacía tumbó el servicio + medición por fases (678 → 679 tests)
- **Incidente**: el owner dejó `autologin_espera_consulta_s:` sin valor en `config.yaml` (19:25). Al
  reiniciar (19:41) pydantic lo rechazó (`input_value=None`) y winsw lo relanzó cada minuto sin abrir el
  puerto: `WinError 10061` en los agentes hasta que el owner corrigió la línea. La doc no decía que la clave
  lleva número.
- **Solución**: `model_validator(mode="before")` en `ProxyConfig`: claves nulas usan el default, con
  aviso en el log. Guarda `test_clave_vacia_en_yaml_usa_el_default_y_no_tumba_el_servicio`.
- **Medición**: `consulta_reintentada` / `consulta_sin_sesion` traen `deteccion`, `autologin`,
  `consulta` y `total` (tests endurecidos con regex).
- **Prueba de las 19:40**: corrió con el código anterior (502, autologin 6 s); la espera nueva sigue sin
  probarse en vivo.

### Sesión 2026-10-30 — la consulta espera al autologin (669 → 678 tests)
- **Problema**: en la prueba de muerte (19:00) el autologin renovó en 12 s, pero el asesor recibió 502. La
  consulta llegó tras >120 s sin actividad; `_relogin_silent` vio la cookie del keyring muerta y lanzó el
  autologin, pero la consulta seguía con la cookie muerta. Con la sesión ya marcada, el fail-fast daba 503.
- **Además**: `api_cobertura`/`api_score` eran `async def` con código bloqueante: cualquier espera congelaba
  todo el proxy. Pasan a `def` (pool de hilos de FastAPI).
- **Solución**: `_consultar()` único para cobertura y score; `_esperar_autologin()` con un
  `threading.Condition` (despierta al revivir la sesión, al fallar un intento o al terminar el hilo); no
  espera si el autologin está en pausa, en frenado o sin credencial; un solo reintento. Nueva config
  `autologin_espera_consulta_s` = 15 (el agente corta a 30 s). Eventos `consulta_reintentada` (espera y
  total, sin coordenadas ni documento) y `consulta_sin_sesion`. Se retiró `_abortar_si_sesion_muerta`.
- **Tests** (hilo de autologin real con login falso de 0.2 s): espera y responde, score igual, 503 si no
  termina a tiempo, sin espera si el intento falla o hay frenado, el caso exacto de las 19:00, un único
  reintento, endpoints no corrutina. Primera versión con carreras (login falso instantáneo, aserciones
  antes de que el hilo terminara): corregido; 8 corridas seguidas en verde.

### Sesión 2026-10-30 — la PC del proxy se suspendía (667 → 669 tests)
- **Problema**: `getaddrinfo failed` en el keepalive (16:58) y en `/health` (17:22), con la sesión viva.
- **Causa** (registro de Windows, Kernel-Power 42/107): 15 suspensiones entre 16:50 y 17:37. Con corriente
  se suspendía a los 30 min sin uso; la Intel I219-LM la despertaba (`powercfg /lastwake`) y a los ~2 min
  volvía a dormir. El chequeo corría al despertar, antes de que el cable volviera (~4 s).
- **Lo que hizo bien el proxy**: lo clasificó como red, sin marcar la sesión muerta ni lanzar autologin.
- **Solución**: `install_service.bat` → bloque `[ENERGIA]` sin número (`powercfg /change standby-timeout-ac 0`
  y `hibernate-timeout-ac 0`, sin tocar la batería) y línea en el resumen. Guarda
  `test_instalador_evita_que_la_pc_del_proxy_se_suspenda` (rojo → verde).
- **Después** (668 → 669): como los demás pasos, lee antes el valor con corriente (`powercfg /q`, penúltimo
  `0x`) y si ya es 0 dice "ya estaba" sin `/change`. Guarda `test_energia_no_toca_nada_si_ya_estaba_sin_suspension`;
  la línea de lectura se probó en `cmd` en esta PC (devuelve 1: suspensión a 1800 s).

### Sesión 2026-10-30 — causa real: campo oculto de Microsoft (670 → 667 tests)
- **Evidencia**: `traza.txt` pasó de `puerta` a `password` sin `correo`, y `03-password.png` era la pantalla
  del correo. En la página real, `input[name=passwd]` existe ahí con `.moveOffScreen` y
  `page.is_visible()` devuelve True.
- **Por qué la suite no lo vio**: el navegador falso modelaba cada pantalla con un solo campo. Ahora la
  pantalla `usuario` incluye el campo oculto.
- **Lección**: dos arreglos (`sso_reload`, transición de vistas) se hicieron sobre hipótesis sin
  reproducir. Se retiró el reenvío con Enter y su espera; el rastro por pasos encontró la causa en un intento.
- **Comprobado en vivo (16:11:54)**: login completo como LocalSystem en ~10 s, `renovada` con `origen:
  autologin`. El campo real pierde `.moveOffScreen` en la pantalla de contraseña y el paso KMSI funciona.

### Sesión 2026-10-30 — rastro por pasos del autologin (667 → 670 tests)
- **Síntoma**: con los dos arreglos anteriores, el intento de las 15:55 acabó otra vez en el correo vacío.
  Una sola imagen final no distingue recarga, regreso o bucle; las causas anteriores siguen sin demostrar.
- **Verde**: `_Traza` en `logs/autologin_pasos/`: `traza.txt` e imagen antes de cada acción, y navegaciones
  con `_url_segura` (sin valores de parámetros). La imagen añade unos ms antes de cada acción.

### Sesión 2026-10-30 — contraseña escrita pero sin enviar (663 → 667 tests)
- **Síntoma**: el correo ya pasa, pero `20261030-154850.png` muestra "Escribir contraseña" con el campo lleno,
  sin error, hasta agotar los 90 s.
- **Causa probable, sin reproducir**: clic durante la transición entre vistas, que comparten `#idSIButton9`;
  `password_enviada` impedía otro intento.
- **Rojo**: 4 tests (reenvío con Enter, tope, rechazo tras reenviar, espera de asiento).
- **Verde**: 1.5 s de asiento, una sola escritura y hasta 2 reenvíos con Enter cada 8 s.

### Sesión 2026-10-30 — falso "credencial inválida": correo perdido en Microsoft (658 → 663 tests)
- **Síntoma**: "Microsoft rechazo el usuario o la contrasena" a los ~10 s de cada arranque.
- **Causa**: la primera captura muestra el aviso de Microsoft con el campo de correo **vacío**: Siguiente
  se pulsó sin correo, y todo `#usernameError` se trataba como credencial inválida. Causa de fondo
  probable, **sin reproducir**: recarga `sso_reload` entre `fill` y `click`. Ensayos sin credenciales por
  `accesoventas-azure`: el valor no se borra y Siguiente envía el dato aunque se pulse al instante.
- **Rojo**: 3 tests (aviso con campo vacío, recarga silenciosa, tope de envíos); otros 2 protegen lo que ya
  funcionaba (aviso persistente con correo escrito, campo ya lleno).
- **Verde**: `_usuario_vacio`, hasta 3 envíos del correo y 3 s de gracia antes de creer el aviso. La
  contraseña sigue enviándose una sola vez.

### Sesión 2026-10-30 — captura en cada fallo del autologin (650 → 658 tests)
- **Síntoma**: Microsoft rechazó la credencial (15:28 y 15:29), pero `autologin_fallo.png` seguía siendo
  de las 15:23: solo se capturaba al agotar el tiempo, así que no se sabía qué error mostró.
- **Rojo**: 9 tests fallando (8 nuevos más el del 410, que antes esperaba cero capturas).
- **Verde**: `login_automatico` captura en un solo `except`, antes de cerrar el navegador;
  `_guardar_captura` nunca lanza y conserva 20 copias; el mensaje lleva la ruta y el texto de Microsoft.
- **Sin verificar en vivo**: la captura como LocalSystem en la pantalla de error de Microsoft.

### Sesión 2026-10-30 — puerta "Iniciar con Microsoft" (647 → 650 tests)
- **Síntoma**: tras reiniciar el servicio ya no hay 410, pero cada intento agota los 90 s;
  `logs/autologin_fallo.png` muestra "Iniciar con Microsoft / Iniciar con Google".
- **Causa**: pantalla no registrada en `tools/captura.json`. Es `accesoventas.win.pe`, entre el formulario
  de WinForce y Microsoft. Botón real, leído en la página sin credenciales: `button.login-button.azure`.
- **Rojo**: 3 tests con la pantalla `puerta` en el navegador falso.
- **Verde**: `_completar_login` pulsa el botón de Microsoft una sola vez por intento; el de Google no se toca.
- **Comprobado en vivo**: Chromium normal arranca como LocalSystem y WinForce acepta el formulario.
  **Sin verificar**: las pantallas de Microsoft con la cuenta y el regreso a WinForce.

### Sesión 2026-10-30 — HTTP 410: Chromium normal y sin reintentos (643 → 647 tests)
- **Síntoma**: credencial correcta en la consola owner, pero el autologin oscilaba entre "reintentando" y
  "entrando a WinForce"; 47 intentos desde las 11:15, todos con HTTP 410, y la contraseña sin enviar.
- **Causa**: el servicio abría Chromium headless, y la consola no mostraba el motivo.
- **Rojo**: `NavegadorRechazadoError`, `registrar_navegador_rechazado()`, aviso propio, texto de la
  consola y `headless=False` por defecto.
- **Problema en los tests → causa → solución**: la corrida en rojo **se colgó**. La excepción aún no
  existía, el `AttributeError` del falso entraba en `except Exception` de `_bucle_autologin`, y el bucle
  reintentaba sin fin con el reloj falso. Se paró la corrida y se implementó. No hay `pytest-timeout`.
- **Verde**: el freno guarda el motivo en `_detenido_por`; el rechazo detiene el autologin y avisa una
  sola vez; guardar la credencial o reiniciar el servicio lo reactiva.

### Sesión 2026-10-30 — el autologin se saltaba el formulario de WinForce (637 → 643 tests)
- **Síntoma**: ensayo sin credenciales antes de gastar un login real: `/login` no redirige a Microsoft
  y ningún selector del autologin aparece.
- **Causa**: `login_automatico` asumía que `/login` redirige directo a Microsoft. En realidad hay un
  formulario de WinForce antes (`acceso.php` → "Redireccionar" → `location.reload()`), documentado desde
  2026-08-27 pero no reflejado en el código. La suite pasaba porque el navegador falso **empezaba** en
  Microsoft: el test confirmaba el mismo supuesto equivocado del código.
- **Rojo**: 6 tests; el falso ahora arranca en la pantalla `form`, con `form_error` y `form_aviso`.
- **Verde**: `_completar_login` envía el formulario una vez; los avisos `.swal2-popup` de error o
  advertencia son `CredencialInvalidaError`; un HTTP ≥ 400 en `/login` es `AutologinError` inmediato.
- **Comprobado en la página real, sin enviar nada**: campos, botón y clases de SweetAlert 11.1.5
  (disparado solo en el navegador local, incluido el toast).
- **Sin verificar en vivo** en esa fecha: el envío real del formulario y las pantallas de Microsoft.

### Sesión 2026-10-28 — autologin desatendido del proxy (500 → 568 → 585 → 637 tests)
- **Tercera parte (585 → 637)**: frenado configurable (perfiles + personalizado, `POST /local/freno`,
  diálogo "Frenado..." en la consola) y la carpeta de la extensión.
  - **Bug encontrado**: `_instalar_extension.main()` solo creaba `.extension_build` si encontraba Chrome
    y devolvía 0 aunque no lo encontrara o fallara el `.crx` → el instalador marcaba "política
    registrada" y `ruta_extension_build()` devolvía una carpeta inexistente (no comprobaba que
    existiera). Ahora la carpeta se arma siempre, los fallos devuelven 1 y la consola ofrece
    "Preparar carpeta".
  - **Problema al escribir los tests → causa → solución**: (1) la suite se colgó: el test del subcomando
    llamaba a `owner_app.main()` antes de que existiera `--preparar-extension`, y `main()` abría la
    ventana real; se detuvo la corrida. (2) Con el código viejo, el test del `.crx` fallido escribió una
    `.extension_build` REAL en `validator_app/proxy` (las rutas eran constantes del módulo); se comprobó
    que era la copia exacta de la plantilla y se borró. Desde ahora `_construir_build()` calcula las
    rutas en cada llamada y los tests usan `tmp_path`.
- **Segunda parte (568 → 585)**: guardar la credencial sin terminal. Rojo: `describir_autologin`,
  `guardar_credencial_autologin`, `_leer_health`/`describir_proxy` (no existían), `push_credencial_login`
  con admin key explícita (leía siempre `config.yaml`) y el bloque `[AUTOLOGIN]` del instalador. Verde:
  sección "Autologin de WinForce" en la consola owner + pregunta del instalador. Comprobado además que la
  ventana de la consola y el diálogo se construyen (prueba de humo fuera de la suite, 650 × 801 px).
- **Para qué**: con la cuenta dedicada la sesión de WinForce seguía muriendo; el proxy debe volver a
  entrar solo (plan "Proxy 24/7").
- **Rojo → verde, por pasos**: `FrenoAutologin` (13) → `login_automatico` + CLI `--probar` (13) →
  credencial en keyring, `/local/credenciales`, relogin en `server.py` y `--guardar-login` (36) →
  `.ms-playwright` en instalador, plantilla y `usar_navegadores_compartidos()` (6).
- **Problema en los tests → causa → solución**: el helper `_pa_con_credencial` usaba
  `guardar_credencial_login()`, que además lanza el autologin; como el fixture `autologin_capturado` no
  ejecuta el hilo, `_autologin_corriendo` quedaba en `True` y los tests siguientes veían "ya corre".
  Solución: el helper escribe la credencial directo en el keyring en memoria. Y un test esperaba
  `en_curso: False` tras guardar la credencial sin sesión: lo correcto es `True` (guardar la lanza).
- **Sin verificar en vivo todavía**: el login real contra `login.microsoftonline.com` (selectores
  `loginfmt`/`passwd`/`idSIButton9`/`KmsiCheckboxField`/`passwordError`) y Playwright corriendo como
  LocalSystem. Se verifica con `python -m validator_app.proxy.autologin --probar` y reinstalando el
  servicio.

### Sesión 2026-10-23 — el mapa no cargaba: OSM bloquea "TkinterMapView" (497 → 500 tests)
- **Síntoma**: la página Mapa sin mapa de fondo (las capas sí).
- **Causa**: `tkintermapview` 1.30 pide las tiles con el User-Agent fijo `TkinterMapView`; OSM
  responde 200 con `x-blocked: Access denied` y una imagen "403 Access blocked". Con un
  User-Agent de navegador falso también bloquea; con `direccion.USER_AGENT` no.
- **Rojo**: `tests/test_tiles_mapa.py` (no existía `gui/tiles.py`).
- **Verde**: `gui/tiles.py::usar_user_agent_propio()` envuelve el `requests` del módulo
  `tkintermapview.map_widget` (idempotente) y `map_page.al_mostrar()` lo aplica antes de crear el
  mapa. Comprobado en vivo: la tile llega sin `x-blocked`.

### Sesión 2026-10-21 — enlaces entre documentos (grafo de Obsidian) (494 → 497 tests)
- **Rojo**: `tests/test_enlaces_docs.py` falló en dos tests: `HistorialResumenes.md` no enlazaba
  ningún snapshot (las rutas iban sueltas entre backticks) y había un enlace roto en
  `resumenes/2026-10-02.md` (escrito desde la raíz y copiado a `resumenes/`).
- **Decisión**: `resumenes/` es inmutable, así que el test no revisa los enlaces de esos archivos.
- **Verde**: un script de un solo uso convirtió 373 referencias `` `X.md` `` (solo si el destino
  existe y fuera de bloques de código; excluye `resumenes/` y `ResumenDelDia.md`) en enlaces
  relativos a la carpeta de cada archivo.

### Sesión 2026-10-13 — mapa solo Perú, dirección (Geofinder/OSM), ficha copiable, sin Zona F (421 → 474 tests)
- `test_limites_mapa.py` (6): el mapa no sale de Perú (zoom mínimo 5 + borde por bbox), con la fórmula
  de tiles de OSM reimplementada en el test.
- `test_direccion.py` (17) y `test_direccion_proxy.py` (13): parsers Geofinder/Nominatim, token OAuth
  (caché, renovación, 401, sin credencial), `/api/direccion` (siempre 200 con `disponible`),
  `ProxyClient.obtener_direccion` (un solo intento) y respaldo OSM con aviso (`direccion.obtener`).
- `test_persona_score.py` (9): `persona` en el score (módulos 602/877), fechas en varios formatos,
  campos opcionales en `ScoreResponse`/`ScoreResult` (proxy viejo sigue funcionando).
- `test_ficha.py` (9): etiquetas en el orden pedido, "Copiar todo", blancos si falta dato o coordenadas.
- Zona F retirada: tests de geo/preparar_capas actualizados; `capas_de_json` ignora "ZONA F" de datos viejos.
- Prueba de humo con Tk real: la ficha en el panel desplazable del Mapa copia dato por dato y todo junto.
- **Seguimiento 2026-10-13 (dirección equivocada)**: el proxy de la oficina daba 404 en
  `/api/direccion`; el agente caía a OpenStreetMap, que devuelve el objeto OSM más cercano ("Mercado 3
  de enero, 4298, Avenida Perú"), no la dirección de Equifax. Cambios con tests: Geofinder sigue el
  flujo del navegador (`coordinates-ref` con el punto tal cual → punto ajustado → `coordinates`),
  404 tipado (`ProxyEndpointNoExisteError`, sin reintentos), aviso rojo con el motivo, `/health`
  con `geofinder`, y `tools/empaquetar_actualizacion_proxy.ps1` con guardas
  (`test_empaquetar_proxy.py`: la lista de archivos no trae secretos). 474 → 487 tests.
- **Formato de dirección (2026-10-13)**: `DIRECCIÓN DETALLADA` conserva el formato de Geofinder `DETALLE (DISTRITO, PROVINCIA, DEPARTAMENTO)` (`direccion.con_ubicacion`); el paréntesis se regenera con los valores del 2.º endpoint y el respaldo OSM usa el mismo formato. 488 tests.
- **No verificado en vivo** (sin credencial de Geofinder): la llamada real a Geofinder, el orden
  (distrito, provincia, departamento) del paréntesis con un punto de Lima, y si el reporte de un
  DNI trae "lugar de nacimiento" → **verificado: no lo trae**; se reemplazó por nacionalidad.

### Sesión 2026-10-09 — mapa de cobertura y reglas de venta por zona (318 → 421 tests)
- [TDD] Tests escritos primero (rojo) y luego el código, en este orden: `test_geo.py` y
  `test_capas.py` (KML, caché del proxy, `/api/capas`, `ProxyClient.obtener_capas`),
  `test_geo_reglas.py` (KMZ, `zonas.txt`, capas embebidas, `decidir_venta` completa),
  `test_preparar_capas.py` (script con fuentes sintéticas), `test_capas_gui.py`
  (`CapasCargadas`, textos de `zonas.py`, `plan_score`), `test_build_ps1.py` (guardas
  estáticas del build y del `.gitignore`).
- **Nunca datos reales en los tests**: los polígonos de cobertura/fraude son de terceros; todo se
  prueba con cuadros sintéticos y KML de juguete.
- **Bug destapado con datos reales, no con tests**: WinForce respondió `NO` en un punto que la
  copia de junio de los polígonos da por cubierto → la regla "polígono O WinForce ⇒ vender" era
  demasiado optimista. Ahora si WinForce dice NO nunca es `VENDER` (queda `EXTENSIBLE` a 0 m).
- **Bug destapado por la prueba de humo en vivo**: la carga de capas esperaba al proxy; con el
  proxy caído `obtener()` devolvía `{}` y la decisión se tomaba sin capas. Test nuevo con proxy
  lento (`test_capas_cargadas_no_espera_a_un_proxy_lento`).
- Pruebas de humo de la GUI (script fuera del repo): misma medida en ambas páginas, `F11`/`Esc`,
  mapa con cobertura caída, Zona F completa sin mover la vista, y capturas con `PrintWindow`
  (solo la ventana de la app; una captura de región de pantalla incluyó otra ventana del usuario
  y se descartó). Los `.exe` se compilan y se arrancan 7 s; ojo: `terminate()` de un `.exe`
  onefile mata el padre y puede dejar vivo al hijo.
- Lección de proceso: lo versionado nunca debe traer URLs ni datos del negocio (el enlace del
  mapa de reglas estuvo a punto de quedar en `config.py`; ahora el valor por defecto es vacío y
  hay un test que lo exige).

### Sesión 2026-10-02 — PC oficina en Windows 11 (owner + proxy)
- **Fallas encontradas en la PC real, no supuestas**:
  - `eventcreate` rechaza el origen `JSWinProxy`;
  - `get_config()` sin elevar da `PermissionError`;
  - `wmic` no existe;
  - la red está como Pública y la regla de firewall era `Domain,Private`.
- **Tests nuevos (+23, 264 → 287)**:
  - `ReportEventW` con tipo ERROR/INFORMATION y su caso de fallo, con una DLL falsa para no escribir en el Event Log real;
  - huella con y sin `wmic`, que da el mismo resultado con los mismos valores, y la huella legacy aceptada;
  - `push_session_cookie` y `_verificar_proxy` sin `config.yaml` legible;
  - `proxy_local_url_seguro`, tomando el puerto de la extensión;
  - `CREATE_NO_WINDOW` en la consola owner y en `secretos`;
  - ACL por SID;
  - guardas estáticas del `.bat`: firewall `Any` con rangos, sin pipe con `!PROXY_PORT!`, `-m pip`, health check con errorlevel diferido.
- **Pruebas reales**:
  - el evento 101 disparó la tarea del popup, también con una caducidad real a las 18:29:48;
  - portapapeles privado: se puede pegar después de cerrar la consola, y la limpieza a los 60 s funciona;
  - `.bat` de prueba aislado para la lógica de puerto, `pythonw` y health check;
  - `install_service.bat` re-ejecutado completo, con los 13 pasos OK.
- **Bug encontrado al probar**: si la ventana de Tk era la dueña del portapapeles, Tk lo vaciaba al cerrarse. Se pasó a una ventana de mensajes propia.
- Detalle completo: [`actualizacion-windows-11/verificacion.md`](actualizacion-windows-11/verificacion.md).

### Sesión 2026-09-30 — logo, botones de limpiar y tabla comercial de scores
- **Test rojo primero**: `clasificar_score()` (rango de 100 puntos, riesgo,
  categoría y color) con 16 bordes parametrizados (0, 200, 201, 300, 301, 400,
  401, 423, 600, 601, 800, 801, 862, 900, 901, 999), `vendible` solo >200, y
  entradas inválidas (`None`, -1, 1000, "abc", 4.5, `True`) → `None`. Reemplazó
  los 5 tests de `_bootstyle_riesgo` (el riesgo de WinForce ya no se usa).
- **Lo no testeable con pytest** (Tk) se verificó con una `App()` real y
  `mainloop()`: 150/250/423/650/862/sin puntaje (texto, color, rango, portapapeles,
  leyenda) y los botones de limpiar. Un fallo del propio script de prueba (insertar
  el DNI dos veces) parecía un bug de la app; se repitió con el campo limpio.
- **Ruff B007** (variables de bucle sin usar) → `next(f for f in _TABLA_SCORE ...)`.
- **Ajuste tras revisar el .exe**: logo correcto + posición junto a los campos +
  icono de borrador; `_recortar_margen()` con su test. 235 → **264 tests**.

### Sesión 2026-09-29 (tercera parte) — bug real: el score de RUC fallaba con "campos faltantes"
- **Origen**: probando la app real, un RUC (`10096548031`) fallaba con
  `HTTP 502: "Error de score: Por favor, corregir los campos faltantes"` —
  WinForce no dice cuál campo falta. DNI ya funcionaba (verificado
  2026-09-25); RUC nunca se había probado contra WinForce real.
- **Hipótesis descartada con datos**: se probó RUC con y sin coordenadas
  contra el proxy real (mismo error en ambos casos) — descarta que las
  coordenadas sean la causa. Se había puesto un guard en la GUI basado en
  esa hipótesis y se **revirtió** de inmediato al quedar refutada (no tenía
  sentido dejar un mensaje que afirmaba una causa falsa).
- **Causa real, encontrada con una captura**: el usuario corrió
  `tools/captura.py`, hizo un score de RUC real desde la interfaz de
  WinForce (exitoso: Puntaje 575/ALTO), y se comparó ese payload campo por
  campo contra `validar_score()`. Dos diferencias:
  1. `data[tipo_doc]` usa el **Catálogo 06 de SUNAT** (1=DNI, 4=CE, 6=RUC),
     no la tabla interna de la app (1=DNI/2=CE/3=RUC) que sí alimenta
     correctamente `tipo_doc_value`/`tipo_doc_text`. DNI funcionaba porque
     en ambas tablas DNI=1 — coincidencia que ocultó el bug hasta probar RUC.
  2. El campo de longitud se llama `logintud` en WinForce (typo real de
     ellos) — con `longitud` (bien escrito) WinForce simplemente no lo ve.
- **Fix**: `TIPO_DOC_SUNAT` (NUEVO en `core/api.py`) para `data[tipo_doc]`;
  `TIPOS_DOCUMENTO` se sigue usando solo para `tipo_doc_value`/`tipo_doc_text`;
  la clave del payload pasa de `"longitud"` a `"logintud"`.
- **2 tests nuevos** en `test_api.py` (la tabla SUNAT difiere de la interna
  para RUC; el payload de un RUC manda `tipo_doc=6` y `tipo_doc_value=3` a
  la vez) + 1 test existente actualizado (`data[longitud]` → `data[logintud]`).
- **Verificado en vivo, dos veces** (con el servicio reiniciado para cargar
  el fix y la sesión renovada — la sesión de pruebas de este día murió y se
  renovó varias veces en el camino): `POST /api/score` para el RUC
  `10096548031` con coordenadas devolvió `Score 575 / ALTO` — **el mismo
  puntaje exacto** que la captura del navegador. Confirma que el "payload
  mínimo" (geodata en blanco) sigue valiendo para RUC una vez corregidos
  esos dos campos — no hizo falta replicar el reverse-geocoding de Equifax.
- **CE queda sin confirmar**: se probó CE `007187041` con `tipo_doc=4`
  (hipótesis, mismo catálogo SUNAT) y también con el `2` de antes — ambos
  devolvieron `success` sin puntaje. No decide la hipótesis (compatible con
  que ese documento de prueba no tenga historial real en Equifax).
- **240 tests, ruff limpio.**

### Sesión 2026-09-29 — reconfirmar antes de declarar la sesión muerta + bitácora de eventos
- **Origen**: el usuario reportó que "a veces la sesión se cierra" sin saber la
  causa (¿otro login?, ¿el proxy se cae?, ¿sin conexión?, ¿la extensión?,
  ¿cerrar el navegador?). Al revisar `logs/winsw.err.log` de esa misma mañana
  apareció un falso positivo real: 10:52:10 sesión renovada → 10:57:40
  `ReadTimeout` de 30s de WinForce en `/health` → 10:58:00 se marcó "MUERTA"
  con esa única respuesta fallida → 10:58:37, tras reiniciar el servicio, la
  misma cookie del keyring se validó sin problema.
- **Rojo → verde**: 11 tests nuevos en `tests/test_proxy.py` (unitarios de
  `_confirmar_muerte()` con los 3 desenlaces VIVA/MUERTA/INDETERMINADO,
  regresión exacta del falso positivo en `_is_session_alive`, y la bitácora:
  `set_session_cookie` escribe `renovada`, `_marcar_sesion_muerta` escribe
  `muerta` con la edad de la cookie calculada releyendo el archivo —no un
  contador en memoria—, un evento sin cookie no calcula edad, un fallo de
  disco al escribir no propaga, y `/admin/status` expone `sesion_eventos`).
- **Implementación**: `_confirmar_muerte()` (NUEVO en
  `validator_app/proxy/server.py`) espera `SESSION_CONFIRM_DELAY_SECONDS` (3s)
  y reintenta `validar_cookie_sesion()` una vez antes de declarar muerte;
  aplicado en los 4 sitios que antes marcaban con un solo chequeo:
  `_is_session_alive`, `_keepalive_registrar_fallo`, `_load_session_cookies` y
  `_relogin_silent`. `_registrar_evento_sesion()` (NUEVO) escribe
  `logs/sesion_eventos.jsonl` (best-effort, `contextlib.suppress`);
  `set_session_cookie()` gana `origen=` (pasado desde `/local/renovar`,
  `/admin/login`, `/admin/rotar`).
- **Aislamiento**: dos fixtures autouse nuevas en `tests/conftest.py` —
  `bitacora_sesion_aislada` (redirige `EVENTOS_LOG_PATH` a `tmp_path`, mismo
  patrón que `keyring_en_memoria`) y `sin_espera_de_confirmacion` (pone
  `SESSION_CONFIRM_DELAY_SECONDS` en 0 para no volver la suite lenta).
- **Compatibilidad**: los 47 tests ya existentes de `test_proxy.py` siguieron
  pasando sin tocarlos — los que mockeaban `core_api.validar_cookie_sesion`
  con un único `side_effect` (una excepción, no una lista) ya cubrían la
  reconfirmación de forma transparente, porque `mock` la vuelve a lanzar en
  cada llamada.
- **Documentación**: [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md) (sección nueva "¿Por qué
  se cerró la sesión?" con tabla de patrones + qué SÍ/NO mata la sesión),
  [`anotaciones.md`](anotaciones.md) (sección `## B` nueva), `docs/diagramas/02-estados-sesion-proxy.puml`
  (estado `Reconfirmando` + nota de la bitácora).
- **Verificación**: 235 tests, ruff limpio. La verificación en vivo (reiniciar
  el servicio real, renovar con la extensión, confirmar la línea en el
  archivo) queda para cuando el usuario lo corra en la PC del proxy — no es
  reproducible desde este entorno de desarrollo.

### Sesión 2026-09-25 (cuarta parte) — validar cobertura o score por separado

- **Origen**: con el proxy ya conectando de punta a punta, pedido nuevo: el botón
  VALIDAR exige coordenadas Y documento siempre; se pidió desacoplarlos para que
  cada chequeo funcione con su propio dato.
- **Decisiones tomadas con el usuario antes de tocar código**: un solo botón
  "VALIDAR" que detecta qué campo(s) se llenaron (no dos botones separados); y
  verificar en vivo, antes de cerrar el cambio, que WinForce acepta el score sin
  coordenadas (nunca probado así) — con un DNI de prueba real, no inventado.
- **Rojo**: `test_score_payload_sin_coordenadas_manda_vacio` en `test_api.py`
  falló con `TypeError: float() argument must be a string or a real number, not
  'NoneType'` en `_formato_coordenada(lon)` — exactamente el bug que el cambio
  tenía que evitar.
- **Verde**: `core/api.py::validar_score()` acepta `lat`/`lon` en `None` y los
  manda en blanco en el payload (`data[latitud]=""`), mismo patrón que los ~19
  campos de geodata opcionales ya probados (decisión "payload mínimo",
  2026-08-27). Propagado sin lógica nueva por `proxy/server.py::ScoreRequest`
  (`float | None`) y `proxy/client.py::ProxyClient.validar_score()` (el body ya
  mandaba las claves `lat`/`lon` siempre; `None` serializa a `null`, que Pydantic
  ya acepta con el campo opcional).
- **GUI (`main_window.py`)**: `_validar()` deja de exigir ambos campos — cada uno
  se parsea solo si tiene texto, y el único error es si los dos quedan vacíos.
  `_validar_en_hilo()` decide con un único cliente ("proxy" o standalone) usando
  la MISMA lógica: cobertura solo si hay coordenadas; score con esa cobertura si
  hay ambos datos (igual que siempre) o directo con `cobertura="NO"` si es solo
  documento. Se destapó un detalle al unificar: `ProxyClient.validar_cobertura`
  devuelve una dataclass (`.hay_cobertura`), pero el core standalone devuelve un
  dict plano (`["hay_cobertura"]`) — la rama standalone ya no puede llamar al
  `.validar()` combinado de siempre (que ocultaba esa diferencia) porque ahora
  hace falta leer la cobertura ANTES de decidir el score. Fix: helper nuevo
  `_a_dict()` (`objeto.__dict__ if hasattr(objeto, "__dict__") else objeto`) que
  normaliza cualquiera de las dos formas a dict antes de leerla.
- **Smoke headless** (no hay test de GUI dedicado, por convención del proyecto):
  script con un cliente falso que cuenta llamadas, cubriendo los 4 casos (solo
  coordenadas, solo documento, ambos con cobertura, ambos sin cobertura) — los 4
  se comportaron como se diseñó, sin llamadas de más.
- **Verificación en vivo contra WinForce real** (el paso de mayor riesgo del
  cambio): se intentó primero leer la cookie de sesión directo del keyring de
  esta PC para no pedirle nada al usuario, pero `keyring.get_password("JSWinProxy",
  "credentials_cookies")` no encontró nada — la cookie vive en el almacén de
  **LocalSystem** (la cuenta con la que corre el servicio), que está aislado
  incluso de un usuario Administrador interactivo; es la misma razón de fondo
  por la que la Etapa 0.5 tuvo que construir el puente HTTP `/local/renovar` en
  vez de compartir el keyring. Se le pidió entonces al usuario el `PROXY_TOKEN`
  (usado solo en memoria para la prueba puntual, nunca escrito a disco) y que
  reiniciara el servicio para que cargara el código nuevo. Primer intento →
  HTTP 422 (`lat`/`lon` seguían siendo obligatorios: el servicio corría el
  código viejo). Tras el reinicio → `POST /api/score` con `lat`/`lon` en `null`
  para el DNI de prueba `10412031` devolvió HTTP 200 con `Score 862 / BAJO
  riesgo` — confirma que WinForce no necesita coordenadas para el score. El
  script descartable usado para esto no se commiteo (vivió en el scratchpad de
  la sesión). `10412031` queda fijado como DNI de prueba del proyecto de ahora
  en adelante (pedido explícito del usuario).
- 209 → **212 tests**, ruff limpio.

### Sesión 2026-09-25 (tercera parte) — el instalador no abría el puerto en el Firewall de Windows

- **Origen**: con la IP ya corregida (primera parte de la sesión), el mismo agente
  pasó de `WinError 10061` a `Timeout tras 5.0s conect / 10.0s lectura`. El cambio
  de tipo de error es la pista clave: un puerto sin regla de firewall hace que
  Windows Firewall **descarte** el paquete en silencio (comportamiento DROP por
  defecto) en vez de **rechazarlo** — el cliente espera hasta agotar el timeout en
  vez de recibir un rechazo inmediato. Esto confirma que la IP/puerto ya estaban
  bien.
- **Investigación**: `install_service.bat` ya tenía al final una nota con el
  comando `New-NetFirewallRule` correcto, pero solo lo **imprimía** — nunca lo
  ejecutaba. Gap ya anotado como pendiente en [`AGENTS.md`](AGENTS.md)/[`Roadmap.md`](Roadmap.md)/
  [`PlanesAprobados.md`](PlanesAprobados.md) desde el ensayo del 2026-09-18.
- **Rojo**: 3 tests nuevos/ajustados en `tests/test_install_bat.py` — el ajuste de
  `test_extension_manual_...` (marcadores `[7/13]`/`[8/13]` que aún no existían) y
  2 tests completamente nuevos (`test_regla_de_firewall_...`,
  `test_uninstall_quita_la_regla_de_firewall`) fallaron como se esperaba
  (`IndexError`/`AssertionError`); el resto de la suite (3 tests del archivo)
  seguía en verde.
- **Verde**: nuevo paso `[11/13]` en `install_service.bat` (antes 12 pasos,
  ahora 13 — todas las etiquetas `[N/12]` se renumeraron a `[N/13]` con un `sed`
  masivo, ya que las 23 ocurrencias eran genuinos marcadores de paso, verificado
  con `grep` antes de tocar nada para no reescribir por accidente el CIDR
  `172.16.0.0/12` de `allowed_networks`). El paso es idempotente
  (`Get-NetFirewallRule -DisplayName 'JSWinProxy API'`) y, si hace falta, crea la
  regla con `New-NetFirewallRule -LocalPort !PROXY_PORT!` (el puerto real de esa
  instalación, no uno fijo); un fallo cae a un `[WARN]` con el comando manual de
  fallback, sin abortar la instalación (mismo patrón que el paso 7, que ya avisa
  en vez de fallar cuando la extensión no se puede forzar por política en una PC
  no gestionada). Los pasos viejos 11/12 (tarea de aviso / icono) se renumeraron a
  12/13 junto con sus variables `R11`→`R12`/`R12`→`R13`. `uninstall_service.bat`
  gana `Remove-NetFirewallRule -DisplayName 'JSWinProxy API'`.
- **Guarda nueva de alcance general**: `test_los_pasos_numerados_son_consistentes`
  extrae todos los `echo [N/TOTAL]` del archivo (con `re.MULTILINE` y anclado a
  `^echo \[` para no confundir con el CIDR) y exige un único `TOTAL` con `N`
  consecutivos `1..TOTAL` — pensada para que la próxima vez que alguien
  agregue/quite un paso y olvide renumerar uno, el test lo agarre solo, en vez de
  descubrirse en producción como esta vez.
- **Se le dio al usuario, en paralelo, el comando manual** para desbloquear el
  agente ya mismo en la PC del proxy, sin esperar a que este fix se probara.
- 206 → **209 tests**, ruff limpio. No se pudo ejecutar el `.bat` real desde este
  entorno (requiere Windows admin interactivo) — queda pendiente de smoke test en
  la próxima instalación/reinstalación real.

### Sesión 2026-09-25 (segunda parte) — el chequeo de actualización siempre "encontraba" una versión nueva

- **Origen**: al cerrar la primera parte de la sesión, se reportó como pendiente
  fuera de alcance que `updater/check.py:41` comparaba el commit embebido contra
  `release["target_commitish"]`. El usuario pidió revisarlo, y de paso señaló que
  esto no debería obligar a publicar un Release por cada commit.
- **Investigación**: `gh release view v2026.09.22 --json targetCommitish` y
  `gh release view v2026.09.25 --json targetCommitish` devuelven ambos
  literalmente `"main"` — confirmado que `target_commitish` es el nombre de la
  rama sobre la que se creó el tag, nunca un SHA. Como `version.BUILD_COMMIT` sí
  es un SHA real (`git rev-parse HEAD`), la comparación `commit_remoto ==
  version_actual()` era imposible de cumplir: `hay_actualizacion()` devolvía
  "hay una versión nueva" **siempre**, sin importar si el `.exe` ya era el
  último.
- **Rojo**: 8 tests nuevos/modificados en `tests/test_updater.py` que mockean
  `check._commit_de_tag` (todavía inexistente) en vez de depender de
  `target_commitish` → `AttributeError` confirmado en los 8, el resto de la
  suite (10 tests) seguía en verde.
- **Verde**: `_commit_de_tag(tag_name)` (NUEVO) pide
  `GET /repos/{owner}/{repo}/commits/{tag_name}` — ese endpoint resuelve un tag
  igual que un SHA o una rama — y devuelve `resp.json()["sha"]`; cualquier
  excepción (red, 404) se loguea y devuelve `None`. `hay_actualizacion()` ahora
  saca `tag_name` de `release["tag_name"]` y resuelve el commit real con
  `_commit_de_tag()` en vez de leer `target_commitish`. Un `None` de
  `_commit_de_tag` (fallo de red al resolver el tag) hace que
  `hay_actualizacion()` devuelva `None` — se prefiere no nagear a un falso
  positivo.
- **Verificación real** (no mockeada): `check._commit_de_tag("v2026.09.25")`
  contra la API real de GitHub devolvió `ec575f3f354655bde554f626fcbc2ea39e12f59d`,
  exactamente el commit que `build.ps1` había embebido en el `.exe` publicado en
  ese Release — confirma que el fix resuelve el commit correcto en un caso real,
  no solo en los mocks.
- **Decisión de proceso**: no se publica un Release nuevo por este fix — no
  cambia nada que el agente ya instalado necesite, y el usuario pidió que los
  Releases dejen de ir atados a cada commit. Solo commit + push.
- 201 → **206 tests**, ruff limpio.

### Sesión 2026-09-25 — "URL para los agentes" en la consola owner (fix WinError 10061)

- **Origen**: primer despliegue real con agente y owner en PC distintas. Al
  configurar el agente con `http://localhost:8080`, falló con
  `[WinError 10061] ... denegó expresamente dicha conexión`. Causa:
  `localhost`/`127.0.0.1` en la PC del agente apunta al propio agente, no a la
  PC del proxy — nunca se había probado antes con agente y proxy separados.
- **Rojo**: se escribieron 8 tests en `tests/test_owner_app.py` contra funciones
  que todavía no existían (`detectar_ip_lan`, `url_para_agentes`,
  `puerto_proxy_local`) → `AttributeError` confirmado en las 8, resto de la suite
  intacta (22 pasando).
- **Verde**: `detectar_ip_lan(socket_factory=..., resolver=...)` — método
  principal con un socket UDP conectado a `8.8.8.8:80` (no envía nada; UDP
  `connect()` solo fija la ruta) y `getsockname()[0]`; respaldo con
  `socket.getaddrinfo(gethostname(), ...)` si no hay ruta por defecto (`OSError`,
  por ejemplo sin red); ambos caminos descartan loopback y APIPA
  (`ipaddress.ip_address(...).is_loopback/.is_link_local`). `url_para_agentes()` y
  `puerto_proxy_local()` (reutiliza `_url_proxy_local()` ya existente) son
  triviales. Los 4 parámetros de fábrica (`socket_factory`/`resolver`) siguen el
  mismo patrón de inyección que `runner=subprocess.run` en el resto del archivo,
  para no depender de la red real en los tests.
- **UI**: campo de solo lectura + botón Copiar en el recuadro "Proxy y sesion
  WinForce", relleno desde el mismo hilo de `actualizar_estado()` que ya consulta
  `/health`. `_copiar_de_entry` gana un parámetro `limpiar: bool = True` porque
  la URL no es secreta (no debe borrarse del portapapeles a los 60s como los
  tokens).
- **Verificación manual** (no automatizable: depende de la red real de esta PC):
  `detectar_ip_lan()` devolvió `192.168.18.49`, coincide con `ipconfig`.
- **Ruff**: dos líneas >100 columnas (el `Entry` nuevo y un test) — cortadas.
- 193 → **201 tests**, ruff limpio.

### Sesión 2026-09-21 — Credenciales en la consola owner y `/admin/*` loopback-only

- **Rojo (falso, hallado a mano)**: `test_ruta_instalacion_servicio_no_instalado_cae_a_
  desarrollo` asumía que `validator_app/proxy/config.yaml` no existía en el repo para
  probar el fallback de `ruta_instalacion`. Falló porque ese archivo **sí existe** en
  esta PC (gitignored, de un ensayo previo): el test dependía del filesystem real, no
  de un estado controlado. **Verde**: se monkeypatcheó `Path.exists` en vez de asumir
  el estado de la PC — mismo principio que `conftest.py` aplica desde el 2026-09-18.
- **Efecto colateral del cambio a loopback**: la fixture `client` de `test_proxy.py`
  (IP `10.0.0.5`, dentro de `allowed_networks` pero no loopback) se usaba también para
  los tests de `/admin/*`. Al restringir `/admin/*` a `127.0.0.1`, esos tests pasaron
  a una fixture nueva `admin_client` (IP `127.0.0.1`); se agregó
  `test_admin_config_rechaza_ip_no_local_403` para cubrir el caso que antes no existía:
  una IP en la whitelist de LAN pero no loopback debe seguir dando 403 en `/admin/*`.
- **Calidad**: **178 tests**, suite completa en verde.

**Segunda mitad de la sesión — releases de owner + agente**

- **Bug real, no en el plan original**: al implementar la publicación conjunta de
  ambos `.exe` en un mismo Release de GitHub, se encontró que
  `validator_app/updater/check.py::hay_actualizacion()` elegía el asset por
  `nombre.lower().endswith(".exe")` — con dos `.exe` en el release (agente +
  owner), podía devolver el equivocado y el agente intentaría autoactualizarse
  con el binario del owner. Mismo problema en
  `download.py::extraer_checksum()`: un solo `re.search` sobre todas las notas
  del release podía extraer el hash del owner y compararlo contra el `.exe` del
  agente descargado, lo que habría hecho fallar la verificación de integridad
  siempre (checksum nunca coincide).
- **Verde**: `check.py` compara por nombre exacto (`NOMBRE_ASSET_AGENTE`);
  `extraer_checksum(notas, nombre_archivo)` recorta las notas al bloque de ese
  archivo antes de buscar el hash. No existía cobertura de `validator_app/
  updater/` — se agregó `tests/test_updater.py` (13 casos), incluyendo un caso
  específico que reproduce el bug (release con los dos assets, el del owner
  primero en la lista) para que no regrese.
- **Verificación en vivo, no solo unitaria**: tras publicar el Release real
  (`v2026.09.21`), se simuló un `.exe` viejo contra la API real de GitHub y se
  confirmó que detecta la actualización, elige el asset del agente (con el del
  owner presente en el mismo release) y extrae el checksum correcto.
- **Calidad**: **191 tests**, suite completa en verde, ruff limpio.

### Sesión 2026-09-18 — Ensayo del instalador y del proxy en la PC de desarrollo

- **Bug del paso 5 (rojo encontrado a mano)**: la primera corrida elevada de
  `install_service.bat` abortaba en el paso 5. Causa (reproducida con `cmd /c`): un `)`
  sin escapar dentro de un `echo` en un bloque `( ... )` cierra el bloque y CMD aborta
  al parsearlo entero. **Verde**: se escaparon 7 líneas y `tests/test_install_bat.py`
  falla si vuelve a aparecer un `)` sin escapar en un `echo` indentado (probado contra la
  versión anterior: detecta esas 7 líneas).
- **Trampa**: dentro de `set "VAR=..."` (entre comillas) los `^(`/`^)` se imprimen
  literales; ahí los paréntesis van sin escapar.
- **Aislamiento (incidente)**: con `config.yaml` instalado (ACL SYSTEM/Administradores)
  37 casos de `test_proxy.py` fallaban con `PermissionError` al correr sin elevar.
  `conftest.py` gana `sin_config_yaml_real` (apunta `yaml_file` a un archivo inexistente,
  mismo patrón que `test_config.py`). Regla: ningún test depende de archivos reales de la PC.
- **Consola owner**: "Proxy: falta configurar el servicio" no era Chrome ni la sesión.
  Primero `PermissionError` (ACL) y, en el `.exe`, `ValidationError` (no existe
  `config.yaml` en el bundle). `_url_proxy_local()` cae al puerto por defecto ante
  cualquier fallo; el estado real lo da `/health`. Botón **Reiniciar servicio** con
  runner inyectable para testear sin PowerShell ni UAC.
- **Whitelist**: `localhost` daba 403 (`127.0.0.1` fuera de `allowed_networks`). Fix +
  tests: loopback permitido (v4 y v6) y las tres IP públicas del router bloqueadas.
- **Lección operativa**: un fix del servidor no cuenta hasta reiniciar el servicio; los
  logs (`winsw.wrapper.log`, `winsw.out.log`) delataron que corría el código viejo.
- **Calidad**: **157 tests**, `ruff check .` limpio. Los `ruff format` pendientes son
  previos (`main_window.py`, `generar.py`) y no se tocaron.

### Sesión 2026-09-16 — Activación RSA real y consola del owner

- **Rojo**: no existían pruebas de activación y `PUBLIC_KEY_PEM` era un
  placeholder, por lo que `activacion_disponible()` devolvía `False`.
- **Verde**: `tests/test_activation.py` valida que la clave pública de producción
  está configurada y que una firma RSA correcta se acepta mientras que una huella
  distinta se rechaza. La clave pública se derivó del PEM local sin imprimir la
  privada; una comprobación independiente firmó una huella temporal y la verificó.
- **Generador/UI**: `generar.py` expone carga y firma reutilizables; tests cubren
  llave indicada, PEM ausente y ruta al lado del `.exe` empaquetado. Se creó
  `generator/owner_app.py` con generación de códigos, estado del proxy/servicio y
  renovación asistida. Sus tests cubren normalización de huella y lectura del
  estado del servicio.
- **UX encontrada en prueba real**: el primer intento falló por una copia
  incompleta/incorrecta. Se añadieron **Copiar huella** y **Pegar código**,
  validación estricta `XXXX-XXXX-XXXX-XXXX` y diagnósticos distintos para código
  incompleto, formato inválido y código de otra PC.
- **Prueba manual**: el owner generó el código con `private_key.pem`, el agente lo
  pegó y la activación terminó correctamente en esta PC.
- **Calidad**: **141 tests** de la suite completa, Ruff y `git diff --check` en
  verde; se construyeron en secuencia los ejecutables de agente y owner. Los
  builds PyInstaller no deben correr en paralelo porque comparten caché temporal.

### Sesión 2026-09-09 — Incidente: la suite envenenaba el keyring real

- **Problema**: `test_proxy.py::test_set_session_cookie_limpia_session_dead_since`
  llamaba a `pa.set_session_cookie("cookie-nueva")` sin mockear `keyring`.
  `set_session_cookie` → `_save_session_cookies()` → `keyring.set_password(...)`
  escribía `{"PHPSESSID": "cookie-nueva"}` en el **Credential Manager real** bajo
  `JSWinProxy/credentials_cookies` — exactamente la clave que
  `server._load_session_cookies()` lee al arrancar el proxy.
- **Síntoma**: tras cualquier `pytest`, reiniciar el proxy restauraba esa cookie
  de pega, `/health` decía `logged_in:true` y todo `/api/*` devolvía el HTML de
  login de WinForce. Se descubrió al restaurar `keepalive_interval` a 900.
- **Fix**: `tests/conftest.py` NUEVO — fixture **autouse** `keyring_en_memoria`
  que sustituye `keyring.{get,set,delete}_password` por un dict por test. Nadie
  más tocaba el keyring real (`test_session_config` ya lo mockeaba;
  `test_login_asistido` mockea `save_session_to_keyring`). Bonus: la suite bajó
  de 5.3s a 2.1s (las llamadas reales al Credential Manager de Windows son lentas).

### Sesión 2026-09-09 — Patrón: aislar los efectos de sistema de la Etapa R

- El aviso de "sesión muerta" escribe en el **Registro de Eventos de Windows**
  (`eventcreate`) y hace un POST a un webhook — efectos de sistema reales, la
  misma clase de fuga que el keyring.
- `conftest.py` gana un 2º fixture autouse: `avisos_capturados` sustituye
  `ProxyValidatorAPI._disparar_aviso` por un registrador síncrono
  (`list[(evento, detalle)]`, sin hilos, sin subprocess, sin red). Los tests que
  verifican el aviso piden el fixture y assertan sobre la lista.
- `tests/test_client.py` NUEVO: usa `httpx.MockTransport` para simular respuestas
  del proxy sin servidor. Contrato clave verificado: **un 503 es terminal**
  (`ProxySesionCaducadaError`, 1 sola petición, sin reintentos).
- Regla reforzada: **cualquier test que ejerza código con efectos de sistema
  (keyring, Event Log, red, ficheros fuera de tmp) se aísla en `conftest.py`,
  no test por test.**

### Sesión 2026-09-08 — Incidente: `taskkill` cerró todo Chrome de la máquina
- **Problema**: al limpiar un Chrome zombie de un smoke test del login asistido /
  la extensión, se usó `taskkill /F /IM chrome.exe /T` → cerró **todos** los
  procesos `chrome.exe` de la máquina (incluido el navegador normal del usuario,
  con sus pestañas). Chrome ofreció restaurar al reabrir; sin pérdida real, pero
  disruptivo.
- **Causa**: `/IM chrome.exe` matchea por nombre de imagen, no por el árbol de
  procesos del test. Playwright con `channel="chrome"` / `launch_persistent_context`
  deja procesos hijo que a veces sobreviven al script si se mató Python antes de
  tiempo (`timeout`).
- **Lección** (para futuros smoke tests con navegador):
  - Matar **solo el PID** del navegador del test. Si escucha un puerto (proxy):
    `netstat -ano | findstr :8080` → `taskkill /F /T /PID <pid>`.
  - Nunca `/IM chrome.exe`.
  - Los perfiles de prueba (`validator_app/proxy/.browser_profile/`,
    `.extension_build/`) se borran aparte con `rmdir /s /q` **después** de cerrar
    ese proceso (si no, "Device or resource busy").
  - Mejor: dar a `capturar_php_sessid_asistido()` / los smoke un `timeout_min`
    pequeño y dejar que cierre el contexto por su cuenta (`context.close()`), en
    vez de matar Python con `timeout`.

### Sesión 2026-09-08 — Fase 4: cubrir la capa FastAPI del proxy
- Fixture `client` en `tests/test_proxy.py`: `ProxyConfig` con `proxy_token` /
  `admin_key` conocidos y `allowed_networks=["127.0.0.0/8","10.0.0.0/8"]`;
  `server.get_config` y `server.get_proxy_api` monkeypatcheados;
  `TestClient(server.app, client=("10.0.0.5", 5000))`.
- 14 tests: `/health` (público); `/api/cobertura` y `/api/score` OK con
  `X-Proxy-Token` (proxy mockeado), token malo → 401, IP fuera de
  `allowed_networks` → 403, documento inválido → 422; `/admin/config` sin key →
  401 / con key → 200; `/admin/login` y `/admin/rotar` → `set_session_cookie`;
  `/admin/status` → bloque `keepalive`; los 3 exception handlers
  (`LoginError`→401, `ScoreError`→502, `APIError`→502); `_ip_in_allowed_networks`
  (unit directo).
- **104 tests, ruff limpio.** Ninguno destapó un bug en `server.py` — la capa HTTP
  del proxy quedó cubierta sin cambios de código.

### Sesión 2026-09-08 — Fase 3: diálogo de cookie en la GUI (arregla standalone)
- [TDD rojo] `tests/test_session_config.py` NUEVO (6 tests). Fake de `keyring`
  (dict) por `monkeypatch` + `core.api.validar_cookie_sesion` mockeado:
  roundtrip `guardar/cargar/borrar`; `validar_y_guardar` recorta espacios y
  guarda solo si la validación pasa; cookie mala (`LoginError`) → propaga y NO
  guarda; cookie vacía → `ValueError`; `cliente_standalone()` devuelve un
  `ValidatorAPI` con `PHPSESSID` inyectada y `_session_max_idle` grande, o `None`.
- [TDD verde] `validator_app/gui/session_config.py` + wiring en `main_window.py`
  (menú + `_abrir_config_sesion` + `_validar_en_hilo` usa `self._session_client`).
- [Verificación] 90 tests, ruff limpio. **Smoke headless**: `App()` arranca, el
  menú "⚙ Configuración" tiene "Configurar Sesión (standalone)", el diálogo abre,
  y sin sesión el estado dice "standalone SIN sesion". (El patrón thread +
  `self.after` es el mismo del diálogo de proxy; funciona con el mainloop real.)

### Sesión 2026-09-08 — Fase 2.5d: extensión de Chrome
- [TDD rojo] `tests/test_proxy.py` estrena **FastAPI `TestClient`** (adelanta parte
  de la Fase 4): `TestClient(server.app, client=("127.0.0.1", N))` para controlar
  `request.client.host`; `get_proxy_api` monkeypatcheado a un `Mock`.
  - `POST /local/renovar` desde `127.0.0.1` → 200, `set_session_cookie` llamado.
  - `POST /local/renovar` desde `10.0.0.9` → 403 (guardia `_es_local`).
  - `set_session_cookie` lanza `LoginError` → 401 (por el `exception_handler` que
    ya existe).
  - `GET /local/estado` → `{session_alive, session_dead_since}` de `get_status`.
- [TDD rojo] `tests/test_instalar_extension.py` NUEVO: `_crx_id` contra su
  definición (sha256 → 32 hex → 0-f a a-p), determinismo, y que cambie con la
  clave; `_render_updates_xml` contiene id/codebase/version.
- [TDD verde] `server.py` (`_es_local` + `/local/*`), `extension/` (manifest MV3 +
  `background.js` + `icon.png` generado con Python), `_instalar_extension.py`.
- [Verificación] 84 tests, ruff limpio. **Smoke real**: `_instalar_extension`
  empaquetó `extension.crx` (2741 B) con `chrome --pack-extension`, generó
  `extension.pem` y calculó un id estable en dos corridas
  (`oclimnkhjeeamemdkdkfdliadmkdafkl`); `updates.xml` correcto; el `winreg` a HKLM
  avisó "sin permisos" sin abortar (correcto sin admin).

### Sesión 2026-09-08 — Fase 2.5: login asistido
- [TDD rojo] `tests/test_login_asistido.py` NUEVO (10 tests). Playwright
  interactivo no se testea en CI → se cubre la lógica pura:
  - `_php_sessid_de_cookies`: filtra la lista de cookies de Playwright por
    nombre + dominio `appwinforce.win.pe`; ignora la `PHPSESSID` de
    `login.microsoftonline.com`; devuelve None si vacía o sin valor.
  - `capturar_php_sessid_asistido` sin Playwright (`_import_sync_playwright`
    monkeypatcheado a `ImportError`) → `LoginAsistidoError` con "--manual".
  - Dispatch de `rotate_creds.main`: `--manual` usa `extract_php_sessid_from_input`
    y NO abre navegador; asistido captura → valida → guarda → `_avisar(ok=True)`;
    fallo de captura o cookie inválida → `_avisar(ok=False)`, exit 1, keyring
    intacto; `--fresh` propaga `fresh=True`; `_avisar` sin tkinter cae a stdout.
- [TDD verde] `login_asistido.py` (perfil persistente, poll de `context.cookies()`,
  overlay), `rotate_creds.py` v2 (dispatch, `_avisar` con `tkinter.messagebox`,
  `_verificar_proxy` extraído).
- [Verificación] 71 tests pasando, ruff limpio. **Smoke real**:
  `capturar_php_sessid_asistido(timeout_min=0)` abre y cierra Chromium sin error y
  lanza `LoginAsistidoError` (esperado sin completar login). `.lnk` de prueba
  creado OK con el one-liner de PowerShell.
- [Añadido] `rotate_creds --preview`: 3 tests (no guarda ni verifica, gana sobre
  `--manual`, fallo de captura avisa). 74 tests, ruff limpio. Abre la ventana sin
  tocar keyring ni `config.yaml` — para probar la UX en desarrollo.
- [Añadido] Chrome real + autofill: `_lanzar_navegador` con `channel="chrome"` y
  fallback a Chromium (2 tests: prefiere Chrome, fallback tras excepción). Se
  probó un flag `--extension` (Bitwarden) y se descartó — el gestor de Chrome
  basta. 76 tests, ruff limpio. Smoke: `_lanzar_navegador` abre Chrome 152 (el
  instalado, no el Chromium empaquetado); UA normal.

### Sesión 2026-09-08 — Fase 2A: keepalive del proxy
- [TDD rojo] `tests/test_proxy.py` NUEVO (abre el archivo de la Fase 4). 12 tests
  sobre `ProxyValidatorAPI` con `core.api` monkeypatcheado (sin red, sin FastAPI
  TestClient todavía): latido perezoso (omitir por tráfico reciente / sin sesión),
  clasificación de un ping fallido (VIVA / TRANSITORIO / SESION_MUERTA /
  INDETERMINADO vía `validar_cookie_sesion()`), `set_session_cookie` limpia
  `session_dead_since`, bloque `keepalive` en `get_status()`, loop async que para
  limpio y sobrevive a un tick que lanza.
- [Prerrequisito] `test_proxy_client_sin_guard_idle_de_120s`: el cliente-core del
  proxy tenía el guard `auto_relogin_if_needed` (`_session_max_idle=120`) que
  lanza `SessionError` en cada hueco > 120 s **antes de tocar la red**; el
  reintento del wrapper volvía a lanzar (nadie resetea `_last_activity`) y
  propagaba. `_get_client()` ahora pone `_session_max_idle = 10**9` (el proxy ya
  gestiona la frescura). Igual que `tools/medir_keepalive.py`, que usa instancia
  nueva por ping para esquivar ese guard.
- [TDD verde] `_keepalive_loop` (`asyncio` en `lifespan`) + `_keepalive_tick`
  (sync, `asyncio.to_thread`), `KeepaliveStatus`, config `keepalive_*`.
- [Verificación] 61 tests pasando, ruff limpio. **Prueba real**: al arrancar el
  proxy en esta PC, el keepalive pingó WinForce con la `PHPSESSID` (muerta) del
  keyring, confirmó la muerte con `validar_cookie_sesion()` y logueó el `ERROR` de
  aviso al owner — el camino de "sesión muerta" quedó ejercitado contra el
  servidor real.

### Sesión 2026-09-08 — Deuda técnica previa a la Fase 2 (sin cambios de código)
- [Problema] `pip install -r requirements.txt` + `python main.py` fallaba con
  `ModuleNotFoundError: httpx`: la GUI (`gui/main_window.py`) importa
  `ProxyClient` (`proxy/client.py`, que hace `import httpx`) siempre, y
  `proxy/__init__.py` también. `httpx` solo estaba en `requirements-proxy.txt`.
  El build no lo notaba porque `requirements-dev.txt` arrastra el de proxy.
  → **Solución**: `httpx>=0.27` movido a `requirements.txt`; quitado el duplicado
  y los comentarios falsos de `requirements-proxy.txt`.
- [Metadatos] `pyproject.toml` `requires-python` bajado de `>=3.14` a `>=3.12`
  (piso real: los tests corren en 3.12 desde 2026-08-27, cero sintaxis 3.13/3.14
  en el código); `ruff target-version = "py312"`. Requisito de versión unificado
  en `>=3.12` en README, `docs/proxy-*.md`, [`README_PROXY.md`](README_PROXY.md), `install_service.bat`.
- [Docs] Creados los snapshots faltantes [`resumenes/2026-09-04.md`](resumenes/2026-09-04.md) y
  [`resumenes/2026-09-05.md`](resumenes/2026-09-05.md) (recuperados verbatim de git).
- [Verificación] 49 tests pasando, ruff limpio (sin cambios respecto a antes).

### Sesión 2026-09-04 — Fase 1 (limpiar login muerto del proxy) + helper compartido
- [TDD rojo] 3 tests nuevos en `tests/test_api.py` para el helper nuevo
  `validar_cookie_sesion()`: cookie válida (no lanza), cookie inválida/
  expirada (`LoginError`), respuesta HTML en vez de JSON (`LoginError`,
  reusa `FakeHtmlResponse`). Se agregó `FakeCookieJar` (dict con `.set()`
  al estilo `requests.cookies.RequestsCookieJar`) a `FakeSesion.cookies`,
  que antes era un dict plano sin ese método.
- [TDD verde] `core/api.py`: nuevo `validar_cookie_sesion(php_sessid)`
  (reutiliza `ValidatorAPI._verificar_sesion_activa`, no duplica el parseo
  de `operador.php`). `rotate_creds.validate_session_cookie()` reescrito
  para delegar en el helper. `server.py`: `/admin/login`/`/admin/rotar`
  pasan a `{php_sessid}`; `_relogin_silent()` reescrito (recarga+revalida
  cookie del keyring en vez de login programático inviable); `session_alive`
  agregado a `/health`/`/admin/status`.
- [Verificación] 40 tests pasando, ruff limpio.
- Detalle completo en [`PlanesAprobados.md`](PlanesAprobados.md) (Fase 1) y [`ResumenDelDia.md`](ResumenDelDia.md).

### Sesión 2026-08-21 — Primer intento real + diagnóstico de login
- [Prueba real] El usuario ejecutó `probar_core_gui.py` con sus credenciales
  (pegadas del portapapeles) → `[ERROR LOGIN] No se pudo iniciar sesion (la sesion
  no quedo activa).` Las mismas credenciales SÍ funcionan en el navegador.
- [Hipótesis] 1) Espacios/saltos de línea invisibles al pegar (el navegador los
  recorta; el script los enviaba tal cual). 2) `operador.php` devolviendo HTML
  (WAF/headers) — indistinguible porque el mensaje no daba detalles.
- [TDD rojo] Tests nuevos: `test_espacios_de_portapapeles_se_recortan` (strip de
  usuario/contrasena/coords/documento) y diagnóstico de login: HTML en operador
  debe incluir status/content-type/body en el mensaje (`FakeHtmlResponse`), JSON
  sin éxito debe incluir el `comment`. Nota: `resp.headers.get("content-type")`
  es case-sensitive en dicts comunes (requests usa CaseInsensitiveDict); el
  diagnostico ahora recorre headers comparando en minúsculas.
- [TDD verde] `prueba_core.ejecutar_prueba` hace `.strip()` de las 4 entradas;
  `api._diagnostico(resp)` resume respuestas (HTTP, content-type, body 80 chars,
  SIN datos sensibles); `_verificar_login`/`_verificar_sesion_activa` incluyen el
  diagnóstico en sus mensajes.
- [Estado] Pendiente que el usuario re-ejecute la GUI: si vuelve a fallar, el
  nuevo mensaje mostrará exactamente qué respondió cada endpoint.
- [Verificación] 35 tests pasando, ruff limpio.

### Sesión 2026-08-21 — Arnés gráfico de prueba core
- [Dato] El usuario intentó `probar_core.py` en consola y le confundió que la
  contraseña no apareciera al escribirla (comportamiento NORMAL de `getpass`).
  → Decisión: crear versión gráfica (Tkinter), coherente con que los usuarios
  finales no usan consola.
- [TDD rojo] Creados 6 tests (`tests/test_prueba_core.py`) para la lógica
  reutilizable `validator_app/gui/prueba_core.ejecutar_prueba()` (mockea
  `api.obtener_cliente`; flujo OK, sin cobertura, login inválido, coordenadas
  malas, documento malo, campos vacíos). Fallaban: módulo inexistente.
- [TDD verde] Implementado `prueba_core.py`: devuelve líneas de salida; los
  errores van como líneas `[ERROR ...]` (login/cobertura/score separados).
- [GUI] Creado `tools/probar_core_gui.py` (Tkinter): contrasena oculta con
  `show="*"`, validación en hilo aparte (`threading`) + `after()` para pintar,
  botón deshabilitado mientras valida. Smoke test OK (ventana instancia).
- [Problema] `W292` sin newline final (3 archivos nuevos) → `ruff check . --fix`.
- [Verificación] 31 tests pasando, ruff limpio.

### Sesión 2026-08-19 (tarde) — Retoma desde otra máquina
- [Entorno] Python 3.14.7 instalado (winget) y añadido al PATH de usuario; tras la
  instalación los comandos `python`/`pip` seguían sin resolver hasta abrir una
  terminal nueva o usar la ruta completa
  (`C:\Users\<user>\AppData\Local\Programs\Python\Python314\python.exe`).
- [Entorno] `pip install -e .` fallaba: "Multiple top-level packages discovered in
  a flat-layout: ['generator', 'validator_app']". → Añadir `[project]` +
  `[tool.setuptools.packages.find]` (`include = ["validator_app*"]`) a
  `pyproject.toml`.
- [Problema] `tests/test_captura_guard.py` no colectaba: `ModuleNotFoundError:
  No module named 'playwright'`. → Instalar dependencias dev (`playwright`,
  `pytest`, `ruff`, `pyinstaller`) + `python -m playwright install chromium`.
- [Problema] `W292` (sin newline al final) en `tools/probar_concurrencia.py`.
  → `ruff check . --fix`.
- [Verificación] 25 tests pasando y ruff limpio en la máquina nueva.

### tests/test_api.py — núcleo (nuevo, 14 casos)
Proceso seguido para cada caso:
1. **Rojo**: se escribió el test primero (responde simuladas con FakeResponse/FakeSesion).
2. **Fallo esperado**: `NotImplementedError` del stub de `api.py` (los tests no podían
   pasar porque el core no existía).
3. **Verde**: se construyó `validator_app/core/api.py` + `core/session.py`.
4. **Refactor**: ajustes de estilo/typing por ruff.

### Problemas encontrados y soluciones
| Problema | Causa | Solución |
|---|---|---|
| `test_login_ok` lanzaba `LoginError` y hacia peticiones HTTP reales | `login()` crea la sesión con `session.crear_sesion()` (sesión real), ignorando el `FakeSesion` que el test asignaba a `_sesion` | Mockear `validator_app.core.session.crear_sesion` con `unittest.mock.patch(..., return_value=FakeSesion)` |
| `test_score_parsea_reporte` fallaba con `AttributeError: 'str' object has no attribute 'get'` | El test codificaba el reporte Equifax con DOBLE `json.dumps`, pero la respuesta real es de UNA sola capa: `data` = `json.dumps(reporte)` (el `json.loads` de `data` ya devuelve el dict) | Verificar la codificación real leyendo el body crudo de `tools/captura.json`; corregir el fixture a una sola codificación |
| Mismos `AttributeError` en `test_score_payload_incluye_documento` y `test_validar_flow_con_cobertura` | Misma causa: fixture doble-codificado | Misma solución (fixture corregido) |
| `E501` líneas >100 | Test muy largo | Partir la línea / extraer variable |
| `RUF059` variable desempaquetada sin uso | `metodo, url, kwargs = ...` sin usar `metodo`/`url` en algunos asserts | Usar `_` (dummy) en el desempaquetado |
| `W292` sin salto de línea al final | Write sin newline final | `ruff check . --fix` |
| `SIM117` `with` anidados | Dos `with` consecutivos | Combinar en un solo `with (...)` con paréntesis |
| `UP006/UP035/UP045/UP037` | ruff (`target-version = "py312"`) exige typing moderno: `dict` en vez de `Dict`, `X \| None` en vez de `Optional`, sin comillas en anotaciones | `from __future__ import annotations` + `dict[str, ...]` + `Any \| None` |
| `B904` | `raise` dentro de `except` sin encadenar | Añadir `from None` |

### Descubrimiento técnico clave (parser del score)
- La respuesta de `score_cliente` es `{"response":"success","data":"<JSON-string>"}`
  donde `<JSON-string>` es el reporte SOAP de Equifax. Tras `json.loads(respuesta)["data"]`,
  un único `json.loads(...)` ya devuelve el dict (NO doble-codificado).
- Puntaje en `ns3ResumenScoreRP3.Puntaje` (ej: 423), `NivelRiesgo`, y deuda en
  `ResumenDeuda.DeudaTotal`. El parser usa una búsqueda recursiva robusta.

### Sesión 2026-11-20 — actualización obligatoria al abrir el agente (704 → 754 tests)
- [TDD] Rojo primero, luego el código: `test_updater_inicio.py` (`ultimo_release_agente`,
  `es_build_real`, `chequeo_inicio` con proxy/GitHub/sin conexión/descarga hostil, checksum en minúsculas y
  Release sin checksum), `test_version_proxy.py` (`VersionCache`, `GET /api/version`,
  `ProxyClient.obtener_version`), `test_gui_inicio_update.py` (`accion_inicio`, `_inicio`,
  `_resultado_chequeo_inicio`, `_aplicar_update_hilo(continuar_al_fallar)` sin Tk, con `_AppFalsa`).
- Los tests viejos de `consultar_ultimo_release`/`_commit_de_tag` parchean con `lambda:` sin argumentos:
  `ultimo_release_agente` solo pasa `timeout` cuando se pide, para no romperlos.
- **No verificado en vivo**: instalar de verdad desde un `.exe` compilado contra un Release más nuevo
  (ver el plan de verificación manual en `ResumenDelDia.md`).

### Sesión 2026-11-20 (rama `worktree-prototipo-web`) — prototipo de interfaz web (754 → 878 tests, 9 en rojo)
- [TDD] Rojo primero: `tests/test_web_prototipos.py` (estructura de archivos, accesibilidad, ausencia de recursos
  externos, textos y tarjetas de ejemplo comparados con `zonas.py`, `ficha.py` y `main_window.py`) y
  `tests/test_web_nucleo_js.py` (ejecuta `datos.js` y `nucleo.js` con **node** en un contexto sin DOM y compara con
  Python: `clasificar_score`, `parse_coordenadas`, `detectar_tipo_documento`, `rango_sin_prefijo`,
  `texto_copiar_todo` y la máquina de estados de la sesión).
- Los textos de ejemplo se generaron con la función `esperado()` del propio test y se pegaron en `datos.js`: si
  `zonas.py` cambia una frase, el test avisa. Los datos son ficticios (documento `00000001`, nombres "EJEMPLO PRUEBA").
- **Estado al cierre**: 869 pasan y **9 fallan**. Siete por la galería sin crear (`index.html`, `galeria.css` y
  `README.md`); dos reales: `dialog::backdrop` no aparece literal en `base.css` (usa `dialog.dialogo::backdrop`) y
  `panel.css` no declara `::view-transition-group`. `ruff` da 17 errores en `test_web_nucleo_js.py` (E501 y orden de
  imports).
- Los tests con node se saltan solos si no está instalado (`pytest.mark.skipif`).
- **No verificado**: ninguna página se ha abierto en un navegador.

## Cómo probar manualmente contra la API real
- `python tools/probar_core.py` → pide usuario/contraseña, coordenadas y documento;
  ejecuta login → cobertura → score. NO muestra la contraseña (getpass).

## Pendiente de pruebas
- Prueba de concurrencia (4-5 máquinas, misma cuenta): ver [`PlanesAprobados.md`](PlanesAprobados.md).
- Prueba real del core con credenciales del responsable (probar_core.py).
