# Historial de AGENTS.md

> **Corrección 2026-10-23**: donde este archivo dice "2FA", el login de WinForce es en realidad el SSO de Microsoft Entra ID (solo correo y contraseña, sin segundo factor). Se deja el texto histórico tal cual.

> Archivo histórico. Aquí vive todo lo que antes estaba en [`AGENTS.md`](../AGENTS.md) bajo
> **Tareas pendientes** (las ya completadas, numeradas 1-43) e **Historial** (bitácora por
> fases y *Cierre de la sesión* de 2026-08-18 a 2026-10-02). Se movió **tal cual**, sin
> reescribir, el 2026-10-07 (Fase 5): [`AGENTS.md`](../AGENTS.md) pesaba ~114 KB y ~75 % era historial.
> Los resúmenes diarios completos siguen en `resumenes/<fecha>.md` (inmutables) y el índice
> condensado en [`HistorialResumenes.md`](../HistorialResumenes.md).
>
> Convención desde el 2026-10-07: [`AGENTS.md`](../AGENTS.md) conserva solo **el último cierre de sesión**
> ("contexto para la siguiente"). Al escribir el cierre siguiente, el anterior se mueve
> aquí, debajo de "## Historial", en orden cronológico (el más nuevo al final).
>
> Números de línea y rutas que aparecen abajo describen el código **de su fecha**; para
> el estado actual, [`AGENTS.md`](../AGENTS.md), [`Roadmap.md`](../Roadmap.md) y [`PlanesAprobados.md`](../PlanesAprobados.md).

---

## Tareas pendientes (archivo — las completadas)
1. **FASE 0 DOCUMENTACIÓN** [COMPLETADO — verificado 2026-09-05]: `docs/` (5 archivos), [`Escalabilidad.md`](../Escalabilidad.md), [`anotaciones.md`](../anotaciones.md), `resumenes/` existen y están al día. En esta revisión se corrigió [`docs/arquitectura.md`](arquitectura.md) (arranque real del servicio, endpoints admin por cookie `PHPSESSID`, clave de keyring `credentials_cookies`), desactualizado desde `1dcecc6`.
2. **FASE 1 PROXY SERVER** [COMPLETADO — verificado 2026-08-26]: `validator_app/proxy/` completo — `server.py` (7 rutas en esa fecha: `/api/cobertura`, `/api/score`, `/health`, `/admin/config`, `/admin/login`, `/admin/rotar`, `/admin/status`; hoy son 9: se sumaron `/local/renovar` y `/local/estado`), `config.py`, `winsw.xml`, `install_service.bat`, `uninstall_service.bat`.
3. **FASE 2 CORE ADAPTADO** [COMPLETADO — verificado 2026-08-26]: `auto_relogin_if_needed()` (`core/api.py:267`), `get_session_cookies()`/`set_session_cookies()` (`:282`/`:288`) implementados y usados en `validar_cobertura`/`validar_score`.
4. **FASE 3 CLIENTE PROXY** [COMPLETADO — verificado 2026-08-26]: `ProxyClient` (`proxy/client.py`) con retries, excepciones tipadas (`ProxyConnectionError`, `ProxyAuthError`, `ProxyServerError`, `ProxyTimeoutError`), `from_discovery()`, `from_keyring()`.
5. **FASE 4 GUI CONFIG PROXY** [COMPLETADO — verificado 2026-08-26]: menú "⚙️ Configuración" (`gui/main_window.py:33`) → diálogo modal `_abrir_config_proxy` (`:206`) con IP:puerto + token + keyring local.
6. **FASE 5 DEPLOY & DOCS** [COMPLETADO — verificado 2026-08-26]: `rotate_creds.py`, [`README_PROXY.md`](../README_PROXY.md), `requirements-proxy.txt` presentes.
7. **Prueba real del core** con credenciales del usuario [COMPLETADO — verificado 2026-08-27]: login manual (2FA) + cookie inyectada vía `tools/probar_con_cookie.py` → cobertura SI (HORIZONTAL, celda 8764) → score (423, MUY ALTO). Ver Historial "Prueba real end-to-end" para el detalle de los 2 bugs encontrados y corregidos en el camino.
8. Decidir si la app debe llamar a `actualizar_score_cliente` (registra score) o basta con leerlo — **PENDIENTE**.
9. Conectar GUI a core end-to-end [COMPLETADO — 2026-09-08, Fase 3]: la rama standalone de `main_window.py` usaba `api.obtener_cliente()` (un `ValidatorAPI` sin sesión → siempre `SessionError`). Ahora `validator_app/gui/session_config.py` (NUEVO) + diálogo "⚙ Configurar Sesión (standalone)" guardan/validan la `PHPSESSID` en keyring (`JSWinCoverage`/`session_cookie`) y `_validar_en_hilo` usa ese cliente. Falta la prueba manual con cookie real contra la GUI.
10. Evaluar si la app debe crear el lead final (`POST controllers/newsearch.php`, multipart) — **PENDIENTE**.
11. **Sistema de códigos de error** [COMPLETADO — verificado 2026-08-26]: excepciones tipadas con `code` + diccionario `ERROR_CODES` en `api.py`, 35 tests pasando, ruff limpio.
12. **Decisión de geodata del score** [COMPLETADO — verificado 2026-08-27]: **opción C (payload mínimo)** confirmada — el score respondió correctamente enviando solo coordenadas + documento, con todos los campos de geodata vacíos en el payload. No hace falta replicar la geoapi de Equifax ni pedir datos manuales.
13. **`tools/probar_con_cookie.py`** [NUEVO, 2026-08-27]: herramienta de diagnóstico contra el servidor real (cookie de sesión capturada del navegador). Ya probó su valor detectando 2 bugs reales — conservar para futuras revalidaciones.
14. **Medición de vida de PHPSESSID** [COMPLETADO — verificado 2026-09-04]: `tools/medir_sesion.py` ejecutado con 4 corridas. Las corridas limpias registraron VIVA a 1155s y MUERTA a 1350s; las corridas de 600s llegaron a 525s. La corrida anómala de 135-210s coincide con recarga/reuse de cookie y no se toma como idle-timeout.
15. **Investigación de keepalive** [CERRADA — verificado 2026-09-08]: `tools/medir_keepalive.py` **v3** corrigió los dos defectos que invalidaban v1/v2 (no medía la edad real de la sesión; cualquier error cortaba la corrida como "muerte"). Corrida final (arrancó 2026-09-05 21:08, ping fijo 900s, 49 coords; reporte 2026-09-08): **37 pings consecutivos VIVA** hasta ≈ 9 h 16 m de edad de sesión; muerte **limpia** a ≈ 9 h 31 m, confirmada por `validar_cookie_sesion()`. Conclusiones: idle-timeout, anti-bot acumulativo y "tope a 40 min" **descartados**; **existe un tope absoluto de sesión ≈ 9.5 h desde el login**. Detalle en [`anotaciones.md`](../anotaciones.md) ("Dos límites de sesión" + "Revisión del método") y [`PlanesAprobados.md`](../PlanesAprobados.md) (Fase 0, act. 2026-09-08).
16. **Fase 2A — keepalive del proxy** [COMPLETADO — 2026-09-08]: `_keepalive_loop` (`asyncio` en `lifespan`) + `ProxyValidatorAPI._keepalive_tick` en `server.py`; config `keepalive_enabled` / `keepalive_interval_seconds` (900s) en `config.py`. "Latido perezoso": pinga `validar_cobertura` (coord pública rotada de `_KEEPALIVE_COORDS`) solo si no hubo tráfico real de agentes en el intervalo. Ping fallido → confirma con `validar_cookie_sesion()`: endpoint caído = transitorio; **sesión muerta = `log.error` con aviso al owner + `session_dead_since` en `/admin/status`, sin reintentar en silencio**. Prerrequisito arreglado: `_get_client()` neutraliza el guard idle de 120s del cliente-core. **12 tests en `tests/test_proxy.py`** (NUEVO), 61 pasando, ruff limpio. Validado end-to-end contra WinForce real. **Falta Fase 2.5**: login asistido (recolectar la `PHPSESSID` con navegador, sin F12).
17. **Fase 3 — diálogo de cookie en GUI** [COMPLETADO — 2026-09-08]: `validator_app/gui/session_config.py` + `_abrir_config_sesion()` en `main_window.py`. Arregla el modo standalone (antes siempre `SessionError`). 6 tests en `tests/test_session_config.py`. Ver ítem 9.
18. **Arranque de los scripts de `tools/`** [COMPLETADO — verificado 2026-09-05, commit `82f9a4c`]: los 6 scripts que importan `validator_app` insertan la raíz del repo en `sys.path` antes del import → `python tools/X.py` funciona desde la raíz sin `PYTHONPATH` ni `pip install -e .`. Cierra el workaround que arrastraban los cierres 2026-08-27 y 2026-09-04.
19. **`tools/coords_prueba.txt`** [NUEVO, 2026-09-05, commit `26e7567`]: 49 coordenadas públicas (10 del usuario + 39 generadas dentro de su polígono) que `medir_keepalive.py` rota por ping para no repetir el mismo query.
20. **Visibilidad de fallos del proxy** [COMPLETADO — verificado 2026-09-05, commit `5506ed4`]: `_relogin_silent()`/`_load_session_cookies()` ya no tienen `except Exception: pass` — cada fallo se loguea con causa + error + remedio; `/health` cachea `session_alive` 30s (antes pegaba a WinForce en cada request); `logging.basicConfig` en `__main__`.
21. **Deuda técnica previa a la Fase 2** [COMPLETADO — 2026-09-08]:
    - `httpx>=0.27` movido a `requirements.txt` (la GUI importa `ProxyClient`
      siempre → `import httpx`; antes solo estaba en `requirements-proxy.txt` y un
      `pip install -r requirements.txt` + `python main.py` fallaba).
    - `pyproject.toml` `requires-python` bajado a `>=3.12` (piso real: tests en
      3.12 desde 2026-08-27, cero sintaxis 3.13/3.14); `ruff target-version =
      "py312"`; requisito unificado en `3.12+` (README, `docs/proxy-*.md`,
      [`README_PROXY.md`](../README_PROXY.md), `install_service.bat`).
    - Creados [`resumenes/2026-09-04.md`](../resumenes/2026-09-04.md) y [`resumenes/2026-09-05.md`](../resumenes/2026-09-05.md) (recuperados
      verbatim de git). Sin cambios de código; 49 tests / ruff siguen en verde.
22. **Fase 2.5 — login asistido** [COMPLETADO — 2026-09-08]: `validator_app/proxy/login_asistido.py` NUEVO — Playwright abre Chromium (perfil persistente `.browser_profile/`, gitignored), el owner inicia sesión normalmente y el script captura la `PHPSESSID` de `context.cookies()` (ve las HttpOnly), la valida con `validar_cookie_sesion()` y la guarda. `rotate_creds.py` pasa a "v2": sin args = asistido + `tkinter.messagebox` de resultado; `--manual` = el copiar/pegar de antes (fallback sin Playwright); `--fresh` limpia el perfil; `--preview` abre la ventana para probarla sin guardar nada ni necesitar `config.yaml`. El navegador es el **Google Chrome instalado** (`channel="chrome"`, sin la infobar de automatización → el gestor de contraseñas autocompleta; fallback a Chromium si no hay Chrome). `install_service.bat` descarga Chromium (`playwright install chromium`) y crea el `.lnk` "Renovar sesion WinForce" en el Escritorio (`pythonw.exe`, sin consola). `playwright>=1.45` → `requirements-proxy.txt`. **10 tests en `tests/test_login_asistido.py`** (NUEVO), 71 pasando, ruff limpio. Smoke real: Chromium abre/cierra limpio y lanza el error esperado sin login.
23. **Fase 2.5d — extensión de Chrome (renovar con un clic)** [COMPLETADO — 2026-09-08]: la **vía principal** de renovación pasa a ser una extensión MV3 (`validator_app/proxy/extension/`) en el Chrome cotidiano del owner — adjuntarse a ese Chrome con Playwright NO se puede (Chrome 136+ bloquea `--remote-debugging-port` en el perfil por defecto). La extensión: badge rojo cuando la sesión muere → 1 clic → `chrome.cookies.get` (lee HttpOnly) → `POST 127.0.0.1:<puerto>/local/renovar`. Endpoints `/local/renovar` y `/local/estado` en `server.py` (solo `127.0.0.1`, sin admin key; reusan `set_session_cookie` / `get_status`). `_instalar_extension.py` (NUEVO, lo llama `install_service.bat`) empaqueta un `.crx` firmado, escribe `updates.xml` y la política `ExtensionSettings\<id>` = `force_installed` (winreg). `uninstall_service.bat --uninstall` borra la política. **10 tests nuevos** (`tests/test_proxy.py` con FastAPI TestClient — adelanta parte de la Fase 4 — + `tests/test_instalar_extension.py`), 84 pasando, ruff limpio. Smoke real: `_instalar_extension` empaqueta el crx y computa un id estable (`oclimnkhjeeamemdkdkfdliadmkdafkl`). El login asistido (`.lnk` del Escritorio) y `--manual` quedan de fallback.
24. **Fase 3 — diálogo de cookie en la GUI** [COMPLETADO — 2026-09-08]: `validator_app/gui/session_config.py` NUEVO + menú "⚙ Configurar Sesión (standalone)" + `_abrir_config_sesion()` en `main_window.py`. Arregla el modo standalone (la rama llamaba `api.obtener_cliente().validar()` sobre un `ValidatorAPI` sin sesión → siempre `SessionError`). La cookie se valida (`validar_cookie_sesion`) y se guarda en keyring `JSWinCoverage`/`session_cookie`; `cliente_standalone()` arma el `ValidatorAPI` con ella inyectada. 6 tests (`tests/test_session_config.py`).
25. **Fase 4 — tests de la capa FastAPI del proxy** [COMPLETADO — 2026-09-08]: `tests/test_proxy.py` cubre ahora `/api/cobertura`, `/api/score`, `/health`, `/admin/config`, `/admin/login`, `/admin/rotar`, `/admin/status` + middleware de auth (`X-Proxy-Token` + IP en `allowed_networks`, `X-Admin-Key`) + los 3 exception handlers (`LoginError`→401, `ScoreError`→502, `APIError`→502) + `_ip_in_allowed_networks`. 14 tests nuevos, **104 pasando, ruff limpio**. No se destapó ningún bug en `server.py`. Cierra el "Gap `tests/test_proxy.py`" del estado del proyecto.
26. **Etapa 0 — desbloquear el arranque del proxy** [COMPLETADO — verificado 2026-09-09]: `config.yaml` ahora se lee (`config.py` con `settings_customise_sources` + `YamlConfigSettingsSource` + `_CONFIG_YAML` absoluto; `pyyaml` a `requirements-proxy.txt`; `tests/test_config.py` NUEVO, 5 tests) — cierra la "Observación" del cierre 2026-09-08. `install_service.bat`: 3 bugs que lo detenían (`requirements-proxy.txt` en la raíz, `python -c` multilínea, `!PROXY_PORT!` con delayed expansion) + `where python` → `sys.executable` + el mensaje `:262` que mandaba al Visor de Eventos. `winsw.xml` → `winsw.xml.example` (plantilla) + gitignore; ACL `icacls` de `config.yaml`/`proxy_token.txt`/`admin_key.txt`. Commits `d9c1ef7`, `ffa213a`, `b70dacf`.
27. **Etapas A/B/C — validación end-to-end del proxy** [COMPLETADO — verificado 2026-09-09]: A) proxy en primer plano + auth (401/403 donde toca). B) sesión WinForce viva (perfil `.browser_profile/`, sin 2FA) → **validación real**: cobertura `SI/HORIZONTAL/8764`, score `423/MUY ALTO` (= baseline 2026-08-27). Bug real `3f63e8f`: `deuda_total` reventaba con HTTP 500 porque WinForce manda `DeudaTotal: 0` (int). C) la GUI Tkinter contra el proxy (keyring `JSWinClient`) validando cobertura+score reales — cierra la prueba manual de la Fase 3. C.12 (standalone) ya no es alcanzable desde la UI (el modo proxy siempre gana). **Incidente**: la suite escribía `cookie-nueva` en el keyring real `JSWinProxy/credentials_cookies` (`test_proxy.py:169` sin mock) → `tests/conftest.py` NUEVO (aísla keyring en memoria, autouse). Commits `3f63e8f`, `898b9ab`, `ffc5296`, `f91b9fb`.
28. **Etapa R — robustez de la detección de sesión muerta** [COMPLETADO — verificado 2026-09-09]: el proxy podía quedarse sin sesión WinForce sin avisar. R1: `auto_relogin_if_needed()` ya NO refresca `_last_activity` (solo el éxito real cuenta — ese era el bug que cegaba la alarma bajo carga) + validación de la cookie al arrancar (`_load_session_cookies`) + primer keepalive a 60s + `_marcar_sesion_muerta/viva()` centralizado. R2: `SesionCaducadaError` → HTTP 503 + `Retry-After`, lanzado antes de tocar WinForce; `ProxyClient` lo trata como terminal; GUI con aviso suave; `HealthResult.session_alive`. R3: aviso al owner por 3 capas — evento de Windows ID 101/102 + tarea `schtasks JSWinProxy-AvisoSesion` (`install_service.bat` paso 11/12) · toast de la extensión en la transición (permiso `storage`) · webhook opcional `config.alert_webhook_url`. `tests/test_client.py` NUEVO; `conftest.py` gana `avisos_capturados`. Commits `82f3604`→`67ec0e4`. **124 tests**. La parte del instalador se verifica en la Etapa D.
29. **[`Roadmap.md`](../Roadmap.md) NUEVO** [2026-09-09]: vista única del proyecto — línea de tiempo de lo entregado + cola aprobada en orden (R→0.5→C.12→D→E→Fase 5) + backlog v1.1 + bloqueos. Registrado en el mapa de conocimiento (punto 2 del orden de lectura) y en `.claude/hooks/historial_sync.py`. Hasta ahora el estado se narraba en 4 sitios distintos y esa duplicación multiplicaba las incoherencias.
30. **[`PlanesAprobados.md`](../PlanesAprobados.md) — cola actualizada** [2026-09-09]: añadido el "Plan de puesta en marcha del proxy" (Etapas 0/A–E con estado; antes solo vivía en `~/.claude/plans/`, contra la regla de que es una COLA). El one-liner "Fase 5 — docs" pasó a ser el **checklist completo de las 19 incoherencias doc↔código** (11 previas + 8 de la Etapa C), cada una con `archivo:línea` del doc y del código. **La Fase 5 sigue siendo la última** — se ejecuta después de 0.5/C.12/D/E.
31. **Etapa 0.5 — coherencia del almacén de la cookie con LocalSystem** [COMPLETADO — verificado 2026-09-11]: `rotate_creds.py` ya no escribe la cookie directo al keyring del owner (`save_session_to_keyring()`, código muerto — el servicio LocalSystem nunca la veía); ahora `push_session_cookie()` la empuja por HTTP: `/local/renovar` primero, `/admin/rotar` de fallback si no conecta, sin reintento si el local la rechaza. `config.py` gana `proxy_local_url` (ignora `proxy_host=0.0.0.0` de producción) — arregla de paso un bug latente de `_verificar_proxy()`. 4 tests nuevos con `httpx.post` monkeypatcheado + smoke en vivo (cookie falsa → 401 real de `/local/renovar`). **129 tests, ruff limpio.**
32. **Activación RSA real + consola owner** [COMPLETADO — verificado 2026-09-16]: `signer.py` contiene la llave pública real y diagnósticos de activación; la GUI del agente copia la huella y pega el código; `generator/owner_app.py` genera/copia códigos, consulta proxy/servicio y lanza la renovación WinForce; `build-owner.ps1` genera el ejecutable separado. La privada permanece ignorada y con ACL restringida. Prueba manual completa aprobada en esta PC y builds limpios de agente/owner. **141 tests, ruff limpio.** La Etapa D en la PC owner oficial sigue pendiente.
33. **Ensayo del proxy en la PC de desarrollo + instalador re-ejecutable** [COMPLETADA — el ensayo de 2026-09-18 quedó superado por la Etapa D real del 2026-09-29]: `install_service.bat` se relanza en `cmd /k` (ventana persistente), verifica cada paso ("ya estaba" / "hecho ahora") y muestra un resumen final; el paso 5 avisa si ya hay tokens y pregunta Conservar/Regenerar (por defecto Conservar a los 20 s; al regenerar reutiliza el puerto y reinicia el servicio). Bug corregido: `)` sin escapar en `echo` dentro de bloques `( ... )` abortaba el script en el paso 5; guarda en `tests/test_install_bat.py`. La extensión de Chrome no se carga sola en una PC no gestionada (Windows Home/WORKGROUP: Chrome ignora la política `file:///`): el paso 7 detecta dominio/Azure AD, solo avisa y el final imprime la carga manual (`.extension_build`). `generator/owner_app.py`: usa `127.0.0.1:8080` si `config.yaml` no se puede cargar (ACL o `.exe` empaquetado) y gana el botón **Reiniciar servicio** (PowerShell elevado con UAC; el servicio carga código/config solo al arrancar). Agente: menú ⚙ → **Activación / Huella de la PC** (`activacion_vigente()`). Proxy: loopback siempre permitido en `_ip_in_allowed_networks` (las IP públicas del router NO se agregan; whitelist + token; VPN futura documentada en [`Escalabilidad.md`](../Escalabilidad.md)). `tests/conftest.py` aísla el `config.yaml` real. **157 tests, ruff limpio.** Pendiente: sesión WinForce que murió 3 veces (hipótesis: dos logins en paralelo), persistencia tras reinicio, firewall desde otra PC, carga (`probar_concurrencia.py`), desinstalar el ensayo y repetir en la PC oficial (Etapa D/E).
34. **Credenciales en la consola owner + `/admin/*` loopback-only + releases de owner+agente** [COMPLETADO — 2026-09-21]: panel "Credenciales del proxy" (Mostrar/Copiar/Rotar) en `owner_app.py`, vía relanzo elevado con UAC (`secretos.py` NUEVO: lee/rota `proxy_token`/`admin_key` preservando el resto de `config.yaml`, reaplica ACL, reinicia el servicio). `/admin/*` restringido a loopback (no configurable, a diferencia de `allowed_networks`); comparación de tokens con `secrets.compare_digest`. Primer Release conjunto de owner+agente (`v2026.09.21`); bug encontrado y corregido en el updater: con dos `.exe` en el mismo Release podía elegir el asset equivocado o cruzar checksums (`check.py`/`download.py`). **191 tests, ruff limpio.**
35. **Fix: UAC falso-cancelado + `sc qc` en español en la consola owner** [COMPLETADO — 2026-09-22]: `_ejecutar_elevado()` combinaba `-Verb RunAs` con `-RedirectStandardOutput` en el mismo `Start-Process` — combinación inválida en PowerShell que hacía fallar la elevación **antes** de mostrar el UAC real, reportado como "UAC cancelado" sin serlo. Fix: la ruta de salida se pasa como argumento posicional; el subcomando elevado escribe el JSON al archivo en vez de stdout. Además, `ruta_instalacion()` (`secretos.py`) buscaba la etiqueta `BINARY_PATH_NAME` de `sc qc` solo en inglés — en Windows en español (toda la oficina) sale como `NOMBRE_RUTA_BINARIO` y nunca matcheaba, así que fallaba con "config.yaml no encontrado" aunque el servicio y el archivo sí existían; ahora reconoce ambas etiquetas (inglés primero, español como segunda opción). Se agregó confirmación propia antes del UAC en **Mostrar** (no tenía ninguna) y se amplió el aviso/mensaje final de **Rotar** (menciona el UAC, indica dónde colocar el valor nuevo). Verificado en vivo de punta a punta (Mostrar y Rotar, ambos secretos) en una PC con el servicio real instalado. Release `v2026.09.22` publicado con ambos `.exe` corregidos. **193 tests, ruff limpio.**
36. **Fix: "URL para los agentes" en la consola owner (WinError 10061)** [COMPLETADO — 2026-09-25]: primer despliegue real con agente y owner en PC distintas — configurar el agente con `http://localhost:8080` fallaba con `[WinError 10061]` porque `localhost` en la PC del agente apunta al propio agente, no a la del proxy. `generator/owner_app.py` gana `detectar_ip_lan()` (socket UDP a `8.8.8.8:80` + `getsockname()`, respaldo `getaddrinfo` sin ruta por defecto, descarta loopback/APIPA), `puerto_proxy_local()` y `url_para_agentes()`; la UI muestra "URL para los agentes" lista para copiar junto al estado del proxy. Verificado en esta PC: detecta `192.168.18.49`, coincide con `ipconfig`. Release `v2026.09.25` publicado con ambos `.exe` reconstruidos. **201 tests, ruff limpio.**
37. **Fix: el chequeo de actualización siempre creía que había una versión nueva** [COMPLETADO — 2026-09-25]: `updater/check.py::hay_actualizacion()` comparaba el commit embebido contra `release["target_commitish"]`, que en la API de GitHub Releases es la **rama** del tag (`"main"`), no un SHA — nunca coincidía, así que el chequeo daba siempre "hay actualización" sin importar la versión instalada. Fix: `_commit_de_tag()` (NUEVO) resuelve el SHA real vía `GET /commits/{tag_name}` y se compara contra eso; un fallo al resolverlo devuelve `None` en vez de un falso positivo. Verificado en vivo: `_commit_de_tag("v2026.09.25")` coincide con el commit real del Release publicado. Decisión de proceso: no se publica Release por cada commit, solo a pedido explícito — este fix quedó comiteado y pusheado sin Release nuevo. **206 tests, ruff limpio.**
38. **Fix: el instalador no abría el puerto del proxy en el Firewall de Windows** [COMPLETADO — 2026-09-25]: con la IP correcta ya configurada (tarea 36), un agente en otra PC pasó de `WinError 10061` a **Timeout** — la firma de un firewall que descarta el paquete en silencio en vez de rechazarlo. `install_service.bat` ya imprimía el comando `New-NetFirewallRule` como nota manual pero nunca lo ejecutaba (gap anotado desde el 2026-09-18). Fix: nuevo paso `[11/13]` (idempotente vía `Get-NetFirewallRule`, con fallback manual si el firewall está gobernado por Directiva de Grupo/dominio) — instalador renumerado de 12 a 13 pasos; `uninstall_service.bat` quita la regla al desinstalar. Guarda nueva en `test_install_bat.py` (`test_los_pasos_numerados_son_consistentes`) contra volver a olvidar renumerar un paso. **209 tests, ruff limpio.**
39. **Validar cobertura o score por separado (sin exigir ambos datos)** [COMPLETADO — 2026-09-25]: el botón VALIDAR exigía coordenadas Y documento siempre; un agente con solo uno de los dos no podía validar nada. Ahora son independientes: `core/api.py::validar_score()` acepta `lat`/`lon` en `None` (van en blanco en el payload, mismo patrón que los ~19 campos de geodata opcionales — decisión "payload mínimo" 2026-08-27), propagado por `proxy/server.py::ScoreRequest` y `proxy/client.py::ProxyClient.validar_score()`. La GUI (`main_window.py`) detecta qué campo(s) llenó el agente: solo coordenadas → cobertura; solo documento → score directo (`cobertura="NO"`); ambos → el flujo combinado de siempre, sin cambios. Nuevo helper `_a_dict()` normaliza el resultado (`ProxyClient` devuelve dataclasses, el core standalone dicts planos) para que la GUI trate ambos modos igual. **Verificado en vivo contra WinForce real**: `POST /api/score` con `lat`/`lon` en `null` para el DNI de prueba **10412031** devolvió `Score 862 / BAJO riesgo` (HTTP 200) — confirma que WinForce no requiere coordenadas para el score. `10412031` queda fijado como DNI de prueba del proyecto de ahora en adelante. 3 tests nuevos (`test_api.py`, `test_proxy.py`, `test_client.py`). **212 tests, ruff limpio.** Los 4 casos también se confirmaron con una instancia real de `App` (mainloop de verdad, cliente falso con las dataclasses reales de `ProxyClient`), no solo con el smoke headless.
40. **Rediseño visual: iconos + tema + navegación extensible** [COMPLETADO — 2026-09-25, las 3 etapas]: decisión de framework (investigada, no una "skill" descargable — eso no existe): **ttkbootstrap**, no CustomTkinter — CustomTkinter no soporta `--onefile` (documentación oficial: exige `--onedir`), lo que rompería el `.exe` portable del que dependen el updater y la distribución a 15-35 PC; ttkbootstrap sí funciona con `--onefile --windowed` (trae su propio hook de PyInstaller) retemando los mismos widgets `ttk.*` ya usados. Plan aprobado en 3 etapas: 1) iconos, 2) tema (agente claro `cosmo` / owner oscuro `superhero`), 3) barra lateral de navegación en el agente (extensible para funciones futuras, "Cobertura y Score" por defecto). **Etapa 1 completada**: `tools/generar_iconos.py` (NUEVO, dev-only con Pillow) dibuja `assets/icons/agent.ico`/`.png` (pin blanco sobre azul), `assets/icons/owner.ico`/`.png` (llave ámbar sobre navy), y el icono de la extensión de Chrome (`validator_app/proxy/extension/icon.png`, antes un cuadrado verde liso, ahora una flecha de renovación + `icon16.png`/`icon48.png` nuevos, `manifest.json` actualizado). `build.ps1`/`build-owner.ps1` ganan `--icon`. **Bug real encontrado y corregido en el camino**: instalar Pillow en el venv hizo que un hook de PyInstaller lo arrastrara al `.exe` aunque la app nunca lo importa (agente 26.5→33.9 MB, owner 65→72.6 MB) — fix: `--exclude-module PIL` explícito en ambos scripts, tamaños de vuelta a la normalidad, verificado extrayendo el icono real embebido de cada `.exe` compilado (no solo el PNG fuente) y con un smoke de arranque. 212 tests, ruff limpio.
**Etapa 2 completada**: `App`/`OwnerApp` pasan de `tk.Tk` a
`ttkbootstrap.Window` (`cosmo` claro / `superhero` oscuro); el alias `ttk`
pasa a apuntar a `ttkbootstrap` (drop-in), botones/labels clave ganan
`bootstyle=` explícito — descubierto en el camino: esta versión de
ttkbootstrap NO retema los widgets `ttk.*` planos, solo los que llevan
`bootstyle=` (distinto de la 1.x investigada). `requirements.txt` gana
`ttkbootstrap` (trae Pillow real); se revierte el `--exclude-module PIL` de
la Etapa 1 (ya no aplica). **Etapa 2.1** (feedback del usuario al ver las
ventanas reales): indicadores de cobertura/score con color según el riesgo
real de WinForce (`_bootstyle_riesgo()`: MUY ALTO/ALTO→rojo, MEDIO→ámbar,
BAJO/MUY BAJO→verde); contraste del owner corregido con la fórmula WCAG
(rojo sobre fondo oscuro daba 2.78:1, bajo el mínimo 4.5:1 — cambiado a
`"warning"`, 5.66:1); nuevo botón "Instalar extensión en Chrome" con diálogo
de los 4 pasos + ruta real (`ruta_extension_build()` vía
`secretos.ruta_instalacion()`). 7 tests nuevos. **219 tests, ruff limpio.**
Verificado con `mainloop()` real + `ttk.Style().lookup()` (sin repetir la
captura de pantalla que por un bug de coordenadas capturó contenido ajeno de
la pantalla del usuario — se borró de inmediato, ver Historial).
**Etapa 3 completada**: `_build_ui()` gana un contenedor de dos columnas
(barra lateral + área de contenido); el contenido de siempre se re-parenta sin
cambiar de nombre ni de comportamiento — cero cambios en `_validar`/
`_validar_en_hilo`/`_mostrar_resultado`/diálogos. Mecanismo `self._paginas` +
`_mostrar_pagina()` (`tkraise()`) listo para agregar funciones futuras.
Primer intento con `ttk.Radiobutton(bootstyle="toolbutton")`: feedback del
usuario — con un solo ítem se ve siempre "seleccionado" (relleno sólido, dos
líneas), leyéndose como un botón enorme en vez de una pestaña de menú, y el
fondo gris (`bootstyle="secondary"`) de la barra lateral tampoco convenció.
Rediseño a **ítem de navegación plano**: `_agregar_item_nav()` arma una fila
sin caja de botón — solo una barra de acento de ~3px a la izquierda (color
real del tema vía `ttk.Style().colors.primary`/`.bg`, no hardcodeado) + una
`Label` de una sola línea con `bind` de click; `_mostrar_pagina()` alterna la
barra/el `bootstyle` del texto entre activo e inactivo. **Con esto se cierran
las 3 etapas del rediseño visual.** 219 tests, ruff limpio.
41. **Etapa D — despliegue en la PC oficial** [COMPLETADO — reportado por el
    usuario 2026-09-29]: el sistema quedó instalado en **todas las máquinas
    de la oficina**, funcionando **sin incidencias** según el usuario. Se
    asignó una **cuenta de WinForce de producción distinta** de la usada en
    desarrollo/pruebas en esta PC. RUC y CE (fix `9395033`, mismo día)
    confirmados funcionando en producción — cierra la hipótesis `tipo_doc=4`
    de CE que había quedado sin confirmar. **Este resultado es un reporte
    directo del usuario sobre estado operativo real, no algo verificado
    leyendo el código.** Falta monitorear la primera semana de uso real
    (observación, no una tarea con pasos) y escribir el runbook de la Etapa E
    con el detalle operativo real de esta instalación (pendiente de que el
    usuario lo comparta). Detalle en [`PlanesAprobados.md`](../PlanesAprobados.md)/[`Roadmap.md`](../Roadmap.md).
42. **Ventana del agente: logo, limpiar campos y tabla comercial de scores** [COMPLETADO — 2026-09-30]: logo de la empresa (`assets/LogoJSConnectSolutionsLogo.png`, margen recortado con `_recortar_margen`) a la derecha de los campos; botón de borrador (`assets/icons/borrador.png`, `tools/generar_iconos.py`) en coordenadas y documento; `clasificar_score()` reemplaza a `_bootstyle_riesgo`: rango de 100 puntos + riesgo + categoría + color según la tabla de la empresa (0-200 MUY ALTO/rojo + "NO SE LE PUEDE VENDER" · 201-400 ALTO/naranja · 401-600 REGULAR/dorado · 601-800 BAJO/verde · 801-999 MUY BAJO/azul oscuro); el `NivelRiesgo` de WinForce ya no se muestra (no coincidía: 423 → WinForce "MUY ALTO", tabla REGULAR). Fila `Rango: SCORE: x - y` con botón Copiar y leyenda de las 5 categorías. `build.ps1` embebe logo y borrador con `--add-data`. **264 tests, ruff limpio.** Release `v2026.09.30`.
43. **Plugin de documentación `documentation`** [COMPLETADO — 2026-09-30]: repo aparte y público, https://github.com/AngelSanchezDev/Documentation-plugin (v1.0.1). Automatiza el **arranque** (hook `SessionStart`: crea los archivos de documentación que falten sin pisar ninguno y avisa si [`ResumenDelDia.md`](../ResumenDelDia.md) es de otro día) y el **cierre** (`/documentation:cerrar-sesion`: audita, actualiza [`AGENTS.md`](../AGENTS.md)/[`Roadmap.md`](../Roadmap.md)/[`PlanesAprobados.md`](../PlanesAprobados.md)/[`TestingLog.md`](../TestingLog.md) y rota el resumen del día con `doc_sync.py rotar`). Se instala una vez por PC: `claude plugin marketplace add AngelSanchezDev/Documentation-plugin` + `claude plugin install documentation@documentation-plugin`. Sus 21 tests viven en ese repo, no aquí. Verificado de punta a punta en un proyecto nuevo (bootstrap por el hook + cierre completo). **No registra solo el trabajo del día**: el resumen diario lo sigue narrando Claude. Las reglas de esta sección siguen vigentes; el plugin las aplica.
44. **Dirección por coordenadas con Geofinder en el proxy** [COMPLETADO — 2026-10-13]: `proxy/geofinder.py` + `GET /api/direccion` + `geofinder_basic` solo en `config.yaml` + `/health.geofinder`; respaldo OpenStreetMap con banner rojo. Verificado en vivo en la PC de oficina (`/health` → `geofinder: true`; dirección idéntica a WinForce). Si la credencial rota, repetir [`docs/rotacion-credenciales.md`](rotacion-credenciales.md) → "Geofinder"; para llevar código nuevo al proxy sin reinstalar: `tools/empaquetar_actualizacion_proxy.ps1` + [`docs/proxy-deploy.md`](proxy-deploy.md).

## Historial (bitácora del proyecto)
### Fase 0 — Descubrimiento de la API interna (COMPLETADA)
**2026-08-18**
- [Descubrimiento] El sistema usa una API interna JSON en `appwinforce.win.pe/controllers/*.php`
  más la API externa de Equifax (`api.latam.equifax.com`). No requiere scraping.
- [Descubrimiento] **Login**: `POST /controllers/acceso.php` con
  `accion=iniciar_sesion&username=...&password=...`. La sesión se mantiene con la cookie
  `PHPSESSID` (dominio appwinforce.win.pe). Las llamadas a `login.microsoftonline.com`
  (telemetría de Azure AD) NO son necesarias para la sesión.
- [Descubrimiento] **Cobertura**: `GET /controllers/coordenada.php?accion=validar_cobertura&data[latitud]=...&data[longitud]=...`
  → `{"response":"success","cobertura":"SI|NO","tipo":"HORIZONTAL|...","id_celda":"9754","comment":"..."}`.
  Ejemplo con cobertura: `cobertura=SI, tipo=HORIZONTAL, id_celda=9754`.
- [Descubrimiento] **Score**: `POST /controllers/cliente.php` con `accion=score_cliente`
  y muchos campos `data[...]`. La respuesta es `text/html` pero su contenido es JSON:
  `{"response":"success","data":"<JSON-string con el reporte SOAP de Equifax>"}`.
  El puntaje está en `data → soapBody.ns3GetReporteOnlineResponse.ns2ReporteCrediticio
  → Modulos.Modulo[].Data.ns3ResumenScoreRP3.Puntaje` (ej: 423) con `NivelRiesgo`
  (ej: MUY ALTO); la deuda en `ResumenDeuda.DeudaTotal`. Luego el sitio confirma con
  `actualizar_score_cliente` (envía `data[score_cliente]=423`).
- [Descubrimiento] **Tipos de documento**: `GET /controllers/document.php?accion=lista_documento`
  → 1=DNI, 2=Carnet de extranjería, 3=RUC, 4=Pasaporte.
- [Descubrimiento] **Geodata**: la dirección/distrito/ubigeo/código postal/segmentación NO
  las devuelve appwinforce: el navegador las calcula llamando DIRECTAMENTE a la geoapi de
  Equifax (oauth `client_credentials` → endpoints `coordinates`, `coordinates-ref`,
  `intersectz`, `capas`). Las credenciales van en el header `Authorization` (Basic) y están
  embebidas en el JS del sitio.
- [Descubrimiento] El flujo termina creando el lead con `POST /controllers/newsearch.php`
  (multipart/form-data). No es imprescindible para la validación en sí.
- [Problema→Solución] La contraseña del login quedó en TEXTO PLANO en captura.json:
  `redact_dict()` solo redactaba payloads JSON, y el login es formulario URL-encoded.
  → Nueva función `redact_form()` (parse_qsl + redactar campos sensibles) y marcador para
  multipart. Verificado: `password=%2A%2A%2A%2A%2A%2A%2A%2A`.
- [Problema→Solución] Las respuestas HTML (el score) se descartaban y el reporte se perdía.
  → Guardar el body crudo (truncado a 5000) cuando el content-type es text/json/xml.
- [Problema→Solución] La consola parecía congelada: Python bufferizaba la salida.
  → `sys.stdout.reconfigure(line_buffering=True)` en captura.py (+ usar `python -u`).
- [Problema→Solución] La guarda de instancia única daba falso positivo: el stub de Python de
  Microsoft Store (`WindowsApps\python.exe`) lanza el python real y ambos llevan
  `tools/captura.py` en su línea de comandos. → Excluir ancestros del árbol de procesos.
- [Problema→Solución] El usuario cerraba su Chrome normal en vez de la ventana del script.
  → Ventana maximizada + botón verde "TERMINAR CAPTURA" inyectado (setea
  `window.__captura_fin`) + auto-cierre `--minutos N` + evento `page.on("close")`.
- [Avance] captura.py validada end-to-end: 44 registros, cobertura SI y NO capturadas,
  score 423 extraído del reporte, password redactado, ruff limpio y 11 tests pasando.

### Fase 1 — Núcleo (core) [COMPLETADA]
**2026-08-18**
- [Avance] Construido `validator_app/core/session.py` (sesión `requests` con headers de
  navegador, tiempos de espera) y `validator_app/core/api.py` completo:
  `login()` (POST acceso.php + verificación de sesión activa vía `operador.php`),
  `validar_cobertura()` (GET coordenada.php) y `validar_score()` (POST cliente.php
  con `score_cliente` + parseo del reporte SOAP de Equifax).
- [Descubrimiento] El login del sitio usa `dataType:'json'` con `data[0].response` y
  `data[0].comment`; la respuesta de login puede llegar con el body vacío, por eso el
  login se verifica con una segunda llamada autenticada (`operador.php?accion=get_operador`).
- [Descubrimiento] La respuesta de `score_cliente` es `{"response":"success","data":"<JSON-string>"}`
  con el reporte SOAP de Equifax (doble-encodificado). El puntaje está en
  `ns3ResumenScoreRP3.Puntaje` (ej: 423) y la deuda en `ResumenDeuda.DeudaTotal`.
- [Problema→Solución] El reporte Equifax puede superar los 5000 caracteres y se truncaba
  (JSON inválido). → `MAX_BODY_CHARS` subido a 200000.
- [Problema→Solución] La búsqueda de credenciales de Equifax requiere los JS del sitio
  (tras el login). → Nueva opción `python tools/captura.py --guardar-js` que guarda los
  archivos JS cargados en `tools/js/` (gitignored).
- [Avance] Tests del núcleo (`tests/test_api.py`, 14 casos): payloads de login/cobertura/
  score, parseo del reporte, errores. Total del proyecto: 25 tests, ruff limpio.
  Bitácora TDD (problemas y soluciones) en [`TestingLog.md`](../TestingLog.md).

### Fase 1.5 — Decisión de Autenticación: Proxy Local (DECIDIDA 2026-08-25)
**2026-08-25** — Sesión de definición arquitectónica
- [Hallazgo crítico] Login WinForce redirige a `login.microsoftonline.com` para **2FA Microsoft** con la misma cuenta. Esto hace **inviable la prueba de concurrencia** planificada (4-5 máquinas simultáneas requerirían 2FA manual cada una).
- [Decisión] **Opción B (Proxy Local) APROBADA** por las razones documentadas en [`PlanesAprobados.md`](../PlanesAprobados.md):
  - 1-2 sesiones WinForce desde UNA IP (PC oficina) → sin riesgo bloqueo
  - Credenciales SOLO en keyring de PC proxy → rotación = actualizar 1 PC
  - Offline (LAN), costo ~$0, escalable a remotos via VPN (Tailscale)
- [Stack Proxy Confirmado]:
  - Framework: **FastAPI + uvicorn** (concurrencia nativa, validación Pydantic, Swagger)
  - Auth agentes: **Token compartido 256-bit + validación IP LAN** (`192.168/16`, `10/8`, `172.16/12`, `100.64/10` para Tailscale)
  - Auth admin: **API Key admin separada** (`X-Admin-Key`) para endpoints `/admin/*`
  - Ejecución: **winsw service** (`JSWinProxy` / "JSConnect Win Proxy") — auto-inicio, auto-restart, logs eventos
  - Config: **`config.yaml` gitignored + `config.yaml.example` en repo** — `install_service.bat` genera tokens auto
  - Requirements: **`requirements-proxy.txt` separado** (.exe agentes no arrastra fastapi/uvicorn)
  - GUI: **Diálogo modal** desde menú "⚙️ Configuración" (mueve "Buscar actualizaciones" ahí)
  - Docs: **Carpeta `docs/` permanente** ≠ `AGENTS.md/PlanesAprobados.md` volátiles
- [Acuerdos explícitos 2026-08-25]:
  1. Token proxy auto-generado en `install_service.bat` + mostrado en consola + guardado en `proxy_token.txt`
  2. Admin key igual (auto-generada + `admin_key.txt`)
  3. Servicio: `JSWinProxy` / Display "JSConnect Win Proxy"
  4. Puerto 8080 por defecto; `install_service.bat` verifica y permite cambiar si ocupado
  5. Menú GUI: "⚙️ Configuración" → items: "Configurar Proxy", "Buscar actualizaciones"
  6. Escalabilidad remota: VPN (Tailscale) + mismo proxy + mismo token; endpoint `/admin/config` para auto-discovery
  7. Documentación técnica en `docs/` (permanente); glosario en [`anotaciones.md`](../anotaciones.md)
  8. `requirements-proxy.txt` con comentario explicando tradeoff separación vs simplicidad

### Fase Proxy — Implementación [COMPLETADA, verificada 2026-08-26]
- [Avance] `validator_app/proxy/server.py` (FastAPI): 7 rutas — `POST /api/cobertura`,
  `POST /api/score`, `GET /health`, `GET /admin/config`, `POST /admin/login`,
  `POST /admin/rotar`, `GET /admin/status`. Middleware de auth por token (agentes) y
  `X-Admin-Key` (admin), validación de IP LAN (`_ip_in_allowed_networks`).
- [Avance] `validator_app/proxy/config.py`: `ProxyConfig` (Pydantic Settings) con
  `proxy_token`/`admin_key` (hex 64 chars), redes permitidas (LAN + rango Tailscale
  `100.64/10`), timeouts, `session_max_idle_seconds=120`.
- [Avance] `validator_app/proxy/client.py`: `ProxyClient` con retries
  (`_request_with_retry`), excepciones tipadas (`ProxyConnectionError`,
  `ProxyAuthError`, `ProxyServerError`, `ProxyTimeoutError`), `from_discovery()`,
  `from_keyring()`/`save_to_keyring()` (servicio `JSWinClient`).
- [Avance] `validator_app/proxy/rotate_creds.py`: CLI para rotar credenciales WinForce
  vía RDP (extrae `PHPSESSID`, valida sesión, guarda en keyring del proxy).
- [Avance] `validator_app/core/api.py`: `auto_relogin_if_needed()` (re-login si pasó
  `session_max_idle` desde la última actividad), `get_session_cookies()` /
  `set_session_cookies()` para persistencia, usados en `validar_cobertura`/`validar_score`.
- [Avance] `validator_app/gui/main_window.py`: menú "⚙️ Configuración" → diálogo modal
  `_abrir_config_proxy` (IP:puerto + token, toggle mostrar/ocultar, "Probar conexión"),
  guardado/carga vía `ProxyClient.from_keyring()`/`save_to_keyring()`.
- [Verificado] `python -m pytest -q` → 35 passed. `python -m ruff check .` → All checks passed.

### Decisión de geodata del score [RESUELTA 2026-08-27 — opción C]
  - A) Replicar Equifax: oauth `client_credentials` + reverse-geocoding (igual que el
    navegador). Fiel para cualquier coordenada; requiere credenciales del sitio (extraer
    con `--guardar-js`).
  - B) Entrada manual: pedir al agente distrito/ubigeo/dirección del lead y omitir
    segmentación/nse (en la captura venían vacíos en un caso). Requiere probar qué campos
    son obligatorios.
  - **C) Payload mínimo (GANADORA)**: probado `score_cliente` con coordenadas + documento
    reales y todos los campos de geodata vacíos → el servidor respondió correctamente
    (`valor=423, riesgo=MUY ALTO`). No hace falta replicar la geoapi de Equifax ni pedir
    datos manuales al agente. Ver Historial "Prueba real end-to-end (2026-08-27)".

### Prueba real end-to-end (2026-08-27) — dos bugs encontrados y corregidos
- Primera prueba del proyecto contra el servidor real de WinForce (antes todo se verificaba
  solo con dobles de prueba). Login manual en navegador (2FA) → cookie `PHPSESSID`
  capturada → inyectada en sesión `requests` vía nuevo `tools/probar_con_cookie.py`.
- **Bug 1 — BOM UTF-8 en `coordenada.php`**: el servidor antepone un BOM (`﻿`) a la
  respuesta JSON de cobertura; `resp.json()` de `requests` no lo tolera. `_json()`
  (`core/api.py:453`) lo convertía en "respuesta inesperada" sin mostrar la causa. El
  servidor SIEMPRE respondió bien — el bug era 100% del cliente. Fix: `_json()` reintenta
  `json.loads()` quitando el BOM antes de rendirse. Test de regresión
  `test_cobertura_si_con_bom` (con nueva clase `FakeResponseConBOM` que simula el fallo
  real de `requests.json()`).
- **Bug 2 — doble-encodificado del score no implementado**: `_parsear_score` hacía un solo
  `json.loads(dato)`, pero el servidor real envía **2 capas** (confirmado con diagnóstico:
  profundidad 0 = string de 23702 chars, profundidad 1 = string de 20876 chars, profundidad
  final = dict). Esto ya lo decía la Fase 0 (2026-08-18, "JSON doble-encodificado") pero la
  Fase 1 nunca lo implementó — nunca se detectó porque los tests usaban fixtures con una
  sola capa. Fix: decodificación tolerante a profundidad (hasta 3 iteraciones, tope de
  seguridad) en vez de asumir un número fijo de capas. Test de regresión
  `test_score_parsea_reporte_doble_encodificado`.
- **Resultado**: flujo completo cobertura (SI, HORIZONTAL, celda 8764) + score (423, MUY
  ALTO) verificado contra datos reales. **37 tests pasando, ruff limpio.**
- **Login programático confirmado inviable**: el 2FA de Microsoft bloquea una sesión
  `requests` limpia (mismo hallazgo de Fase 1.5, ahora verificado con credenciales reales)
  — valida la arquitectura de Proxy Local + flujo de cookie ya implementada.
- **Nueva herramienta permanente**: `tools/probar_con_cookie.py` — diagnóstico contra el
  servidor real inyectando una cookie de sesión capturada del navegador. Detecta BOM,
  redirects, profundidad de encoding. Conservar para futuras revalidaciones.

### Cierre de la sesión 2026-08-25 [CONTEXTO PARA LA SIGUIENTE — histórico, ver corrección abajo]
- Se completó **FASE 0 Documentación**: creados `docs/` (5 archivos), [`resumenes/2026-08-19.md`](../resumenes/2026-08-19.md), [`Escalabilidad.md`](../Escalabilidad.md), [`anotaciones.md`](../anotaciones.md), actualizados [`AGENTS.md`](../AGENTS.md), [`PlanesAprobados.md`](../PlanesAprobados.md), [`README.md`](../README.md), [`ResumenDelDia.md`](../ResumenDelDia.md)
- **Decisión arquitectónica definitiva**: Proxy Local (Opción B) — 2FA Microsoft bloquea concurrencia
- Estado general al cierre: Fase 0 completa, Fase 1 (core) completa, Fase 1.5 decidida (Proxy Local), FASE 0 Docs completada
- **Nota de corrección (2026-08-26)**: este cierre decía "listo para FASE 1 Proxy Implementation" como próximo paso, pero según el commit log (`877689f`, `801ce05`, `f63660b`, `7cf7ea1`) las FASES 1–5 del proxy y el sistema de códigos de error **ya se implementaron en commits posteriores el mismo 2026-08-25**, sin que este archivo se actualizara. Ver `### Cierre de la sesión 2026-08-26` para el estado real verificado.

### Cierre de la sesión 2026-08-26 [CONTEXTO PARA LA SIGUIENTE]
- **Auditoría de inicio de sesión**: se detectó que este archivo (entonces `Claude.md` en disco, aunque el tracked de git ya era [`AGENTS.md`](../AGENTS.md)) tenía las "Tareas pendientes" desfasadas del código real — daba por pendiente todo el proxy (FASES 1–5) y el cierre 2026-08-25 decía "listo para FASE 1", pero el código ya estaba implementado.
- **Verificado en el árbol real**: `validator_app/proxy/` completo (server.py con 7 rutas, config.py, client.py, rotate_creds.py, winsw.xml, install/uninstall .bat), `core/api.py` con `auto_relogin_if_needed()` (`:267`) y persistencia de cookies (`:282`/`:288`), GUI con menú "⚙️ Configuración" y diálogo de proxy (`main_window.py:33`/`:206`). **35 tests pasando, ruff limpio.**
- **Corregido**: archivo en disco renombrado de `Claude.md` a [`AGENTS.md`](../AGENTS.md) (coincide con el nombre tracked en git y con el título interno; cero referencias rotas, todo el proyecto ya decía "AGENTS.md"). Marcadas `[COMPLETADO]` las tareas 1–6 y 11 de "Tareas pendientes" (dejadas visibles, no borradas). Añadida la regla de auto-actualización (3 momentos: inicio/durante/cierre) y la regla de rotación de resúmenes.
- **Pendiente real para la próxima sesión**: prueba real del core con credenciales (login→cobertura→score), decidir `actualizar_score_cliente`, conectar GUI↔core end-to-end, evaluar creación del lead final, y resolver la decisión de geodata del score (A/B/C, ver arriba).

### Cierre de la sesión 2026-08-27 [CONTEXTO PARA LA SIGUIENTE]
- **Prueba real del core completada** (ver Historial "Prueba real end-to-end (2026-08-27)"):
  login manual con 2FA → cookie inyectada → cobertura (SI) → score (423, MUY ALTO). Dos
  bugs reales encontrados y corregidos en el camino (BOM UTF-8 en `_json()`,
  doble-encodificado no implementado en `_parsear_score`). **37 tests pasando, ruff
  limpio.**
- **Decisión de geodata resuelta**: opción C (payload mínimo) — ya no es un pendiente.
- Marcadas `[COMPLETADO]` las tareas 7 y 12 de "Tareas pendientes"; añadida tarea 13
  registrando `tools/probar_con_cookie.py` como herramienta de diagnóstico permanente.
- **Pendiente real para la próxima sesión**: decidir `actualizar_score_cliente` (tarea 8),
  conectar GUI↔core end-to-end (tarea 9 — hoy solo el proxy está cableado en la GUI,
  standalone sigue roto en `main_window.py:174`), evaluar creación del lead final (tarea
  10). Deuda técnica sin resolver: `requirements.txt` sin `httpx`, `tests/test_proxy.py`
  inexistente, `pyproject.toml` exige Python≥3.14 con la máquina en 3.12 (workaround
  `PYTHONPATH=.` documentado). Commit de esta sesión pendiente de confirmar con el usuario;
  push del commit `abd62ad` (sesión 2026-08-26) también sigue pendiente.

### Cierre de la sesión 2026-09-04 [CONTEXTO PARA LA SIGUIENTE]
- **Fase 0 de medición completada**: `tools/medir_sesion.py` produjo 4 corridas. El dato limpio es **VIVA a 1155s y MUERTA a 1350s**; las corridas de 600s llegaron a 525s. La corrida que murió entre 135s y 210s fue anómala y coincide con la recarga que reemplazó/reutilizó `PHPSESSID`, por lo que no representa el idle-timeout real.
- **Hallazgo de cookie y SSO**: al recargar, `PHPSESSID` cambia y el login con SSO silencioso de Microsoft termina reutilizando la misma cookie anónima; `acceso.php` no regenera la cookie al autenticar. No copiar cookies, credenciales ni coordenadas exactas a este archivo.
- **Keepalive**: `tools/medir_keepalive.py` usa `validar_cobertura` como actividad real y crea una instancia nueva de `ValidatorAPI` por ping para no disparar el guard interno de 120s del cliente. La v1 sobrevivió hasta 2100s y murió a 2400s; la v2 con intervalos variables murió a 1100s. La hipótesis de un tope absoluto de 40 min queda **sin confirmar**; el patrón sugiere posible detección anti-bot por sesiones automatizadas repetidas.
- **Decisión operativa**: pausar nuevas pruebas automatizadas por hoy. La próxima corrida requiere una lista de coordenadas reales del usuario y debe dejar pasar tiempo antes de encadenar sesiones. `tools/medir_keepalive.py` ya acepta `--coords-lista`.
- **Proxy corregido**: `validar_cookie_sesion()` quedó centralizado en `core/api.py`; `rotate_creds.py`, `/admin/login` y `/admin/rotar` trabajan con `{php_sessid}`; `_relogin_silent()` recarga y valida la cookie del keyring en lugar de intentar login programático; `/health` y `/admin/status` exponen `session_alive`. Resultado: **40 tests pasando, ruff limpio**.
- **Pendiente real**: cerrar la investigación del endpoint/intervalo de keepalive; luego implementar Fase 2, el diálogo de cookie de Fase 3, tests y documentación. El historial completo está en [`ResumenDelDia.md`](../ResumenDelDia.md) y debe rotarse a [`HistorialResumenes.md`](../HistorialResumenes.md) al comenzar otro día.

### Cierre de la sesión 2026-09-05 [CONTEXTO PARA LA SIGUIENTE]
- ~~**AL RETOMAR, LO PRIMERO: leer `medir_keepalive.log`.**~~ **[RESUELTO
  2026-09-08]** Se dejó corriendo la corrida v3 toda la noche (arrancó 21:08).
  Desenlace: 37 pings VIVA hasta ≈ 9 h 16 m, muerte limpia a ≈ 9 h 31 m → **hay
  un tope absoluto de sesión ≈ 9.5 h**, pero el re-login programado sigue siendo
  inviable (2FA), así que la Fase 2 avisa al owner y este reinyecta la cookie al
  inicio del turno. Ver `### Cierre de la sesión 2026-09-08`.
- **5 commits, todos en `origin/main`**: `5506ed4` (visibilidad de fallos del
  proxy + caché `session_alive` + sync [`docs/arquitectura.md`](arquitectura.md) y árbol `tools/`),
  `44d1132` (rotación 2026-09-04 → historial), `3925dbf` (`medir_keepalive.py`
  v3 + `tests/test_medir_keepalive.py`), `26e7567` (`coords_prueba.txt` a 49),
  `82f9a4c` (arranque de `tools/` sin `PYTHONPATH`).
- **Investigación de keepalive — casi cerrada**: v3 corrigió el método (medía
  tiempo de test, no edad de sesión; cualquier error contaba como muerte). Con
  el método bueno, 2h+ de pings cada 15 min sin un fallo → el keepalive
  funciona, y "tope a 40 min" + "anti-bot" quedan muy debilitados. Detalle en
  [`anotaciones.md`](../anotaciones.md) ("Revisión del método" + "Dos límites de sesión", con nota de
  estado 2026-09-05).
- **49 tests pasando, ruff limpio** (eran 40; +9 del clasificador de
  `medir_keepalive`). Sin cambios de código en el proxy más allá de `5506ed4`.
- **[`AGENTS.md`](../AGENTS.md) entró al commit con ediciones del usuario** (nota "Informes
  diarios", ítems 14–17 previos, este propio bloque de contexto) además de las
  de la sesión.
- **Deuda vieja sin cerrar** (no tocada hoy) [→ CERRADA 2026-09-08, ver ese
  cierre]: [`resumenes/2026-09-04.md`](../resumenes/2026-09-04.md) nunca se creó (la rotación de esa fecha solo
  hizo la entrada condensada); `requirements.txt` sin `httpx`; `pyproject.toml`
  exige Python≥3.14.
- **Pendiente real**: leer el log → fijar `keepalive_interval_seconds` y
  confirmar el diseño "latido perezoso" → implementar Fase 2 → Fase 3 (diálogo
  de cookie en GUI) → Fase 4 (`tests/test_proxy.py`) → Fase 5 (docs).

### Cierre de la sesión 2026-09-08 [CONTEXTO PARA LA SIGUIENTE]
- **Inicio**: repo local 6 commits por detrás de `origin/main` (`1dcecc6` →
  `3c1baa5`); `git pull --ff-only` limpio. Esos 6 commits son de la sesión
  2026-09-05 hecha en la otra máquina.
- **Investigación de keepalive CERRADA** — el "AL RETOMAR, LO PRIMERO: leer
  `medir_keepalive.log`" del cierre 2026-09-05 queda resuelto. Reporte final de
  la corrida v3 (arrancó 2026-09-05 21:08, ping fijo 900s, 49 coords): **37 pings
  consecutivos VIVA** hasta ≈ 9 h 16 m de edad de sesión; muerte **limpia** a
  ≈ 9 h 31 m, confirmada por `validar_cookie_sesion()`. Idle-timeout, anti-bot y
  "tope a 40 min" **descartados**; **tope absoluto de sesión ≈ 9.5 h desde el
  login** confirmado. `keepalive_interval_seconds = 900` fijado; Fase 2 lista.
- **Documentación sincronizada** con la investigación cerrada: [`PlanesAprobados.md`](../PlanesAprobados.md)
  (addendum, Fase 0 act. 2026-09-08, Fase 2, cola activa), [`anotaciones.md`](../anotaciones.md)
  ("Dos límites de sesión" + "Revisión del método", ambos con el desenlace),
  [`AGENTS.md`](../AGENTS.md) (ítems 15–16 + este cierre). [`README.md`](../README.md) no se tocó (la
  investigación es interna; la gestión de sesión que describe sigue vigente).
- **Nuevo: hook de auto-actualización de docs** — `.claude/settings.json` +
  `.claude/hooks/historial_sync.py` (hook `PostToolUse`). Al agregar entradas a
  [`HistorialResumenes.md`](../HistorialResumenes.md) recuerda sincronizar [`anotaciones.md`](../anotaciones.md) /
  [`PlanesAprobados.md`](../PlanesAprobados.md) / [`AGENTS.md`](../AGENTS.md); cada 3 entradas nuevas, también [`README.md`](../README.md).
  Estado local en `.claude/hooks/historial_sync_state.local.json` (gitignored).
  Ver "Regla de auto-actualización de la documentación".
- **Deuda técnica cerrada (2ª parte de la sesión)**: `httpx` → `requirements.txt`;
  `requires-python` → `>=3.12` + versión unificada en todo el repo; snapshots
  [`resumenes/2026-09-04.md`](../resumenes/2026-09-04.md) y `2026-09-05.md` creados. Ver Tareas pendientes ítem 21
  y [`TestingLog.md`](../TestingLog.md). Sin cambios de código; 49 tests / ruff en verde.
- **Fase 2A — keepalive del proxy (3ª parte de la sesión)**: `_keepalive_loop` +
  `ProxyValidatorAPI._keepalive_tick` (`server.py`), config `keepalive_*`
  (`config.py`), "latido perezoso" (no pinga si los agentes ya generan tráfico),
  aviso al owner + `session_dead_since` en `/admin/status` cuando la sesión muere
  pese al keepalive. Fix del guard idle de 120s del cliente-core. `tests/test_proxy.py`
  NUEVO (12 tests). Probado end-to-end contra WinForce real (detectó una sesión
  muerta y disparó el `ERROR` de aviso). Ver ítem 16.
- **Fase 2.5 — login asistido (4ª parte de la sesión)**: `login_asistido.py` NUEVO
  (Playwright captura la `PHPSESSID` de `context.cookies()`); `rotate_creds.py` v2
  (asistido por defecto + `messagebox`, `--manual` fallback, `--fresh`);
  `install_service.bat` descarga Chromium + crea el `.lnk` del Escritorio;
  `playwright` → `requirements-proxy.txt`; `.browser_profile/` gitignored.
  `tests/test_login_asistido.py` NUEVO (10 tests). Ver ítem 22. Ahora el owner
  renueva la sesión con **doble clic**, sin F12.
- **Fase 2.5d — extensión de Chrome (5ª parte)**: la renovación pasa a ser un clic
  en el navegador cotidiano del owner (badge rojo → clic → cookie a
  `/local/renovar`). `_instalar_extension.py` la fuerza-instala por política.
  `tests/test_proxy.py` estrena FastAPI `TestClient` (adelanta parte de la Fase 4).
  Ver ítem 23. Login asistido + `--manual` quedan de fallback.
- **Fase 3 — diálogo de cookie en la GUI (6ª parte)**: `validator_app/gui/session_config.py`
  NUEVO (keyring `JSWinCoverage`/`session_cookie` + `validar_y_guardar` +
  `cliente_standalone`); menú "⚙ Configurar Sesión (standalone)" +
  `_abrir_config_sesion()` en `main_window.py`; la rama standalone deja de usar el
  `ValidatorAPI` sin sesión de `api.obtener_cliente()`. 6 tests
  (`tests/test_session_config.py`). Smoke: la GUI arranca, el menú y el diálogo
  aparecen; sin sesión el estado dice "standalone SIN sesion".
- **Fase 4 — tests de la capa FastAPI (7ª parte)**: `tests/test_proxy.py` cubre
  ahora todos los endpoints (`/api/*`, `/health`, `/admin/*`), el middleware de
  auth (token + IP, admin key) y los 3 exception handlers. 14 tests nuevos; sin
  bugs en `server.py`. Cierra el gap de "no hay tests del proxy".
- **104 tests, ruff limpio** al cierre de esta parte.
- **Pendiente real** (al cierre 2026-09-08): Fase 5 (barrido de docs). Deuda
  vieja: decidir `actualizar_score_cliente` / `newsearch.php`; prueba manual de la
  GUI standalone y de la extensión con cookie real; `config.yaml` no se lee.
  → **La prueba de la GUI y el `config.yaml` se cerraron en la sesión 2026-09-09
  (Etapas C y 0). Ver el cierre de abajo.**
- **Aviso**: durante la sesión, al limpiar un Chrome zombie de una prueba se hizo
  `taskkill /IM chrome.exe` (cerró todo Chrome de la máquina). No repetir — matar
  solo el proceso hijo del perfil de prueba.
- **Observación** (al cierre 2026-09-08; **RESUELTA 2026-09-09**, commit `d9c1ef7`):
  `config.yaml` no se estaba leyendo (pydantic-settings sin
  `YamlConfigSettingsSource`). Arreglado en la Etapa 0 con
  `settings_customise_sources` + `_CONFIG_YAML` absoluto + `tests/test_config.py`.

### Cierre de la sesión 2026-09-09 [CONTEXTO PARA LA SIGUIENTE]

- **Inicio**: se retomó tras la Fase 4 (`e13a778`), working tree limpio.
  Objetivo del día: **poner en marcha el proxy end-to-end** (nunca había corrido
  contra una sesión WinForce viva; el instalador nunca se había ejecutado).
- **Etapa 0 — desbloquear el arranque** (`d9c1ef7`, `ffa213a`, `b70dacf`):
  `config.yaml` ahora se lee de verdad (`YamlConfigSettingsSource` +
  `_CONFIG_YAML` absoluto; `tests/test_config.py` NUEVO, 5 tests). 3 bugs de
  `install_service.bat` que lo detenían + el mensaje de error `:262` que mandaba
  al "Visor de Eventos". `winsw.xml` sacado del control de versiones →
  `winsw.xml.example` + gitignore. ACL de `config.yaml` (SYSTEM + Administradores).
- **Etapas A / B / C — validación end-to-end**:
  - A: proxy en primer plano en esta PC (puerto 8090 ≠ default, para demostrar
    que lee el YAML); auth verificada (401/403 donde toca).
  - B: sesión WinForce viva (perfil persistente `.browser_profile/`, SSO de
    Microsoft ya guardado → sin 2FA); **validación real**: cobertura `SI /
    HORIZONTAL / celda 8764`, score `423 / MUY ALTO` — idéntico al baseline de
    2026-08-27. Bug real encontrado y arreglado (`3f63e8f`):
    `ScoreResponse.deuda_total` reventaba con HTTP 500 porque WinForce manda
    `DeudaTotal: 0` como int cuando no hay deuda.
  - C: **la GUI Tkinter contra el proxy** (⚙ → Configurar Proxy → keyring
    `JSWinClient`) validando cobertura y score reales. Cierra la prueba manual
    que arrastraba la Fase 3. El paso "standalone" (C.12) ya no es alcanzable
    desde la UI (el modo proxy siempre gana); se pospone.
  - **Incidente de tests** (`ffc5296`): `test_proxy.py:169` llamaba a
    `set_session_cookie("cookie-nueva")` sin mockear keyring → la suite escribía
    `{"PHPSESSID": "cookie-nueva"}` en `JSWinProxy/credentials_cookies` **real**,
    la clave que el proxy lee al arrancar → tras cualquier `pytest`, el proxy
    restauraba una cookie de pega. `tests/conftest.py` NUEVO aísla el keyring en
    memoria (fixture autouse). Bonus: la suite bajó de 5.3s a 2.1s.
- **Etapa R — robustez de la detección de sesión muerta** (`82f3604`→`67ec0e4`):
  la Etapa C destapó que el proxy podía quedarse sin sesión WinForce **sin que
  nadie se entere**. 4 frentes:
  - **R1** — el bug de fondo: `auto_relogin_if_needed()` refrescaba
    `_last_activity` en toda petición (incluso las fallidas) → con 20 agentes
    reintentando contra una sesión muerta, el keepalive nunca pinchaba y el
    `log.error` "AVISO AL OWNER" **no se emitía jamás**. Ahora solo cuenta el
    éxito real. + validación de la cookie **al arrancar** (`session_dead_since`
    se fija desde el segundo 0, antes: 900s de ceguera con `logged_in:true`
    mintiendo). + primer keepalive a 60s. + `_marcar_sesion_muerta/viva()`
    centralizado e idempotente.
  - **R2** — fail-fast: `SesionCaducadaError` → **HTTP 503** + `Retry-After: 120`,
    lanzado ANTES de tocar WinForce. `ProxyClient` lo trata como terminal
    (`ProxySesionCaducadaError`, sin reintentos). La GUI muestra un aviso suave.
    `HealthResult.session_alive` ahora se parsea; "Probar conexión" pinta ámbar.
  - **R3** — aviso al owner por 3 capas: (A) el 503 con mensaje accionable al
    agente; (B) **evento de Windows** (`eventcreate`, origen JSWinProxy, ID
    101/102) + **tarea programada** `JSWinProxy-AvisoSesion` (`install_service.bat`
    paso 11/12 nuevo) que le saca un `msg *` al owner — vía nativa para un
    servicio LocalSystem; (C) **toast de la extensión** en la transición
    (`chrome.storage.session`, permiso `storage` nuevo); (D) **webhook opcional**
    `config.alert_webhook_url` (`{"text": ...}`, Teams/Slack/Discord).
  - `tests/test_client.py` NUEVO (el cliente no tenía tests). `conftest.py` gana
    `avisos_capturados` (el aviso toca el Event Log real → se aísla como el
    keyring).
- **[`Roadmap.md`](../Roadmap.md) NUEVO** — vista única de qué se hizo / qué falta / en qué orden.
  Registrado en el mapa de conocimiento de este archivo (punto 2) y en
  `historial_sync.py`. [`PlanesAprobados.md`](../PlanesAprobados.md) recibió el plan de puesta en marcha
  (Etapas 0/A–E, antes solo en `~/.claude/plans/`) y el **checklist completo de
  las 19 incoherencias doc↔código** con `archivo:línea`.
- **Estado al cierre**: **124 tests, ruff limpio, TODO pusheado a `origin/main`**
  (hasta el commit de este cierre). Working tree limpio.
- **Lo que sigue — Etapa 0.5** (spec completa en [`PlanesAprobados.md`](../PlanesAprobados.md), "Puesta en
  marcha del proxy"): `rotate_creds.py` debe empujar la cookie por HTTP, no
  escribir el keyring del owner — el servicio corre como LocalSystem y lee otro
  almacén. Bloquea la Etapa D.
- **Avisos operativos para la otra PC**:
  - La sesión del proxy quedó **muerta a propósito** (se perdió al reiniciarlo
    para el `keepalive_interval`); se renueva por la extensión / `/admin/rotar`
    cuando se retome trabajo que la necesite.
  - `eventcreate` sin privilegios elevados da "Acceso denegado" (probar en
    foreground). Bajo el servicio LocalSystem funciona; se verifica en la Etapa D.
    **[CORRECCIÓN 2026-10-02]** En una instalación limpia NO funciona ni como
    LocalSystem: `install_service.bat` registra el origen con `New-EventLog` y
    `eventcreate` solo acepta orígenes propios (`CustomSource=1`). Ahora
    `server._aviso_event_log` usa `ReportEventW` — ver `actualizacion-windows-11/`.
  - `config.yaml`, `proxy_token.txt`, `admin_key.txt` son gitignored → **no
    están en git**; en la otra PC hay que regenerarlos (o correr
    `install_service.bat`). El `config.yaml` local de esta PC usa puerto 8090.

### Cierre de la sesión 2026-09-11 [CONTEXTO PARA LA SIGUIENTE]

- **Inicio**: la sesión anterior había dejado la **Etapa 0.5 a medio hacer y sin
  commitear** — 1 commit local sin pushear (rotación de [`ResumenDelDia.md`](../ResumenDelDia.md)) + 4
  archivos modificados (`rotate_creds.py`, `config.py`, `test_config.py`,
  `test_login_asistido.py`) con el cambio de fondo ya escrito pero
  **`tests/test_login_asistido.py` roto** (seguía mockeando la función vieja
  `save_session_to_keyring`, renombrada a `push_session_cookie`) y `ruff` con un
  `import httpx` sin usar + una línea larga. Se detectó al preguntar "¿ya hicimos
  la Fase 0.5?" y correr `git status` / `pytest`.
- **Etapa 0.5 — cerrada** (ver ítem 31 de Tareas pendientes para el detalle
  técnico): terminado lo que estaba a medias, y el `import httpx` sin usar
  resultó ser la pista de que faltaba testear `push_session_cookie()` de verdad
  (antes solo se mockeaba en los tests de dispatch) — se añadieron 4 tests con
  `httpx.post` monkeypatcheado + un smoke en vivo contra el proxy real (cookie
  falsa → 401 real de `/local/renovar`, no mockeado).
- **Documentación sincronizada** con lo que la 0.5 volvió obsoleto (no un barrido
  completo — eso sigue siendo la Fase 5): [`anotaciones.md`](../anotaciones.md), [`docs/rotacion-credenciales.md`](rotacion-credenciales.md),
  [`PlanesAprobados.md`](../PlanesAprobados.md), [`Roadmap.md`](../Roadmap.md). Ningún archivo del repo menciona ya
  `save_session_to_keyring`.
- **Estado al cierre**: **129 tests, ruff limpio**, todo commiteado y pusheado a
  `origin/main`. Working tree limpio.
- **Lo que sigue — Etapa D** (servicio de Windows en la PC de oficina): ya no la
  bloquea nada (R y 0.5 completadas). Checklist de los 12 pasos en
  [`PlanesAprobados.md`](../PlanesAprobados.md) ("Puesta en marcha del proxy" → Etapa D).
- **Lección para la próxima sesión**: si `git status` muestra cambios sin
  commitear al retomar, no asumir que son ruido — correr `pytest`/`ruff`
  primero; puede ser una fase real a medio terminar (como esta vez).

### Cierre de la sesión 2026-09-16 [CONTEXTO PARA LA SIGUIENTE]

- **Continuidad del 15-sep**: se archivó [`resumenes/2026-09-15.md`](../resumenes/2026-09-15.md). El ensayo del
  instalador había llegado hasta la descarga de WinSW; `abff2e4` corrigió la URL
  inexistente, añadió `curl.exe` + fallback TLS 1.2 y escapó flechas que CMD
  trataba como redirecciones.
- **Activación RSA habilitada**: el PEM privado proporcionado por el owner se
  mantuvo local e ignorado. Solo se derivó su llave pública para `signer.py` y se
  verificó el par sin revelar la privada. El PEM quedó con ACL limitada a usuario,
  SYSTEM y Administradores.
- **Consola owner separada**: `generator/owner_app.py` genera/copia códigos por
  huella, informa el estado del servicio/proxy y abre la renovación asistida de
  WinForce. `build-owner.ps1` produce `JSConnect-Win-Owner.exe`; empaquetado,
  busca `private_key.pem` junto al `.exe`.
- **Primer intento y corrección de UX**: al copiar manualmente apareció “código
  inválido o de otra máquina”. Se añadieron botones **Copiar huella** y **Pegar
  código**, formato estricto de huella y mensajes diferentes para código
  incompleto, formato inválido o firma de otra PC.
- **Prueba manual final**: el owner generó el código y el agente quedó activado.
  El usuario confirmó que todo funcionó. Los builds se repitieron limpios y en
  secuencia porque dos PyInstaller paralelos comparten caché y se interfieren.
- **Auditoría**: 141 tests, `ruff check .` y `git diff --check` en verde. `.venv`,
  `dist/`, `.spec` y `generator/private_key.pem` permanecen ignorados. No se
  publica Release en este cierre.
- **Siguiente paso aprobado — Etapa D en la PC owner oficial**: `git pull`,
  transferir el PEM por un canal privado y aplicar ACL; construir/abrir la
  consola y hacer una activación de control; ejecutar `install_service.bat`
  elevado; iniciar sesión en WinForce; comprobar persistencia de la cookie bajo
  LocalSystem después de reiniciar; configurar un agente con
  `http://<ip>:8080`; validar cobertura/score, logs, avisos y firewall LAN. Luego
  cerrar el runbook de la Etapa E y el barrido final de documentación.


### Cierre de la sesión 2026-09-18 [CONTEXTO PARA LA SIGUIENTE]

- **Decisión**: ensayo completo en la PC de desarrollo antes de la PC owner oficial
  (Windows 10 Pro). La oficina tiene **15 PC** hoy; meta 35; primero 2 agentes
  piloto. El ensayo no debe coexistir con el proxy de la oficina (una sola sesión
  WinForce); se desinstala al terminar (`uninstall_service.bat`).
- **Hecho hoy** (todo commiteado): instalador re-ejecutable con pregunta de tokens y
  aviso de extensión; consola owner que consulta `/health` aunque no cargue
  `config.yaml` y con botón **Reiniciar servicio**; agente con **Activación / Huella
  de la PC** en el menú; loopback siempre permitido; tests hermeticos (157). Docs:
  arquitectura ("Control de acceso"), Escalabilidad (tabla VPN), glosario, runbook
  de "Qué llevar a la PC owner".
- **Hallazgos**: el instalador no crea regla de firewall; la consola owner no crea
  acceso directo; la extensión forzada por política no se aplica en PC no
  gestionada; el servicio necesita reinicio tras cambiar código o `config.yaml`.
- **Decisión de whitelist** (no volver a preguntar): las IP públicas del router
  (direcciones retiradas del repo el 2026-12-09, que es público) NO se agregan a
  `allowed_networks`; en LAN el proxy ve IPs privadas. Con VPN Tailscale
  (`100.64.0.0/10`) ya está cubierto; otra VPN → añadir su rango.
- **Abierto**: `/health` mostró `session_alive: false` y el log "sesión MUERTA" a las
  15:06, 15:32 y 15:45 pese a renovaciones 200. Hipótesis sin confirmar: el login del
  Chrome cotidiano y el de la ventana del icono se invalidan entre sí. Prueba: una
  sola vía de login (Chrome + extensión) y `/health` a 1, 5 y 10 minutos.
- **Construcción desde cero ensayada**: clon limpio → `venv` → `requirements-dev.txt` →
  `build-owner.ps1` + `build.ps1` (≈3 min, 157 tests, ambos `.exe` arrancan). Usar
  carpeta corta (WinError 206), restaurar `validator_app/version.py`, `gh` no instalado.
  Runbook: [`docs/proxy-deploy.md`](proxy-deploy.md) → "Construir los ejecutables en la PC oficial".
- **Siguiente sesión**: confirmar sesión estable; persistencia tras reiniciar el
  servicio; firewall probado desde otra PC; `tools/probar_concurrencia.py`;
  `uninstall_service.bat`; publicar el agente con `publish-release.ps1` para los 15
  PC; luego Etapa D/E en la PC oficial (llevar `private_key.pem`; ver
  [`docs/proxy-deploy.md`](proxy-deploy.md)) y Fase 5 (barrido de documentación). Decidir si el firewall
  y el acceso directo de la consola owner deben crearse automáticamente.

### Cierre de la sesión 2026-09-21 [CONTEXTO PARA LA SIGUIENTE]

- **Origen**: el owner propuso mostrar/copiar `proxy_token` y `admin_key` en la
  consola owner. **Hallazgos de seguridad** en el camino: `admin_key` era
  superconjunto de `proxy_token` (`/admin/config` lo devolvía en claro);
  `verify_admin_key` no validaba IP con el server en `0.0.0.0`; `proxy_token` abre
  `/api/score` (dato personal por DNI).
- **Hecho**: `/admin/*` restringido a loopback (no configurable); comparación de
  tokens en tiempo constante; `secretos.py` NUEVO (lectura/rotación preservando el
  resto de `config.yaml` + ACL + reinicio del servicio); panel "Credenciales del
  proxy" en `owner_app.py` (Mostrar 30 s / Copiar 60 s / Rotar, vía relanzo elevado
  con UAC). `private_key.pem` nunca aparece en la GUI.
- **Traspaso futuro**: [`TraspasoInmediato.md`](../TraspasoInmediato.md) NUEVO (plan sin implementar) para el
  día que el proxy tenga que moverse de PC.
- **Releases**: primer Release conjunto de owner+agente (`v2026.09.21`). Bug real
  encontrado: el updater podía elegir el `.exe` equivocado o cruzar checksums con
  dos ejecutables en el mismo Release — corregido en `check.py`/`download.py` con
  `tests/test_updater.py` NUEVO (13 casos), verificado contra la API real de GitHub.
- **Tests**: 157 → **191**, ruff limpio.
- **Siguiente sesión**: probar el flujo elevado de credenciales en la PC oficial
  con el servicio instalado (UAC real, `sc qc` contra un binPath real, rotación
  end-to-end); probar en vivo la descarga+reemplazo del updater; resto de
  pendientes del 2026-09-18 sigue abierto.

### Cierre de la sesión 2026-09-22 [CONTEXTO PARA LA SIGUIENTE]

- **Origen**: al probar en vivo (PC de casa, proxy de desarrollo instalado) el
  panel de credenciales del 2026-09-21, **Mostrar** fallaba con "UAC cancelado"
  sin que apareciera ningún diálogo real, incluso corriendo la consola como
  Administrador.
- **Bug 1**: `_ejecutar_elevado()` combinaba `-Verb RunAs` con
  `-RedirectStandardOutput` en el mismo `Start-Process` — combinación inválida en
  PowerShell, rechazada antes de mostrar el UAC. Fix: la ruta de salida se pasa
  como argumento posicional; el subcomando elevado escribe el JSON al archivo en
  vez de stdout. Se agregó confirmación propia antes del UAC en **Mostrar** (no
  tenía ninguna) y se amplió el aviso/mensaje final de **Rotar** (UAC + dónde
  colocar el valor nuevo).
- **Bug 2** (destapado al verificar el fix del Bug 1 en vivo): `ruta_instalacion()`
  buscaba `BINARY_PATH_NAME` en la salida de `sc qc`, pero Windows en español (toda
  la oficina) la traduce a `NOMBRE_RUTA_BINARIO` — nunca matcheaba y fallaba con
  "config.yaml no encontrado" aunque el servicio y el archivo sí existían. Fix:
  reconoce ambas etiquetas, inglés primero, español como segunda opción.
- **Verificado en vivo** end-to-end (Mostrar y Rotar, `proxy_token` y
  `admin_key`) en una PC con el servicio real instalado.
- **Tests**: 191 → **193**, ruff limpio. **Release**: `v2026.09.22` con ambos
  `.exe` corregidos, reemplazando `v2026.09.21`.
- **Siguiente sesión**: repetir la verificación del flujo elevado en la PC
  oficial de la oficina (esta PC es solo de desarrollo/pruebas); resto de
  pendientes del 2026-09-21 sigue abierto.

### Cierre de la sesión 2026-09-25 [CONTEXTO PARA LA SIGUIENTE]

- **Origen**: primer despliegue real con agente y owner en PC **distintas**
  (hasta ahora siempre se había probado con ambos en la misma PC). Al configurar
  el agente con `http://localhost:8080` falló con
  `[WinError 10061] ... denegó expresamente dicha conexión`: `localhost` en la
  PC del agente apunta al propio agente, no a la PC del proxy.
- **Fix**: `generator/owner_app.py` gana `detectar_ip_lan()` (socket UDP a
  `8.8.8.8:80` + `getsockname()`; respaldo `getaddrinfo(hostname)` si no hay ruta
  por defecto; descarta loopback y APIPA), `puerto_proxy_local()` (reutiliza
  `_url_proxy_local()`) y `url_para_agentes()`. La UI del owner muestra "URL para
  los agentes" (`http://<ip-detectada>:<puerto>`) lista para copiar, junto al
  estado del proxy — evita tener que sacar la IP a mano con `ipconfig`.
- **Verificado en esta PC**: `detectar_ip_lan()` devuelve `192.168.18.49`,
  coincide con `ipconfig`; la URL armada es `http://192.168.18.49:8080`.
- **Tests**: 193 → **201** (8 nuevos en `test_owner_app.py`, TDD rojo→verde),
  ruff limpio.
- **Documentación**: [`docs/proxy-deploy.md`](proxy-deploy.md) (aviso de no usar `localhost` en
  agentes remotos + fila en troubleshooting), [`README.md`](../README.md) (es/en),
  [`TestingLog.md`](../TestingLog.md), [`anotaciones.md`](../anotaciones.md) (nota en "Loopback" para no confundir este
  bug con el de 2026-09-18, + entrada nueva "URL para los agentes"), [`Roadmap.md`](../Roadmap.md).
- **Release**: `v2026.09.25` publicado con ambos `.exe` reconstruidos,
  reemplazando `v2026.09.22` como "Latest".
- **Segundo hallazgo, mismo día — el chequeo de actualización siempre "encontraba"
  una versión nueva**: reportado al usuario al cierre de la primera parte de la
  sesión, y corregido a continuación (mismo día). Causa:
  `validator_app/updater/check.py::hay_actualizacion()` comparaba el commit
  embebido contra `release["target_commitish"]` — ese campo de la API de GitHub
  Releases es la **rama** sobre la que se creó el tag (`"main"`, verificado con
  `gh release view ... --json targetCommitish`), no un SHA, así que nunca
  coincidía con el commit real y el chequeo creía SIEMPRE que había una
  actualización pendiente. **No era necesario publicar un Release por cada
  commit** — el bug estaba en la comparación, no en la cadencia de Releases.
  Fix: `_commit_de_tag()` (NUEVO) resuelve el SHA real vía
  `GET /repos/{owner}/{repo}/commits/{tag_name}` (ese endpoint resuelve tags
  igual que SHAs o ramas) y `hay_actualizacion()` compara contra eso; un fallo al
  resolverlo devuelve `None` (no nagea) en vez de un falso positivo. Verificado
  en vivo contra `v2026.09.25`: `_commit_de_tag("v2026.09.25")` devuelve
  `ec575f3f...` — coincide exactamente con el commit embebido en el `.exe`
  publicado. 8 tests nuevos en `test_updater.py` (TDD rojo→verde). **201 → 206
  tests, ruff limpio.**
- **Decisión de proceso** (pedido explícito del usuario): un Release **no** se
  publica automáticamente al cerrar cada sesión — solo cuando el usuario lo pide
  de forma explícita. Este fix del updater se dejó comiteado y pusheado **sin
  Release nuevo**, porque no cambia nada que el agente ya instalado necesite.
- **Tercera parte, mismo día — el instalador no abría el puerto en el Firewall**:
  tras el fix de la URL, el mismo agente pasó de `WinError 10061` a **Timeout tras
  5.0s conect / 10.0s lectura** — la firma exacta de un firewall que descarta el
  paquete en silencio (Windows Firewall por defecto) en vez de rechazarlo, y
  confirma que la IP/puerto ya estaban bien. `install_service.bat` ya imprimía el
  comando `New-NetFirewallRule` al final como nota manual (gap anotado desde el
  ensayo del 2026-09-18), pero nunca lo ejecutaba. Fix: nuevo paso `[11/13]`
  (`Get-NetFirewallRule` idempotente + `New-NetFirewallRule -LocalPort
  !PROXY_PORT!`, con `[WARN]` y comando manual de fallback si el firewall está
  gobernado por Directiva de Grupo/dominio) — instalador renumerado de 12 a 13
  pasos; `uninstall_service.bat` quita la regla al desinstalar. Se le dio al
  usuario el comando manual para desbloquear el agente ya mismo, en paralelo al
  fix del instalador. 3 tests nuevos en `test_install_bat.py`, incluida una guarda
  genérica (`test_los_pasos_numerados_son_consistentes`) contra volver a olvidar
  renumerar un paso al agregar/quitar uno. 206 → **209 tests, ruff limpio**.
  Documentación: [`docs/proxy-deploy.md`](proxy-deploy.md) (sección Firewall + fila de troubleshooting
  para el caso timeout), [`Roadmap.md`](../Roadmap.md), [`PlanesAprobados.md`](../PlanesAprobados.md) (Etapa D). Sin Release
  (no afecta a ningún `.exe`, el `.bat` no se empaqueta).
- **Cuarta parte, mismo día — validar cobertura o score por separado**: con el
  proxy ya conectando de punta a punta, el pedido pasó a una función nueva: el
  botón VALIDAR exigía coordenadas Y documento siempre. Se desacoplaron (ver
  tarea 39): un solo botón "VALIDAR" detecta qué campo(s) llenó el agente. El
  único punto de riesgo real (score sin coordenadas, nunca probado contra
  WinForce) se verificó **en vivo** contra el proxy real de esta PC: se reinició
  el servicio para cargar el cambio, el usuario dio el `PROXY_TOKEN` por chat
  (usado solo para la prueba puntual, no guardado en ningún archivo) y
  `POST /api/score` con `lat`/`lon` en `null` para el DNI de prueba `10412031`
  devolvió `Score 862 / BAJO riesgo` (HTTP 200) — confirma que WinForce no
  necesita coordenadas para el score. Antes de eso se intentó leer la cookie de
  sesión directo del keyring de esta PC para probar sin pedir el token, pero
  falló: la cookie vive en el almacén de **LocalSystem** (la cuenta del
  servicio), inaccesible incluso como Administrador — la misma razón por la que
  el proyecto ya tuvo que construir el puente HTTP `/local/renovar` en la Etapa
  0.5 en vez de compartir el keyring. 209 → **212 tests**, ruff limpio.
- **Confirmado tras el cierre — los 4 casos en la app real**: se abrió una
  instancia real de `App` (no un mock de la lógica) con un cliente falso que usa
  las mismas dataclasses de `ProxyClient`, corriendo `mainloop()` de verdad
  (necesario: `_validar_en_hilo` llama `self.after()` desde un hilo aparte, y en
  Tkinter/3.14 eso exige el mainloop corriendo, no un `update()` manual — el
  primer intento con `update()` falló con `RuntimeError: main thread is not in
  main loop`, error de arnés de prueba, no de la app). Los 4 casos mostraron
  exactamente lo diseñado: solo coordenadas → `Cobertura: SI` / `Score: —` (no
  se ingresó documento); solo documento → `Cobertura: —` (no se ingresaron
  coordenadas) / `Score: 862 - VALIDO`; ambos → ambos resueltos; ninguno → error
  "Ingresa coordenadas y/o un documento." sin llamar al cliente.
- **Quinta y sexta parte — rediseño visual (3 etapas)**: pedido nuevo del
  usuario, ver tarea 40 para el detalle completo. Decisión de framework
  (ttkbootstrap, no CustomTkinter — este último no soporta `--onefile`).
  Etapa 1 (iconos, con un bug real de bundling de Pillow encontrado y
  corregido), Etapa 2 (tema `cosmo`/`superhero` + indicadores de cobertura/score
  coloreados por riesgo + fix de contraste WCAG en el owner + instrucciones de
  la extensión en la consola owner), Etapa 3 (barra lateral de navegación del
  agente, rediseñada a ítem plano tras dos rondas de feedback del usuario).
  Cada etapa se comiteó por separado, verificada con `mainloop()` real y
  `ttk.Style().lookup()`/`.colors` (nunca con capturas de pantalla reales tras
  el incidente de la Etapa 2 — ver más abajo). **219 tests, ruff limpio** al
  cierre de las 3 etapas.
- **Incidente de una captura de pantalla** (Etapa 2, verificación de la
  consola owner): un bug de coordenadas en un script de PowerShell para
  capturar la ventana del owner capturó por error un fragmento de contenido
  ajeno de la pantalla del usuario (no relacionado con la app). Se borró de
  inmediato sin usarlo ni describir su contenido, y no se volvió a intentar
  ninguna captura de pantalla real en el resto de la sesión — la verificación
  visual pasó a hacerse con `ttk.Style().lookup()`/`.colors` (colores y estilos
  reales, sin tocar la pantalla) y dejando las ventanas reales abiertas para
  que el usuario mismo las revise.
- **Siguiente sesión**: confirmar en la PC del agente real que reportó ambos
  errores de conexión que ya conecta de punta a punta; probar el paso `[11/13]`
  del instalador en una instalación/reinstalación real (no se pudo ejecutar el
  `.bat` desde aquí); seguir puliendo el rediseño visual si el usuario lo pide
  (ya avisó que lo retocará otro día). Resto de pendientes de cierres
  anteriores (Etapa D/E en la PC oficial, Fase 5 de documentación, decisión de
  `actualizar_score_cliente`/`newsearch.php`) sigue abierto.

### Cierre de la sesión 2026-09-27 [CONTEXTO PARA LA SIGUIENTE — hecha en otra PC]

- **Hallazgo**: `docs/DiagramasUML/` (6 diagramas PlantUML) nunca se había
  commiteado — la regla del `.gitignore` apuntaba a `diagramas-locales/`, una
  carpeta inexistente, así que los `.puml` reales quedaban fuera de git en
  silencio. Además reflejaban una versión vieja del sistema (sin GUI
  ttkbootstrap, sin `ProxyError`, sin la validación separada de
  cobertura/score, sin las guardas reales de `/admin/*` y `/local/*`).
- **Fix**: movidos y corregidos a `docs/diagramas/` — **8 diagramas** + tema
  compartido `_comun.puml` + [`docs/diagramas/README.md`](diagramas/README.md). Se agregó la consola
  owner (faltaba, pese a ser el segundo `.exe` del Release) y 2 diagramas
  nuevos: secuencia de renovación de sesión (extensión Chrome vs. consola
  owner) y actividad del owner. `tests/test_diagramas.py` NUEVO valida sintaxis
  básica y que las clases citadas sigan existiendo en el código (no valida
  contenido semántico — cada diagrama lleva un `footer` con el SHA corto contra
  el que se verificó por última vez).
- **Commit aparte** (`6119b6e`, anterior a los diagramas): el usuario agregó a
  mano una nota de duda en [`Escalabilidad.md`](../Escalabilidad.md), bajo la afirmación "No hay que
  reescribir nada. La arquitectura ya está preparada. Solo activar VPN y
  configurar DNS.": *"mi seguridad ante esta afirmacion es dudosa... revisa por
  siacaso"*. **Sigue sin resolver.**
- **Documentación sincronizada**: [`AGENTS.md`](../AGENTS.md) (árbol del proyecto),
  [`docs/arquitectura.md`](arquitectura.md) (enlaza a [`docs/diagramas/README.md`](diagramas/README.md)), [`README.md`](../README.md),
  [`TestingLog.md`](../TestingLog.md), `.gitignore`.
- **Commits**: `6119b6e`, `a465d56`. Sin cierre propio de [`ResumenDelDia.md`](../ResumenDelDia.md) en
  esa PC — reconstruido el 2026-09-29 en [`resumenes/2026-09-27.md`](../resumenes/2026-09-27.md) a partir de
  los commits.
- **Pendiente real para la próxima sesión**: verificar contra el código la
  afirmación de [`Escalabilidad.md`](../Escalabilidad.md) que el usuario puso en duda. Resto de
  pendientes de cierres anteriores sigue abierto.

### Cierre de la sesión 2026-09-29 [CONTEXTO PARA LA SIGUIENTE]

- **Rotación de resúmenes** al abrir la sesión: `git pull --ff-only` trajo los
  2 commits del 2026-09-27 (diagramas); [`resumenes/2026-09-27.md`](../resumenes/2026-09-27.md) reconstruido
  desde esos commits + entrada en [`HistorialResumenes.md`](../HistorialResumenes.md) + tarea/cierre en
  este archivo, ya que esa sesión (hecha en otra PC) no había dejado su propio
  [`ResumenDelDia.md`](../ResumenDelDia.md).
- **Sesión del proxy — falso positivo real corregido**: el usuario reportó
  "a veces la sesión se cierra"; en `logs/winsw.err.log` de esa misma mañana
  apareció un caso real (renovada → timeout puntual de WinForce en `/health`
  → marcada "MUERTA" con una sola respuesta fallida → tras reinicio, la misma
  cookie resultó seguir viva). `_confirmar_muerte()` (NUEVO en
  `validator_app/proxy/server.py`) reintenta antes de declarar muerte;
  `logs/sesion_eventos.jsonl` (NUEVO) registra cada renovación/muerte con
  causa, origen y edad de la cookie (sobrevive a reinicios, antes todo vivía
  en memoria). 11 tests nuevos, 235 en total. Commits `3c3d4c1`, `dc7f4ea`.
- **GUI — Enter valida + textos más claros**: `<Return>`/`<KP_Enter>`
  disparan la misma validación que el botón VALIDAR (con guard contra doble
  disparo); el resultado del score pasa de `"MUY ALTO — VALIDO"` a
  `"riesgo: MUY ALTO — puntaje obtenido"` (ese booleano solo indica que
  WinForce devolvió un número, no que el cliente esté aprobado). Verificado
  con una `App()` real. 238 tests. Commit `c30f783`.
- **Fix real del auto-actualizador**: al aplicar una actualización la app
  nunca se cerraba, el `.bat` esperaba un timeout fijo de 2s y hacía `move`
  sin comprobar el resultado — el `.exe` seguía bloqueado, el move fallaba en
  silencio, y el `start` de después relanzaba la **versión vieja** (de ahí la
  segunda ventana y el diálogo de "Configurar Proxy" roto con dos procesos
  vivos). Ahora el `.bat` espera activamente a que el PID del proceso actual
  desaparezca y reintenta el `move` con chequeo de `errorlevel`; la GUI se
  cierra sola con una barra de progreso mientras corre. El diálogo de
  actualización deja de mostrar los checksums SHA-256 crudos (confundían al
  usuario, los tomó por commits). Release `v2026.09.29.1`. 238 tests.
  Commit `71337be`.
- **Fix real del score de RUC** (bug reportado en el primer uso real con un
  RUC): `HTTP 502 "Por favor, corregir los campos faltantes"`. Se descartó
  con datos la hipótesis de que RUC necesitara coordenadas (falló igual con
  y sin ellas) — el guard que se había puesto en la GUI se revirtió por
  afirmar una causa falsa. La causa real se encontró comparando, campo por
  campo, una captura real de `tools/captura.py` (score de RUC exitoso desde
  la propia WinForce, 575/ALTO) contra el payload del código: `data[tipo_doc]`
  usa el **Catálogo 06 de SUNAT** (6 para RUC, no el 3 de la tabla interna de
  la app) y el campo de longitud se llama **`logintud`** en WinForce (typo
  real de ellos). Verificado en vivo, dos veces, contra el proxy real: mismo
  puntaje exacto que la captura del navegador. Release `v2026.09.29.2`.
  240 tests. Commit `9395033`.
- **Ícono nuevo de la extensión de Chrome**: pedido explícito — reemplaza el
  cuadrado verde con la flecha "mal hecha" por un recuadro naranja con
  bordes redondeados y la letra "W" (de Win) en blanco, siguiendo el mismo
  patrón de esquinas redondeadas + supersampling que ya usan los iconos de
  agente/owner. Extensión reconstruida (`.extension_build`/`.crx`) con el
  ícono nuevo. Commit `136d225`.
- **Etapa D completada en producción** (ver tarea 41): todas las máquinas de
  la oficina, sin incidencias, cuenta de WinForce de producción separada de
  la de desarrollo — esto además confirma la hipótesis `tipo_doc=4` de CE
  (probado junto con RUC) y recontextualiza la hipótesis de "dos logins en
  paralelo" (ya no aplica al escenario dev/prod compartiendo cuenta).
- **Documentación sincronizada** con todo lo de arriba: [`Roadmap.md`](../Roadmap.md)
  (Etapa D→completada, Etapa E→ya no bloqueada, investigaciones abiertas
  actualizadas), [`PlanesAprobados.md`](../PlanesAprobados.md) (mismo criterio + cola activa),
  [`TestingLog.md`](../TestingLog.md), [`ResumenDelDia.md`](../ResumenDelDia.md).
- **Diferido explícitamente por el usuario, no urgente**: la duda de
  [`Escalabilidad.md`](../Escalabilidad.md) (2026-09-27) se revisa otro día; la decisión de
  `actualizar_score_cliente`/`newsearch.php` y el backlog v1.1 se hablan en
  la próxima sesión.
- **Pendiente real para la próxima sesión**: monitorear la primera semana de
  producción (sesión del proxy, RUC/CE); escribir el runbook de la Etapa E
  en cuanto el usuario comparta el detalle operativo real; Fase 5 (barrido
  de documentación) sigue siendo la última tarea del plan grande.

### Cierre de la sesión 2026-09-30 [CONTEXTO PARA LA SIGUIENTE]

- **Rotación** de [`ResumenDelDia.md`](../ResumenDelDia.md) (2026-09-29 → [`resumenes/2026-09-29.md`](../resumenes/2026-09-29.md) +
  entrada en [`HistorialResumenes.md`](../HistorialResumenes.md)).
- **Ventana del agente** (tarea 42): logo, botones de borrador, tabla comercial
  de scores con rango copiable y leyenda; ventana de 700 a 440 px de alto. Dos
  rondas de revisión del `.exe` con el usuario (logo equivocado, posición, icono).
- **Decisión**: el riesgo mostrado sale solo de la tabla de la empresa, no del
  `NivelRiesgo` de WinForce.
- **Tests**: 240 → **264**, ruff limpio. Release `v2026.09.30` (agente reconstruido;
  el `.exe` del owner se reutilizó, no cambió).
- **Pendiente**: el mismo de los cierres anteriores (monitoreo de producción,
  runbook de la Etapa E, Fase 5, duda de [`Escalabilidad.md`](../Escalabilidad.md), `actualizar_score_cliente`).

### Cierre de la sesión 2026-10-02 [CONTEXTO PARA LA SIGUIENTE — PC oficina en Windows 11]

- **Repo**: estos cambios viven **solo** en `sys-connectsolutionsjs/W11-JSConnect-Win-Coverage`
  (remoto `w11`); el repo original no recibió nada. Código en el commit `5cb8768`;
  la documentación va en el commit siguiente.
- **Qué pasó**: se instaló la PC oficina con **Windows 11 Pro 25H2** (owner + proxy) y
  se encontraron 6 problemas reales:
  1. red **Pública** con una regla de firewall `Domain,Private`;
  2. **`wmic` eliminado**, del que dependía la huella;
  3. `eventcreate` rechaza el origen de `New-EventLog`, así que **el popup nunca salía**;
  4. `rotate_creds` sin elevar daba `PermissionError` en `config.yaml`;
  5. ventanas de **Windows Terminal** por no usar `CREATE_NO_WINDOW`;
  6. tokens que quedaban en el historial **Win+V**.

  Además había bugs del `.bat` (puerto, health check, ACL por nombre) y la
  extensión no daba ninguna señal al hacer clic. **Detalle completo en
  `actualizacion-windows-11/`.**
- **Agentes**: siguen en Windows 10 con el Release `v2026.09.30`; no necesitan
  cambios, porque ni la API del proxy ni la huella en Windows 10 cambiaron.
- **Smart App Control** (Windows 11) bloquea los `.exe` sin firma. En la PC oficina
  el agente corre desde el código con un lanzador local.
- **Tests**: 264 → **287**, ruff limpio. Instalador re-ejecutado completo en la PC real.
- **Release `v2026.10.02-w11`** publicado en el repo W11 (tag → `4fe66d3`, agente +
  owner). `build.ps1` ganó `-RepoName` (por defecto el repo original): los `.exe` de
  W11 se compilan con `-RepoName "W11-JSConnect-Win-Coverage"`; sin eso su
  actualizador ofrecería "volver" a `v2026.09.30`. Verificado contra GitHub que no
  ofrece una actualización falsa. `gh` 2.102 instalado y con sesión iniciada.
- **Pendiente**:
  - revisar la adaptación con calma;
  - **la sesión de WinForce muere unos 10 min después de cada renovación** (sin investigar);
  - probar un agente con Windows 10 real;
  - decidir si el repo W11 reemplaza al original o si conviven (hoy hay dos canales de actualización);
  - la firma de código.

### Cierre de la sesión 2026-10-07 [CONTEXTO PARA LA SIGUIENTE — repos unificados, huella estable]

- **Un solo repo**: `W11-JSConnect-Win-Coverage` se unió a este repo por fast-forward
  (los 4 commits `5cb8768`, `a40a0d5`, `4fe66d3`, `84aa745` + tag `v2026.10.02-w11`).
  Este repo es el único oficial para Windows 10 y 11; el repo W11 se archiva (el
  usuario lo pondrá privado más adelante). `build.ps1 -RepoName` queda solo para forks.
- **Por qué fallaba un owner W11 con agentes W10**: la regla de firewall solo cubría
  `Domain,Private` y Windows 11 deja la red en Pública (agentes con timeout). La regla
  `-Profile Any` limitada a la LAN (del repo W11) lo resuelve sin tocar la red.
- **Huella estable** (`fingerprint.py`): `obtener_huella()` = MachineGuid + CPU del
  registro; sin `wmic`, PowerShell, MAC ni volumen. La antigua (`huellas_legacy()`) se
  acepta durante la **transición**: el agente arranca "activado (reactivar cuando
  puedas)" y muestra la huella nueva. `activacion_vigente()` ahora devuelve
  `"vigente"` / `"transicion"` / `None`. **Hay que reactivar los agentes con la huella
  nueva** (hoy 25: 18 + 7; a futuro 41).
- **Red del owner** (`install_service.bat`): si la red es Pública y el PC no está en
  dominio, OFRECE pasarla a Privada (`choice`, por defecto NO, 60 s); avisa si el perfil
  Público bloquea todo lo entrante. Nunca la cambia sin preguntar.
- **Etapa E (runbook) completada**: [`docs/proxy-deploy.md`](proxy-deploy.md) → "Instalación con pendrive"
  (Python 3.14.7 para todos los usuarios, repo copiado a `C:\jsconnect`, `.exe` del
  Release, `private_key.pem` protegida, agentes con `.exe` + URL + token). Falta probarlo
  de punta a punta en una PC limpia. [`Roadmap.md`](../Roadmap.md) puesto al día (estaba en 2026-09-30).
- **Release `v2026.10.07`** (tag → `57a42bc`, agente + owner). El repo W11 recibió el mismo
  código, un aviso en su README y un release puente `v2026.10.07`; quedó **archivado**
  (público). Pasarlo a privado solo cuando los `.exe` del canal W11 ya se hayan actualizado.
- **Punto 6 (sesión de WinForce)**: el "tope de 9.5 h" es **una medición no concluyente**
  (hipótesis del dueño: login ajeno con la misma cuenta). Solo docs; protocolo en
  [`docs/rotacion-credenciales.md`](rotacion-credenciales.md) → "Cómo investigar una muerte de sesión".
- **Fase 5 completada** (barrido de docs; 13 de 19 hallazgos ya estaban resueltos) y 3 bugs de
  la ventana del agente arreglados (URL sin `http://`, error real en "Probar conexión",
  `None` del keyring). Dato: `/admin/*` es solo loopback, así que no hay renovación ni
  discovery remoto por VPN (`ProxyClient.from_discovery()` no puede funcionar; sin tocar).
- **La consola owner busca actualizaciones** (botón + aviso al abrir; compara SHA-256, ver
  "Versionado y actualizaciones"). `build-owner.ps1` graba `version.py`.
- **[`AGENTS.md`](../AGENTS.md) dividido**: el historial pasó a `docs/historial-agents.md`; aquí solo el último
  cierre (convención en "Reglas de trabajo").
- **Release `v2026.10.07.1`** (tag → `154ba5e`, agente + owner), verificado contra GitHub.
  Tests 287 → **318**, ruff limpio.
- **Pendiente**:
  - reactivar los agentes. **NO borrar `huellas_legacy()`** hasta que el usuario lo pida
    expresamente (ver la REGLA en "Versionado y actualizaciones");
  - **reemplazar a mano el `.exe` del owner instalado** (`v2026.10.07`, sin actualizador) por el
    de `v2026.10.07.1`;
  - probar un agente W10 real contra el owner W11 y revisar en el owner
    `Get-NetConnectionProfile`;
  - siguiente mejora acordada: que el agente lea la URL y el token de un archivo del pendrive;
  - los de siempre: observar las muertes de sesión, firma de código (Smart App Control),
    monitoreo de producción y probar el pendrive en una PC limpia.

### Cierre de la sesión 2026-10-09 [CONTEXTO PARA LA SIGUIENTE — mapa de cobertura y reglas de venta, sin Release]

- **Para qué**: cada score gasta una consulta de Equifax (riesgo de desactivar la cuenta si no se
  convierte en venta) y "sin cobertura" perdía ventas que se resuelven trayendo un cable del vecino.
  Se pidió un mapa y decidir la zona **antes** del score.
- **Reglas del usuario**: bloqueada/fraude → no se vende ni se consulta; **Preferente 2** → score ≥ 401;
  resto ≥ 201; sin cobertura con cobertura a ≤ **300 m** → "extensible" (sin cruzar avenidas grandes
  de doble vía; hoy lo juzga el asesor mirando el mapa). Si WinForce dice NO **nunca** es "vender"
  (hallazgo con datos reales: la copia de junio de los polígonos cubría un punto donde WinForce dijo NO).
- **De dónde salen los datos**: el mapa de WinForce son tiles PNG de Equifax (sin geometría). Los
  polígonos (cobertura 3.361, fraude 28, Preferente 2 129, bloqueados 9, Zona F 27) salen de una app
  web de terceros que los sirve sin login; se **embebieron en el .exe** porque el tercero puede
  desaparecer. **Repo público**: `datos_capas/` y `validator_app/data/*.json.gz` están en `.gitignore`
  (guarda: `tests/test_build_ps1.py`) y la URL del mapa de reglas (`capas_kml_url`) vive solo en el
  `config.yaml` del proxy (vacía por defecto en el código; casi se queda en `config.py`).
- **Hecho** (commits `3942e2d` y `89a6d03`, subidos a `main`): `core/geo.py` (KML/KMZ/`zonas.txt`,
  `decidir_venta`, estados `BLOQUEADA`/`VENDER`/`EXTENSIBLE`/`SIN_COBERTURA`/`SIN_CONFIRMAR`),
  `core/capas_local.py` (`CapasCargadas`: lo local queda listo al instante, el proxy solo actualiza),
  proxy `capas.py` + `GET /api/capas` + `ProxyClient.obtener_capas()`, `tools/preparar_capas.py`,
  página **Mapa** (`gui/map_page.py`, `tkintermapview`) y `gui/zonas.py`, compuerta del score también
  en la pantalla principal, ventana de **una sola medida** (1120x700) + **pantalla completa** (F11/Esc),
  `build.ps1` que embebe las capas.
- **Decisiones del usuario**: solo la cobertura en vivo depende de WinForce (si falla se avisa "no se
  pudo obtener la información de cobertura, pero del resto sí" y se dan las condiciones de la zona);
  las casillas de capas son **solo visuales** (la decisión usa siempre todas); Zona F, Fraude y
  Bloqueados se dibujan **completas** al marcarlas, sin mover la vista; fraude dentro bloquea, cercano avisa.
- **Hallazgos**: **Zona F = copia de Fraude** (27 de sus 28 polígonos son idénticos; significado
  pendiente, el usuario se lo enseñará a su jefe). Bug de la prueba de humo: la carga de capas esperaba
  al proxy y con el proxy caído una decisión podía tomarse **sin capas** (corregido, con test).
  Una captura de pantalla por región incluyó otra ventana del usuario (borrada de inmediato); desde
  entonces solo `PrintWindow`. `terminate()` de un `.exe` onefile puede dejar vivo al hijo.
- **Estado**: tests 318 → **421**, `ruff` limpio. **Sin Release** (el usuario lo publica otro día).
  El `.exe` de `dist\` se compiló antes de sacar la URL de `config.py` y con `HEAD` = `aae580d`:
  **recompilar desde `main`** antes de publicar. Los HAR de la captura de red se borraron.
- **Pendiente**:
  - Release del agente (recompilar, `publish-release.ps1`); `capas_kml_url` en el `config.yaml` del
    proxy (opcional); probar el mapa con asesores;
  - qué hacer con "Zona F"; detección automática de "no cruzar avenida de doble vía" (vías OSM);
    dibujar los huecos de los polígonos (243; las reglas sí los respetan);
  - los de siempre: reactivar los agentes (**NO borrar `huellas_legacy()`**), reemplazar a mano el
    `.exe` del owner, probar un agente W10 contra el owner W11, el archivo del pendrive con URL+token,
    firma de código, observar las muertes de sesión y probar el pendrive en una PC limpia.

### Cierre de la sesión 2026-10-13 [CONTEXTO PARA LA SIGUIENTE — dirección Geofinder, ficha copiable, mapa solo Perú, Release v2026.10.13]

- **Para qué**: el asesor necesita la **dirección** de las coordenadas y los **datos del documento**
  para copiarlos a WinForce sin reescribir, y el mapa no debía cargar el mundo entero.
- **Hecho** (commits `2247945`, `5809c72`, `43dd799`, `9ac9fbe`, `ae07541`, en `main`):
  - **Dirección**: Geofinder (API de Equifax que usa WinForce) vía el proxy: `proxy/geofinder.py`
    (token OAuth `client_credentials` cacheado ~24 min; flujo del navegador: `coordinates-ref` con
    el punto tal cual → punto ajustado → `coordinates`), `GET /api/direccion`, `geofinder_basic`
    **solo** en el `config.yaml` del proxy y `/health.geofinder`. Respaldo OpenStreetMap
    (`core/direccion.py`) con **banner rojo** "DIRECCIÓN APROXIMADA… NO es la de WinForce" y el motivo.
    `DIRECCIÓN DETALLADA` sale como Geofinder: `DETALLE (DISTRITO, PROVINCIA, DEPARTAMENTO)`.
  - **Ficha copiable** (`gui/ficha.py`) en Cobertura/Score y Mapa: dato por dato y **Copiar todo**:
    APELLIDOS Y NOMBRES, DOCUMENTO DE IDENTIDAD, NACIONALIDAD Y FECHA DE NACIMIENTO, SCORE (rango),
    DIRECCIÓN DETALLADA, DEPARTAMENTO, PROVINCIA, DISTRITO. Datos de la persona del reporte
    (`persona`, módulos 602/877) como campo opcional de proxy y cliente. El score del Mapa ya se copia.
  - **Mapa solo Perú** (`gui/limites_mapa.py`: zoom mínimo 5 + borde por bbox) y **barra de
    desplazamiento fija** en el panel lateral (sin saltos al perder el foco).
  - **Zona F retirada** (era copia de Fraude; `capas_de_json` la ignora en datos viejos).
  - **Actualizar el proxy sin reinstalar**: `tools/empaquetar_actualizacion_proxy.ps1` (solo código,
    sin secretos) + [`docs/proxy-deploy.md`](proxy-deploy.md).
- **Verificado en vivo** (proxy de la oficina, DNI de prueba): dirección idéntica a WinForce para
  `-12.02894226054663, -77.0938731550291`; orden del paréntesis confirmado con un punto de Lima;
  score + `persona` + Copiar todo con el formato pedido.
- **Hallazgos**: el proxy de la oficina era anterior al 2026-10-09 (404 en `/api/direccion` y
  `/api/capas`): el agente cayó a OpenStreetMap, que devuelve el objeto OSM más cercano ("Mercado 3
  de enero, 4298") y no la dirección de Equifax. El reporte **no trae lugar de nacimiento**; `Nombres`
  llega como nombre completo (APELLIDOS NOMBRES) y en personas con RUC 10 `RazonSocial` repite ese
  nombre. Un "nombre de otro DNI" fue un DNI mal digitado. `captura.py` oculta `Authorization`: la
  credencial de Geofinder se saca a mano con F12.
- **Decisiones del usuario**: respaldo OSM visible y copiable pero con alerta roja; solo documento →
  dirección en blanco; lugar de nacimiento reemplazado por nacionalidad; apellidos primero.
- **Estado**: tests 421 → **494**, `ruff` limpio. **Release `v2026.10.13` PUBLICADO**
  (2026-10-13, agente + consola owner, tag en `5abb5d2`, SHA-256 verificados contra las notas). El proxy de la oficina ya corre
  Geofinder, pero con un `core/api.py` anterior al fix de nombres (funciona igual con el agente nuevo).
- **Pendiente**:
  - recopiar `proxy-update\` a la PC owner cuando convenga (fix de nombres en `core/api.py`);
  - `capas_kml_url` en el `config.yaml` del proxy (opcional); probar el mapa con asesores;
  - detección automática de "no cruzar avenida de doble vía" (vías OSM) y dibujar los huecos;
  - los de siempre: reactivar los agentes (**NO borrar `huellas_legacy()`**), reemplazar a mano el
    `.exe` del owner si sigue en `v2026.10.07`, probar un agente W10 contra el owner W11, el archivo
    del pendrive con URL+token, firma de código, observar las muertes de sesión y probar el pendrive
    en una PC limpia.

### Cierre de la sesión 2026-10-21 → 2026-10-23 [CONTEXTO PARA LA SIGUIENTE — mapa sin fondo arreglado (v2026.10.23), SSO en vez de 2FA, log de sesiones, My Maps propio, docs enlazadas]

- **Hecho** (commits `f5437fb`, `bc032e8`, `c1ae3f1`, `9a4cec9`, en `main`):
  - **Mapa sin fondo**: OpenStreetMap bloquea el User-Agent fijo `TkinterMapView` de
    `tkintermapview` (responde 200 + `x-blocked` + imagen "Access blocked"). `gui/tiles.py` envuelve
    el `requests` de `tkintermapview.map_widget` para usar `core/direccion.py::USER_AGENT`;
    `map_page.al_mostrar()` lo aplica. **Release `v2026.10.23` publicado** (tag en `bc032e8`): el
    `.exe` se probó abierto (Lima con calles y capas), SHA-256 verificados, un agente en
    `v2026.10.13` lo detecta; el owner es el mismo archivo de `v2026.10.13`.
  - **2FA → SSO de Microsoft (Entra ID)**: el usuario confirmó que el login solo pide correo y
    contraseña. Corregido en docs vivas, README (es/en) y textos del código; los históricos llevan
    nota de corrección; `ERR_LOGIN_2FA` conserva el nombre. El autologin pasa a ser viable.
  - **Log de sesiones** (`logs/sesion_eventos.jsonl`, 2026-09-29 → 2026-10-21): 49 muertes, todas
    de lunes a viernes entre 9 y 17 h; sesiones de ~15 h por la noche y ~66-69 h el fin de semana.
    **No hay tope de 9.5 h**: mueren por otro login con la misma cuenta. La jefatura aprobó una
    **cuenta dedicada**.
  - **My Maps propio** (Preferente 2 + Códigos bloqueados): el KML de origen (138 polígonos) se
    separó por capa en `datos_capas/` y el usuario lo importó; su KML público es idéntico y
    `proxy/capas.py` lo interpreta. La URL va solo al `config.yaml` del proxy.
  - **Docs enlazadas**: 373 referencias pasaron a enlaces relativos (GitHub + grafo de Obsidian);
    mapa de conocimiento completo; `.obsidian/` ignorado; `tests/test_enlaces_docs.py`.
- **Decisiones**: no se implementa el escaneo masivo de Lima (permiso de WinForce; riesgo de perder
  la cuenta dedicada); solo la capa de cobertura se puede contrastar con WinForce → "cobertura
  observada"; autologin solo si la cuenta dedicada no basta; proxy a una mini PC 24/7.
- **Estado**: tests 494 → **500**, `ruff` limpio.
- **Siguiente paso**: `capas_kml_url` + recopiar `proxy-update\` en el proxy; cuenta dedicada y
  medir (7c); que los asesores actualicen a `v2026.10.23`; luego mini PC (7d) y cobertura
  observada (7e).

### Cierre de la sesión 2026-10-27 [CONTEXTO PARA LA SIGUIENTE — plan Proxy 24/7 aprobado (autologin desatendido + Tailscale), migración a la PC owner]

- **Hecho** (sin código; solo docs, sin commit al cerrar):
  - **Migración a la PC owner**: un clon no trae capas, URL de My Maps ni llaves, porque son
    gitignored y el repo es público. Archivos a llevar a mano:
    - `validator_app\data\capas.json.gz`, para que `build.ps1` las meta en el `.exe`;
    - `datos_capas\` (opcional);
    - `generator\private_key.pem`;
    - `validator_app\proxy\config.yaml`, copiado como admin por su ACL.
    
    `extension.pem` no hace falta. Variable de My Maps: `capas_kml_url`. El usuario reportó que ya
    copió todo.
  - **`proxy-update/`**: es el paquete temporal de `tools/empaquetar_actualizacion_proxy.ps1`
    (solo código, para una PC sin git). Con un clon basta `git pull` + `Restart-Service JSWinProxy`.
  - **Con la cuenta dedicada la sesión sigue muriendo** a horas aleatorias (reporte del usuario):
    se cumple la condición de 7c para hacer el autologin.
  - **Plan aprobado "Proxy 24/7: autologin desatendido + Tailscale"**, completo en
    [`PlanesAprobados.md`](../PlanesAprobados.md). Piezas:
    - `proxy/autologin.py`: Playwright headless con perfil propio `.browser_profile_servicio/`;
    - `POST /local/credenciales` + `rotate_creds --guardar-login` (keyring del servicio);
    - relogin desde `_marcar_sesion_muerta()` en un hilo único;
    - `FrenoAutologin` (espera entre intentos, tope por hora, pausa por muerte rápida);
    - `PLAYWRIGHT_BROWSERS_PATH` para SYSTEM;
    - runbook de Tailscale.
- **Decisiones**:
  - credencial en el keyring del servicio, nunca en `config.yaml`;
  - no extraer `win-azure-oauth2-cookie`, porque el perfil persistente ya intenta el SSO silencioso;
  - no exponer el proxy a Internet: Tailscale, `allowed_networks` ya permite `100.64.0.0/10`;
  - se desarrolla en la PC de desarrollo haciendo de owner; después se desinstala el servicio y se
    copia el proyecto al host definitivo, y ahí el keyring se vuelve a cargar.
- **Estado**: **500** tests pasando, `ruff` limpio (sin cambios de código).
- **Siguiente paso**: implementar el plan Proxy 24/7 en TDD, empezando por `FrenoAutologin` y
  `autologin.py` (pasos 1-4), luego Playwright bajo SYSTEM (5), la verificación en vivo y Tailscale (6).

### Cierre de la sesión 2026-10-28 [CONTEXTO PARA LA SIGUIENTE — autologin desatendido implementado (sin verificar en vivo), credencial y frenado desde la consola owner, botón de la extensión arreglado]

- **Hecho** (commit `0231cc2` en `main`, sin push; TDD 500 → 637 tests):
  - **Autologin desatendido** (`validator_app/proxy/autologin.py`, nuevo):
    - `login_automatico()`: Chromium headless con perfil `.browser_profile_servicio/`; primero el SSO
      silencioso; cada dato una sola vez; acepta KMSI; `CredencialInvalidaError` sin reintento; captura
      `logs/autologin_fallo.png` si se agota el tiempo;
    - CLI `--probar` (ventana visible, perfil temporal, no guarda nada);
    - `FrenoAutologin` con perfiles (Recomendado 0-1-2-3 min y luego cada 5, Rápido, Demasiado rápido,
      Lento óptimo, Lento, Demasiado lento, Personalizado) y las reglas del owner: 2.º de 1 a 5; 3.º
      desde el 2.º hasta 10; 4.º desde el 3.º hasta 15; fijo de 1 a 20 min;
    - la pausa por "otra persona usa la cuenta" es el intervalo fijo; el tope por hora sale del frenado.
  - **`server.py`**:
    - credencial en el keyring del servicio (`credentials_login`), `POST /local/credenciales` y
      `POST /local/freno` (admin key + loopback);
    - relogin en un hilo único desde `_marcar_sesion_muerta()` y desde el keepalive (también sin sesión);
    - aviso al owner solo si falla, se pausa o la credencial es inválida;
    - frenado persistido en `autologin_freno.json` (gitignored);
    - bloque `autologin` en `/health` y `/admin/status`.
  - **Consola owner**: sección "Autologin de WinForce" (estado, **Configurar...** y **Frenado...**; UAC solo
    para leer la admin key, la contraseña sale del proceso sin elevar). El botón "Instalar extensión"
    muestra la ruta solo si existe y si no ofrece "Preparar carpeta" (subcomando elevado
    `--preparar-extension`). `.exe` regenerado (`dist\`, SHA-256 `6212739…96C81`, sin Release).
  - **Instalador**:
    - Chromium compartido en `validator_app\proxy\.ms-playwright` (variable en `winsw.xml` y fijada
      por el código para el owner);
    - `.extension_build` se crea siempre;
    - pregunta `[AUTOLOGIN]` al final.
  - `rotate_creds --guardar-login` para técnicos. Docs: `docs/rotacion-credenciales.md` (autologin,
    frenado), `docs/escalabilidad-remota.md` (Tailscale), `docs/proxy-deploy.md`, README, README_PROXY.
- **Bug encontrado y corregido**: `_instalar_extension.main()` solo creaba `.extension_build` con Chrome
  y devolvía 0 aunque fallara → el instalador marcaba "política registrada" y la consola mostraba una
  carpeta inexistente.
- **Decisiones**:
  - credencial en el keyring del servicio, nunca en `config.yaml`;
  - no se configura desde la extensión, porque no puede presentar la admin key;
  - no hay opción de 30 s: el frenado actúa solo cuando el relogin *falla*; la pelea con otra persona
    la limita la pausa, y reloguear cada pocos segundos arriesga la cuenta;
  - no se extrae `win-azure-oauth2-cookie`;
  - el proxy no se expone a Internet: se usa Tailscale.
- **Incidentes** (sin daño, ver [`TestingLog.md`](../TestingLog.md)):
  - un `git stash` para comparar el alto de la ventana, restaurado al momento;
  - una corrida de la suite colgada por un test que abría la ventana real;
  - una `.extension_build` real creada por un test con el código viejo, borrada.
- **Estado**: **637** tests pasando, `ruff` limpio. **Sin verificar en vivo** contra Microsoft ni con
  Playwright corriendo como LocalSystem.
- **Siguiente paso**: tarea 7f (verificación en vivo en esta PC), luego la migración al host (7d) y
  Tailscale. Revisar el alto de la consola (7g).

### Cierre de la sesión 2026-10-30 [CONTEXTO PARA LA SIGUIENTE (martes 2026-11-03) — autologin verificado en vivo; falta probar la consulta que espera al autologin]

- **Hecho** (TDD 637 → 683 tests, `ruff` limpio; commit de esta sesión en `main`, **sin push ni Release**):
  - **Autologin funcionando en vivo** como LocalSystem: Chromium normal (WinForce da HTTP 410 a headless),
    formulario de WinForce → puerta "Iniciar con Microsoft" → correo/contraseña (el `passwd` oculto
    `.moveOffScreen` confundía la pantalla) → KMSI → `auth_app.php`. Primer login real 16:11:54.
  - **Pruebas de muerte** (owner entra en otra PC): 19:00 y 19:40 renovó en 12 s y 6 s por **SSO silencioso**
    (sin escribir la contraseña); 20:02 en 12 s. → **No guardar el token `win-azure-oauth2`**: basta el perfil.
  - Imagen por cada fallo (`logs/autologin_fallos/`) y traza por pasos (`logs/autologin_pasos/`).
  - **La consulta espera al autologin** (`_consultar()` en `server.py`): hasta `autologin_espera_consulta_s`
    (15 s; razonable 10-22; 0 = no esperar) y se repite una vez; 503 inmediato si hay pausa, frenado o no
    hay credencial. Una "respuesta inesperada" (página de login HTML) se comprueba como posible muerte.
    Mide `deteccion / autologin / consulta / total` en `consulta_reintentada` / `consulta_sin_sesion`.
  - `api_cobertura`/`api_score` pasan a `def` (antes congelaban todo el proxy mientras esperaban; ahora
    hasta 40 consultas a la vez). Los 502 dejan su detalle en `winsw.err.log`.
  - `config.yaml`: una clave vacía usa el valor por defecto (una vacía tumbó el servicio de 19:41 a 19:50 →
    `WinError 10061` en los agentes).
  - Instalador: paso `[ENERGIA]` (sin suspensión ni hibernación con corriente; "ya estaba" si ya era así).
    La PC se suspendía cada pocos minutos y congelaba el proxy. En esta PC ya se aplicó a mano.
  - Capas: el owner puso el enlace de descarga KML; `/api/capas` 200.
- **Sin probar en vivo**: la espera + reintento con la consulta del asesor descubriendo la muerte (las
  pruebas de 19:40 y 20:00 corrieron antes de cargar cada arreglo) y la concurrencia real (sesión
  `requests` compartida entre hilos; si da errores con carga, limitar consultas simultáneas).
- **Siguiente paso (martes 2026-11-03)**:
  1. "Reiniciar servicio" (el servicio corre el código del repo).
  2. Prueba de muerte **sin abrir `/health` ni la consola antes**: entrar con la cuenta en otra PC y
     consultar desde un agente. Esperado: el asesor recibe la cobertura y `logs/sesion_eventos.jsonl` muestra
     `muerta` → `renovada` (autologin) → `consulta_reintentada` con las cuatro fases.
  3. Con 2-3 muertes medidas, decidir recortes (confirmación de 3 s → 1 s, no revalidar la misma cookie).
  4. Observar un día laboral; regenerar `JSConnect-Win-Owner.exe` (consola cerrada); luego la mini PC (7d).

### Cierre de la sesión 2026-11-03 [CONTEXTO PARA LA SIGUIENTE — consulta que espera al autologin verificada, resultado en tarjetas, fraude informativo, Release v2026.11.03]

- **Hecho** (TDD 683 → 704 tests, `ruff` limpio; commits `c1e2e05`, `1b98a80` y docs, **con push**):
  - **Bitácora de sesiones** (lun 11-02 y mar 11-03): en horario de oficina la sesión muere cada 5-15 min
    (lunes 21 muertes, ~70 min caída casi toda por pausas del freno); noches y finde, 0. **El owner confirma
    que otra persona usa la cuenta del proxy** (ping-pong). La extensión de Chrome pide `/health` cada 5 min
    y descubre casi todas las muertes; se deja así.
  - **Verificado en vivo** que la consulta del asesor espera al autologin y se repite: 16:19, detección 3.5 s,
    autologin 7.8 s, consulta 0.4 s, total 11.7 s. Tres muertes provocadas en 6 min activaron la pausa del
    freno (lo diseñado): **las pruebas se espacian más de 10 min**.
  - **Recorte**: `SESSION_CONFIRM_DELAY_SECONDS` 3 → 1 s (`proxy/server.py`). "No revalidar la misma cookie"
    descartado (ahorraba ~0.3 s).
  - **Resultado en tarjetas** (los asesores decían "mucho texto"): Cobertura · Zona · Score, con frases elegidas
    por el owner (`gui/zonas.py::tarjeta_*`). Debajo, una línea de aviso y **Ver detalle**, con el error exacto y
    "Copiar para WhatsApp". El widget está en `gui/tarjetas.py`.
    - En el Mapa, Cobertura y Zona van lado a lado (títulos a 10 pt) y Score debajo.
    - El contenido va centrado de arriba abajo.
    - Un error del score ya no tumba el resultado.
  - **Regla de negocio nueva**: el **fraude solo informa** (`Decision.en_fraude` / `fraude_m`); solo
    `CODIGOS BLOQUEADOS` bloquea. Actualizado en README (es/en), arquitectura y anotaciones.
  - **Release `v2026.11.03`** (tag en `1b98a80`): agente + consola owner regenerada, con los checksums leídos
    bien por `extraer_checksum`.
- **Sin probar**: el proxy con la confirmación de 1 s (falta "Reiniciar servicio") y la concurrencia real con
  varios asesores durante una muerte.
- **Siguiente paso**:
  1. "Reiniciar servicio" y, en la próxima muerte, comprobar en `consulta_reintentada` que la detección baja a
     ~1.5 s.
  2. Owner: identificar a quien usa la cuenta del proxy (o darle otra) y medir un día laboral; lo esperado es
     ~0 muertes diurnas.
  3. Confirmar que los asesores se actualizan a `v2026.11.03` y opinan sobre las tarjetas.
  4. Luego la mini PC (7d) y Tailscale; alto de la consola owner (7g).

### Cierre de la sesión 2026-11-06 [CONTEXTO PARA LA SIGUIENTE — elegir la VPN para los asesores remotos (`vpn.md`), AGENTS.md recortado]

- **Hecho** (sin cambios de código; 704 tests en verde, `ruff` limpio; **sin commit**):
  - **VPN para remotos**: hoy hay más de 25 remotos con **PC personal** y se esperan 100-200 usuarios, con
    presupuesto US$0. El plan gratis de Tailscale ya no sirve (6 usuarios, no comercial) y los planes por
    usuario costarían US$300-1,600 al mes. Se escribió [`vpn.md`](../vpn.md) como base del Word de decisión:
    glosario, todas las alternativas, costos con 50 y 200 remotos, riesgos y fuentes.
  - **Preferencia del owner: NetBird propio en Oracle Cloud Always Free** (panel oficial, sin cobro por
    usuario). Condiciones: cuenta en Pay As You Go (la VM gratuita "inactiva" puede ser reclamada), alerta de
    presupuesto en US$1 y copias semanales fuera de Oracle. Plan B: un VPS de ~US$5 al mes. Alternativas
    documentadas: Headscale en Oracle y Cloudflare Tunnel (no se instala nada en la PC del asesor, pero el
    proxy queda en internet).
  - **Requisito para cualquier opción**: tokens del proxy **por asesor y revocables**, límite de consultas y
    registro (hoy hay un solo `proxy_token`). Queda como tarea 7i; no se implementó.
  - `docs/escalabilidad-remota.md`: nota de **desactualizado** (decía "Tailscale gratis ≤100").
  - `/doctor`: se sacó de AGENTS.md el árbol de Estructura y "Implementaciones futuras" pasó a
    [`Roadmap.md`](../Roadmap.md) (37,981 → ~28k caracteres). Modo de permisos por defecto del usuario: `plan`.
- **Sin probar / sin hacer**: nada del proxy se tocó; siguen abiertos los pasos del cierre 2026-11-03
  ("Reiniciar servicio" con la confirmación de 1 s, quién usa la cuenta del proxy, opinión sobre las tarjetas).
- **Siguiente paso**:
  1. El owner arma el Word desde `vpn.md` y elige (preguntas en su sección 12).
  2. Con la opción elegida: plan TDD de **tokens por asesor** (7i) y prueba piloto (PC del proxy + 2 remotos).
  3. Pendientes del 2026-11-03: "Reiniciar servicio" y medir la detección en `consulta_reintentada`; un día
     laboral sin el otro usuario de la cuenta; opinión de los asesores (7h).

### Cierre de la sesión 2026-11-20 [CONTEXTO PARA LA SIGUIENTE — el agente se actualiza al abrir (Release v2026.11.20); prototipo de interfaz web a medias en la rama `worktree-prototipo-web`]

- **Hecho en `main`** (TDD 704 → 754 tests, `ruff` limpio; commit `290d8bd` **con push**; `444972f` solo local):
  - **El agente se actualiza al abrir, como Steam** (`updater/check.py::chequeo_inicio`, `gui/main_window.py::_inicio`):
    antes de la activación busca la última versión y, si hay una, la instala sola; sin conexión avisa y deja entrar
    (decisión del owner). Pregunta primero al proxy y luego a GitHub (timeout 5 s); en desarrollo no hace nada.
  - **Proxy**: `GET /api/version` con caché de 10 min (`proxy/version_cache.py`, `ProxyClient.obtener_version`),
    para que 25+ agentes no agoten los 60 consultas/hora de GitHub. Una descarga del proxy fuera de los Releases
    de este repo se descarta.
  - **`updater/download.py` endurecido**: exige el checksum SHA-256 del Release (antes, sin hash se instalaba sin
    verificar) y lo compara sin distinguir mayúsculas (antes un hash en minúsculas fallaba siempre).
  - **Release `v2026.11.20`** (tag en `290d8bd`): agente nuevo (SHA-256 `22369FAA…EF9E8068`) y consola owner reutilizada
    (mismo hash que `v2026.11.03`, así no se reinstala en bucle).
  - **Skill `modern-web-guidance`** instalada por el owner (plugin del marketplace `googlechrome`) con la telemetría
    desactivada (`DISABLE_TELEMETRY=1` en `.claude/settings.json`, commit `444972f`).
- **Hecho en la rama `worktree-prototipo-web`** (commit `19a5fa3`, **sin push**; trabajo en pausa a pedido del owner):
  - Primer paso de un rediseño de la interfaz en HTML/CSS/JS (la app seguiría en Python y la ventana sería pywebview
    sobre WebView2): galería de 5 variantes para elegir antes de decidir (bento, panel dividido, pasos, compacta,
    tarjeta protagonista) en `validator_app/web/prototipos/`, con tokens, base y núcleo JS compartidos.
  - Los datos de ejemplo (todos ficticios) se comparan en los tests con `zonas.py`, `ficha.py` y `main_window.py`, y la
    lógica del núcleo JS se ejecuta con node y se compara con Python (score, coordenadas, tipo de documento, sesión).
  - Hallazgo: el `.exe` publicado de Data_Processor_Pro es CustomTkinter, no HTML; su HTML está en una versión Tauri que
    nunca se compiló. No hay empaquetado web previo que reutilizar.
- **Estado de las pruebas (auditoría del cierre)**: en la rama, `pytest` 869 pasan y **9 fallan** (todos de
  `tests/test_web_prototipos.py`: faltan `index.html`, `galeria.css` y `README.md` de la galería, más 2 fallas reales)
  y `ruff check .` da **17 errores** (`tests/test_web_nucleo_js.py`). En `main`: 754 en verde. **El cierre se hizo sobre
  ese estado por decisión del owner**; nada del prototipo se da por completado.
- **Sin probar**: la actualización obligatoria con un `.exe` real; ninguna de las 5 páginas del prototipo se ha abierto en
  un navegador (layout, contraste, transiciones de vista, `<details>` animado, copiado, diálogos).
- **Siguiente paso**:
  1. (Hecho 2026-12-09: la rama y `main` ya están en origin.)
  2. Actualizar el proxy (`/api/version`) y probar la actualización al abrir con un `.exe` real (tarea 12).
  3. Retomar el prototipo (tarea 13): crear los 3 archivos de la galería, dejar los tests y `ruff` en verde, revisar las
     5 variantes en un Chromium real con Playwright y elegir una (o una mezcla) con el owner.
  4. Pendientes de cierres anteriores: "Reiniciar servicio" (confirmación de 1 s), quién usa la cuenta del proxy,
     opinión de los asesores sobre las tarjetas (7h), elegir la VPN (7i).
