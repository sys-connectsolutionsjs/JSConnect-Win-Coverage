# PlanesAprobados.md — Planes de trabajo aprobados

Fecha de creación: 2026-08-18 · Proyecto: JSConnect-Win-Coverage

## Contexto
App de escritorio (Python/Tkinter) para un call center que valida COBERTURA
(coordenadas) y SCORE crediticio (DNI/RUC/CE) replicando la API interna de
appwinforce.win.pe (sin scrapear HTML). Repo:
https://github.com/sys-connectsolutionsjs/JSConnect-Win-Coverage

## Estado del proyecto (verificado 2026-08-26; addendum 2026-09-08)

**Addendum 2026-09-08**: del plan "Sesión WinForce robusta" — Fase 1 (limpiar
login muerto) COMPLETA y con la visibilidad de fallos añadida encima (`5506ed4`);
Fase 0 (medir vida de sesión) COMPLETA. **Investigación de keepalive CERRADA**
(reporte final de la corrida v3 recibido 2026-09-08): el keepalive de 15 min
funciona (37 pings VIVA hasta ≈ 9 h 16 m de edad de sesión) y **hubo una muerte
limpia a ≈ 9 h 31 m** (confirmada por `validar_cookie_sesion()`), que se interpretó
como un tope absoluto de ≈ 9.5 h. **[Corrección 2026-10-07]** es una sola medición (la
corrida arrancó el sábado 21:08 y murió ≈ 06:38 del domingo) y **no descarta que un
login ajeno con la misma cuenta invalidara la `PHPSESSID`**; ver [`anotaciones.md`](anotaciones.md).
Idle-timeout, anti-bot acumulativo y
"tope a 40 min" quedan **descartados**. **Fases 2A (keepalive) y 2.5 (renovación de
sesión) COMPLETADAS 2026-09-08** — el proxy mantiene la sesión viva y el owner la
renueva con **un clic en una extensión de su Chrome de siempre** (fallbacks:
ventana asistida `.lnk` / `--manual`). ~35 tests nuevos, 84 pasando, ruff limpio.
Pendiente: Fases 3–5.

- Fase 0 (captura de la API): COMPLETA.
- Fase 1 (núcleo core): COMPLETA — 35 tests, ruff limpio.
- Fase 1.5 (decisión de autenticación): **DECIDIDA — Opción B (Proxy Local)**.
- Fase 0 Documentación: COMPLETA — `docs/`, [`Escalabilidad.md`](Escalabilidad.md), [`anotaciones.md`](anotaciones.md), `resumenes/`.
- **Proxy Local (FASES 1.1–1.5) IMPLEMENTADO**: `validator_app/proxy/` completo
  (server.py, config.py, client.py, rotate_creds.py, winsw.xml, install/uninstall .bat),
  core adaptado (`auto_relogin_if_needed`, persistencia cookies), GUI conectada
  (menú "⚙️ Configuración"). Detalle en [`AGENTS.md`](AGENTS.md) (Historial → Fase Proxy —
  Implementación).
- ~~**Gap: sin tests del proxy**~~ → **CERRADO 2026-09-08 (Fase 4)**:
  `tests/test_proxy.py` cubre el keepalive (2A), `/local/*` (2.5d) y toda la capa
  FastAPI — `/api/*`, `/health`, `/admin/*`, middleware de auth y exception
  handlers. 31 tests en ese archivo.
- **Prueba real del core**: COMPLETADA 2026-08-27 (ver sección abajo).
- **Próxima fase (en ejecución, 2026-08-28)**: plan "Sesión WinForce robusta" — keepalive
  del proxy + limpieza del login muerto (el proxy asumía login programático por HTTP, imposible
  con el SSO de Microsoft) + diálogo de cookie en la GUI para arreglar el modo standalone. Ver sección abajo.

## Descubrimientos técnicos (Fase 0)
- Login: POST /controllers/acceso.php (accion=iniciar_sesion) -> cookie PHPSESSID.
- Cobertura: GET /controllers/coordenada.php?accion=validar_cobertura
  &data[latitud]=..&data[longitud]=.. -> {cobertura: SI/NO, tipo, id_celda}.
- Score: POST /controllers/cliente.php accion=score_cliente (payload data[...]).
  Respuesta: JSON doble-encodificado con reporte SOAP Equifax; puntaje en
  ns3ResumenScoreRP3.Puntaje (ej: 423) y DeudaTotal en ResumenDeuda.
- Tipos de doc: 1=DNI, 2=Carnet extranjería, 3=RUC, 4=Pasaporte.
- Geodata (distrito/ubigeo/cod_postal/segmentación): la calcula el navegador
  llamando a la geoapi de Equifax (oauth client_credentials). Credenciales en
  el header Authorization (embebidas en el JS del sitio).

## Fase 1 — Núcleo (construida)
- validator_app/core/session.py: sesión requests con headers de navegador.
- validator_app/core/api.py: login(), validar_cobertura(), validar_score()
  (parser del reporte Equifax), validar(). Errores: APIError/LoginError/ScoreError.
- tools/probar_core.py: arnés de prueba en consola (login->cobertura->score).
- tools/captura.py mejorada: redacción de formularios, guarda HTML,
  MAX_BODY_CHARS=200000, --guardar-js (JS en tools/js/), salida sin buffer.
- Tests: tests/test_api.py (14 casos). Total: 25 tests, ruff limpio.

## Decisión de autenticación — análisis
### Restricciones del negocio
- Los agentes NO tienen cuenta de WinForce (solo el responsable).
- La app debe ser OFFLINE y de mínimo costo.
- ~20 máquinas con internet constante.
- Win (la ISP) permite 2-3 personas simultáneas por cuenta; cierra la sesión
  a los 3 minutos sin uso.
- Win ROTA las credenciales cada 1-2 meses (desactiva la cuenta anterior y
  entrega usuario/contraseña nuevos al responsable).
- Hay una PC fija disponible en la oficina (encendida en horario laboral).

### Opciones analizadas
A) Credenciales por máquina (keyring) + auto-relogin.
   + Simple, $0, sin dependencias.
   - Hasta 20 sesiones concurrentes de la misma cuenta -> riesgo de bloqueo.
   - Cada rotación (1-2 meses) = actualizar keyring en las 20 máquinas.
B) Proxy local en la PC de la oficina (LAN).
   + 1-2 sesiones de WinForce desde UNA IP -> sin riesgo de bloqueo.
   + Credenciales SOLO en el proxy; rotación = actualizar 1 sola PC.
   + Sigue siendo offline (solo LAN, sin VPS), costo ~$0.
   - Punto único de falla (mitigable con una 2ª PC de respaldo).
C) Cuentas propias por agente: DESCARTADA (no tienen cuentas).
D) Sesión en caché por máquina: DESCARTADA (expiraciones + misma cuenta).

### Hallazgo crítico 2026-08-25
**Login WinForce redirige a `login.microsoftonline.com` (SSO de Microsoft Entra ID)** con la misma cuenta
(se llamó "2FA" hasta el 2026-10-23; solo pide correo y contraseña). Esto hizo **inviable la prueba de
concurrencia** planificada (4-5 máquinas simultáneas requerían un login en navegador cada una).

### Decisión aprobada (2026-08-25)
**Opción B (Proxy Local) APROBADA** definitivamente. No se realiza prueba de concurrencia.
Razones documentadas en [`AGENTS.md`](AGENTS.md) (Historial 2026-08-25) y [`ResumenDelDia.md`](ResumenDelDia.md).

## Plan Proxy Local — IMPLEMENTADO (sacado de la cola 2026-08-26)
El plan completo de FASES 1.1–1.5 (stack, acuerdos, pasos de implementación) se
ejecutó íntegramente. El detalle verificado vive en [`AGENTS.md`](AGENTS.md) (Historial → Fase
Proxy — Implementación), no se duplica aquí. Único cabo suelto: **no se creó
`tests/test_proxy.py`** (ver "Gap detectado" arriba) — si se retoma, es cola nueva,
no parte de este plan ya cerrado.

## Prueba real del core — COMPLETADA (2026-08-27)
Login manual (SSO de Microsoft) + cookie inyectada vía `tools/probar_con_cookie.py` (nuevo, conservar
como herramienta de diagnóstico) → cobertura (SI, HORIZONTAL, celda 8764) → score (423,
MUY ALTO). Dos bugs reales encontrados y corregidos: BOM UTF-8 en `_json()` (cobertura) y
doble-encodificado no implementado en `_parsear_score` (score, ya documentado desde Fase 0
pero nunca hecho). 37 tests pasando, ruff limpio. Detalle completo en [`AGENTS.md`](AGENTS.md)
(Historial → "Prueba real end-to-end (2026-08-27)") y [`ResumenDelDia.md`](ResumenDelDia.md).

**Geodata del score — RESUELTA: opción C (payload mínimo)**. El score respondió bien
enviando solo coordenadas + documento, sin geodata. No hace falta replicar Equifax (A) ni
pedir datos manuales (B).

## Plan aprobado — Sesión WinForce robusta (2026-08-28)

**Fases 0–4 COMPLETADAS; queda la Fase 5 (barrido de docs, la última).** Keepalive
del proxy + limpieza del login muerto + cookie en la GUI + tests. El plan de
trabajo original quedó archivado localmente; el estado vigente es este. Resumen:

- **Fase 0 — medir vida de la `PHPSESSID`** (`tools/medir_sesion.py`, NUEVO).
  **[COMPLETADA 2026-09-04]**. 4 corridas (`medir_sesion.log`): dos con `--max` por
  defecto (600s) llegaron VIVA hasta 525s sin morir; una corrida corta murió entre
  135s y 210s (anómala — coincide con una recarga del navegador que reemplazó la
  `PHPSESSID`, ver [`anotaciones.md`](anotaciones.md) "Reuse de PHPSESSID..."; no representa el
  idle-timeout real); la corrida `--max 3600` (la buena, sin interferencia) dio el
  rango real: **VIVA a 1155s, MUERTA a 1350s** (entre 19.25 y 22.5 min de
  inactividad) — algo por debajo del `session.gc_maxlifetime` default de PHP
  (1440s/24min), probablemente por un timeout propio de la app o el GC
  probabilístico de PHP.
  **Actualización 2026-09-08 — la investigación de keepalive se rehízo con
  método corregido y quedó CERRADA.** Los datos de v1/v2 (que sugerían un "tope
  absoluto a 40 min" y posible anti-bot) resultaron **inservibles**: v1/v2 medían
  tiempo de test, no edad de sesión, y trataban cualquier error como muerte.
  `medir_keepalive.py` **v3** mide `edad_sesion_s`, clasifica el fallo y lo
  confirma con `validar_cookie_sesion()` antes de cortar. Corrida v3 (arrancó
  2026-09-05 21:08, intervalo fijo 900s, 49 coords rotativas de
  `coords_prueba.txt`; reporte final 2026-09-08): **37 pings consecutivos VIVA**,
  última confirmación a 33 370s (≈ 9 h 16 m de edad de sesión); murió **limpia** a
  34 270s (≈ 9 h 31 m) con patrón HTTP 200 + HTML de login, confirmado por
  `validar_cookie_sesion()`. Lecturas: idle-timeout **descartado** como causa
  (ping real cada 900s), anti-bot acumulativo **descartado** (37 pings variados,
  0 fallos), "tope a 40 min" **descartado** (era el 404 ambiguo de v1); **posible
  tope absoluto de sesión ≈ 9.5 h desde el login** (una medición; **no concluyente**,
  puede haber sido un login ajeno — corrección 2026-10-07), por encima de la
  jornada de 8 h con ~1.5 h de margen. `keepalive_interval_seconds` fijado en
  **900** para la Fase 2.
- **Fase 1 (C) — limpiar login muerto del proxy. [COMPLETADA 2026-09-04]** Helper
  compartido `core.api.validar_cookie_sesion()` (usado también por
  `rotate_creds.py`, eliminando la duplicación); `/admin/login` y `/admin/rotar`
  reciben `{php_sessid}` en vez de `{usuario, password}` (ambos hacen lo mismo,
  intercambiables); `_relogin_silent()` reescrito para recargar+revalidar la
  cookie del keyring (antes intentaba login programático inviable, código muerto
  en dos capas); `session_alive` agregado a `/health` y `/admin/status`
  (valida la cookie actual contra WinForce en vivo). [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md)
  actualizado. 3 tests nuevos en `tests/test_api.py` (40 pasando, ruff limpio).
  `tests/test_proxy.py` (FastAPI TestClient) queda para la Fase 4, como estaba
  planeado.
  **Añadido 2026-09-05 (`5506ed4`)** — extensión natural de esta fase:
  `_relogin_silent()` y `_load_session_cookies()` dejan de tener `except
  Exception: pass` (cada fallo se loguea con causa + error + remedio, distingue
  cookie expirada de fallo de red); `/health` cachea `session_alive` 30s en vez
  de validar contra WinForce en cada request; `logging.basicConfig` en el
  `__main__` de `server.py`. [`docs/arquitectura.md`](docs/arquitectura.md) sincronizado.
- **Fase 2A (B) — keepalive en el proxy. [COMPLETADA 2026-09-08]**
  `_keepalive_loop` (`asyncio` en el `lifespan`) + `ProxyValidatorAPI._keepalive_tick`
  en `server.py`. Config `keepalive_enabled` / `keepalive_interval_seconds` (**900s**)
  en `config.py`. Diseño "latido perezoso": pinga `validar_cobertura` (coordenada
  pública rotada de `_KEEPALIVE_COORDS`) solo si pasaron ≥ N s **sin tráfico real
  de los agentes** (`_last_activity`). Ping fallido → se confirma con
  `validar_cookie_sesion()`: endpoint caído = transitorio; **sesión muerta =
  `log.error` con aviso al owner + `session_dead_since` en `/admin/status`, sin
  reintentar en silencio** (posible tope de ≈ 9.5 h, no concluyente; sin re-login
  automático → el owner renueva la cookie ~1 vez por jornada). Fix de prerrequisito:
  `_get_client()` neutraliza el guard idle de 120 s del cliente-core (el proxy ya
  gestiona la frescura). **12 tests nuevos en `tests/test_proxy.py`** (abre el
  archivo de la Fase 4); 61 pasando, ruff limpio. Validado end-to-end contra
  WinForce real (detectó una sesión muerta y disparó el aviso).
- **Fase 2.5 (B) — renovación de sesión sin F12. [COMPLETADA 2026-09-08]**
  - **2.5d (vía principal) — extensión de Chrome**: MV3 en el navegador cotidiano
    del owner; badge rojo cuando la sesión muere → 1 clic → `chrome.cookies` (lee
    HttpOnly) → `POST 127.0.0.1/local/renovar`. Endpoints `/local/*` en `server.py`
    (solo localhost, sin admin key). `_instalar_extension.py` empaqueta el `.crx` y
    la fuerza-instala por política (`ExtensionSettings\<id>` = `force_installed`).
    Adjuntarse al Chrome del owner con Playwright NO se puede (Chrome 136+ bloquea
    el debug port en el perfil por defecto).
  - **2.5 (fallback) — login asistido**: `login_asistido.py` (Playwright abre el
    Chrome instalado, perfil dedicado; captura la `PHPSESSID` de `context.cookies()`).
    `rotate_creds.py` v2: sin args = asistido + `messagebox`; `--manual` =
    copiar/pegar; `--fresh` / `--preview`. `.lnk` en el Escritorio.
  - `playwright>=1.45` → `requirements-proxy.txt`. Gitignored: `.browser_profile/`,
    `.extension_build/`, `extension.pem/.crx`, `updates.xml`.
  - **20 tests** (`tests/test_login_asistido.py` + `tests/test_proxy.py`
    `/local/*` con FastAPI TestClient + `tests/test_instalar_extension.py`).
    84 pasando, ruff limpio.
- **Fase 3 (D) — cookie en la GUI (arregla standalone). [COMPLETADA 2026-09-08]**
  `validator_app/gui/session_config.py` NUEVO (keyring `JSWinCoverage`/`session_cookie`,
  `validar_y_guardar()`, `cliente_standalone()`); menú "⚙ Configurar Sesión
  (standalone)" + `_abrir_config_sesion()` en `main_window.py`. La rama standalone
  usa `cliente_standalone()` en vez del `ValidatorAPI` sin sesión de
  `api.obtener_cliente()`. 6 tests en `tests/test_session_config.py`. 90 pasando,
  ruff limpio.
- **Fase 4 — tests. [COMPLETADA 2026-09-08]** `tests/test_proxy.py` cubre
  keepalive (2A) + `/local/*` (2.5d) + toda la capa FastAPI (`/api/*`, `/health`,
  `/admin/*`, middleware token/IP/admin-key, exception handlers). 14 tests nuevos,
  104 pasando, ruff limpio. `tests/test_session_config.py` (Fase 3) y
  `tests/test_login_asistido.py` / `tests/test_instalar_extension.py` (Fase 2.5).
- **Fase 5 — barrido final de la documentación. [COMPLETADA 2026-10-07]**
  El 2026-10-07 se revalidaron los 19 hallazgos contra el código y los docs de ese día:
  13 ya estaban corregidos; se corrigieron los restantes — #2 (ejemplos de versión →
  `"dev"`), #5/#13 ([`README.md`](README.md), [`docs/arquitectura.md`](docs/arquitectura.md)), #8 (`/admin/*` es solo
  loopback: [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md), [`docs/arquitectura.md`](docs/arquitectura.md),
  [`docs/escalabilidad-remota.md`](docs/escalabilidad-remota.md), [`docs/proxy-config.md`](docs/proxy-config.md), [`Escalabilidad.md`](Escalabilidad.md),
  [`anotaciones.md`](anotaciones.md)), #7 ([`Escalabilidad.md`](Escalabilidad.md)), #10-12 ([`SkillsPropuestas.md`](SkillsPropuestas.md)), #15 y #16 —
  y los 3 bugs de código (#14, #18, #19) se arreglaron con tests (Release
  `v2026.10.07.1`). Además se actualizaron conteos de agentes (25 hoy, 41 previstos),
  Python 3.14.7, el tope de sesión de 9.5 h (ahora "una medición, no concluyente") y se
  dividió [`AGENTS.md`](AGENTS.md) (el historial vive en [`docs/historial-agents.md`](docs/historial-agents.md)). La auditoría
  original queda abajo solo como trazabilidad.

  _Hallazgos del 2026-09-09 (todos resueltos al 2026-10-07; los `archivo:línea` son de esa
  fecha y ya no coinciden — p. ej. [`AGENTS.md`](AGENTS.md) se dividió el 2026-10-07 y su historial
  vive en [`docs/historial-agents.md`](docs/historial-agents.md)):_
  1. Rotación por usuario/contraseña inexistente — `docs/rotacion-credenciales.md:3,10,190`,
     `anotaciones.md:344,346` vs `server.py:120-121,686,692-694` (`server.py:12`).
  2. `version="dev"` vs commit SHA — `server.py:655,681,506` (y `:604` dice `1.0.0`)
     vs `docs/proxy-deploy.md:78`, `anotaciones.md:122`, `docs/rotacion-credenciales.md:139,146`,
     `docs/proxy-config.md:156`, `Escalabilidad.md:36`, `docs/escalabilidad-remota.md:62`,
     `README_PROXY.md:54`.
  3. Ejemplos de `/admin/status` sin `X-Admin-Key` — `docs/rotacion-credenciales.md:133-134`,
     `README_PROXY.md:121` vs `server.py:700-703,539-544`.
  4. `session_age_seconds` vs `session_age` — `docs/rotacion-credenciales.md:137`
     vs `server.py:134,504,709`.
  5. "IP:puerto" sin esquema vs la GUI que exige `http://` — `docs/proxy-config.md:25-26`,
     `README_PROXY.md:71`, `docs/proxy-deploy.md:95`, `README.md:51`,
     `docs/arquitectura.md:40`, `AGENTS.md:270,412` vs `main_window.py:337-341` (etiqueta `:240`).
  6. Keyring standalone — `docs/proxy-config.md:104` (`JSWinCoverage/credentials`)
     vs `session_config.py:20-21` (`JSWinCoverage/session_cookie`, una PHPSESSID).
  7. "Logs en el Visor de Eventos" — `README_PROXY.md:169,219`, `docs/proxy-deploy.md:83-84,165`,
     `docs/arquitectura.md:158`, `anotaciones.md:430`, `Escalabilidad.md:54` vs
     `winsw.xml.example:21` + stdout (`server.py:766-777`). Ojo: la Etapa R (Capa B)
     hace que parte de esto pase a ser verdad — coordinar el texto.
  8. `/admin/config` "público" — `docs/proxy-config.md:163`,
     `docs/escalabilidad-remota.md:78,189`, `Escalabilidad.md:38`, `anotaciones.md:45`,
     `docs/arquitectura.md:51` vs `server.py:663-667` (`Depends(verify_admin_key)`,
     y devuelve el token en claro).
  9. "`config.yaml` no se lee" — **invertida**: el código ya lo lee
     (`config.py:13-18,22,74-89`, `d9c1ef7`, `tests/test_config.py`); ahora mienten
     `AGENTS.md:584,589-593`, `HistorialResumenes.md:26,28`.
  10-12. Tres refs a `py314` — `TestingLog.md:11,257`, `SkillsPropuestas.md:53`
     vs `pyproject.toml:10` (`py312`).

  _Hallazgos de la Etapa C (revalidar después de D/E):_
  13. `192.168.1.50:8080` sin esquema — `docs/proxy-config.md:26`, `README_PROXY.md:71`,
      `docs/proxy-deploy.md:95` (+ `README.md:51`, `docs/arquitectura.md:40`) vs `main_window.py:337-341`.
  14. Etiqueta "IP:puerto del proxy" no normaliza — `main_window.py:240`.
  15. "Conexión OK (45 ms)" — `docs/proxy-config.md:35`, `README_PROXY.md:73`,
      `docs/proxy-deploy.md:97` vs `main_window.py:308` (muestra `session_age`, no latencia).
  16. `PlanesAprobados.md:219` `win_sessid` vs `session_config.py:21` `session_cookie`
      (y `:197` de este archivo ya dice `session_cookie` — se contradice a sí mismo).
  17. `docs/proxy-config.md:100-106` no menciona el diálogo "Configurar Sesión (standalone)".
  18. `main_window.py:362-363` hace `.base_url` sobre `from_keyring()` sin comprobar `None`.
  19. "Probar conexión" traga la excepción real — `main_window.py:316-317` (`"Error de conexion"`).

  Notas de edición: `docs/rotacion-credenciales.md:51` y `:53` son dos encabezados
  casi idénticos; `resumenes/*.md` son snapshots inmutables (`AGENTS.md:249-252`) —
  **no tocar**.

### Análisis de lo ya hecho (piezas reutilizables — NO reimplementar)

| Necesita el plan | Ya existe | Uso |
|---|---|---|
| Inyectar cookie en el core | `ValidatorAPI.set_session_cookies()` / `get_session_cookies()` (`core/api.py:282`/`:288`) | Se usa tal cual en Fases 1 y 3 |
| Validar una `PHPSESSID` contra WinForce | `ValidatorAPI._verificar_sesion_activa()` (`core/api.py:233`) y su copia `validate_session_cookie()` (`rotate_creds.py:45`) | Se extrae a `validar_cookie_sesion()` y se deduplica |
| Persistir la cookie del proxy en keyring | `_load_session_cookies()` / `_save_session_cookies()` (`server.py:148`/`:133`, clave `credentials_cookies`) | `set_session_cookie` reusa `_save_session_cookies` |
| Flujo de cookie manual en la PC del proxy | `rotate_creds.py` completo (pega → valida → keyring → verifica `/admin/status`) | Sigue siendo el camino oficial; solo cambia su validador interno |
| Diálogo modal de configuración en la GUI | `_abrir_config_proxy()` (`main_window.py:206`) — Entry con `show`, checkbox "Mostrar", "Probar" en hilo, guardar en keyring | Plantilla exacta para `_abrir_config_sesion()` |
| Keyring del lado cliente | `ProxyClient.from_keyring()` / `save_to_keyring()` (servicio `JSWinClient`) | Mismo patrón para `session_config.py` (usuario `session_cookie`) |
| Códigos de error de sesión | `ERR_SESSION_EXPIRED`, `ERR_SESSION_COOKIES` ya en `ERROR_CODES` | Se reutilizan, no se crean nuevos |
| Prueba end-to-end cookie→cobertura→score | `tools/probar_con_cookie.py` (`_diagnosticar_score` incluido) | Base para `tools/medir_sesion.py` |

### Código muerto de la Fase 1 — ELIMINADO (`1dcecc6`, 2026-09-04)

Ya hecho, se deja como referencia de qué se tocó:
- `server.py:_relogin_silent()`: ya no intenta `client.login()` con
  `usuario`/`password` (imposible por HTTP con el SSO de Microsoft); recarga y revalida la cookie del
  keyring. En `5506ed4` se le añadió logging de cada fallo.
- `server.py`: `login_winforce()` → `set_session_cookie()`; `AdminLoginRequest`
  → `AdminCookieRequest` (`{php_sessid}`); `/admin/login` y `/admin/rotar`
  intercambiables.
- `auto_relogin_if_needed()` se conservó con ese nombre (no se renombró a
  `ensure_session_fresh` como decía el plan); el early-return por
  `_last_activity == 0` sigue siendo lo que necesita un cliente con cookie
  inyectada.

## Plan aprobado — Puesta en marcha del proxy (2026-09-09)

Activar end-to-end todo lo construido. Vista de conjunto en [`Roadmap.md`](Roadmap.md). Los
planes de trabajo originales (`shimmying-skipping-mochi.md`, `steady-crunching-music.md`)
están archivados localmente en `~/.claude/plans/` de la PC donde se generaron —
**su contenido vigente está resumido aquí**. Estado:

La activación RSA y la consola separada del owner se completaron y probaron el
2026-09-16; ya no forman parte de esta cola. Su historial está en [`AGENTS.md`](AGENTS.md) y
[`resumenes/2026-09-16.md`](resumenes/2026-09-16.md). La llave privada se transfiere por un canal privado,
nunca con el repositorio.

- **Etapa 0 — desbloquear el arranque. [COMPLETADA 2026-09-09]** `config.yaml` se
  lee (`d9c1ef7`); 3 bugs de `install_service.bat` + `winsw.xml` fuera de git
  (`ffa213a`); `install_service.bat:262` (`b70dacf`). 0.5 pospuesta.
- **Etapa A — proxy en primer plano + auth. [COMPLETADA 2026-09-09]** (`7992e01`).
- **Etapa B — sesión viva + validación real end-to-end. [COMPLETADA 2026-09-09]**
  cobertura SI / score 423 MUY ALTO contra WinForce real; fix `deuda_total` int
  (`3f63e8f`, `898b9ab`).
- **Etapa C — GUI (Tkinter) contra el proxy. [COMPLETADA 2026-09-09]** pasos 10-11
  validados; la suite envenenaba el keyring del proxy → `tests/conftest.py`
  (`ffc5296`); paso 12 (standalone) no aplica ya (el modo proxy siempre gana).
  Ver [`ResumenDelDia.md`](ResumenDelDia.md).
- **Etapa R — robustez de sesión del proxy. [COMPLETADA 2026-09-09]** R1 (fix del
  bug de `_last_activity` que cegaba la alarma, validación al arrancar, primer
  keepalive a 60s, `_marcar_sesion_muerta/viva`) · R2 (fail-fast HTTP 503 +
  `Retry-After`, `ProxySesionCaducadaError` terminal, GUI con mensaje suave) · R3
  (aviso por 3 capas: 503 al agente · Evento Windows ID 101/102 + tarea `schtasks`
  · toast de la extensión en la transición · webhook opcional) · R4
  (`HealthResult.session_alive`). Commits `82f3604`→`67ec0e4`. 124 tests.
  La parte del instalador se verifica en la Etapa D.
### Etapa 0.5 — Coherencia del almacén de la cookie con LocalSystem  [COMPLETADA 2026-09-11]

**Problema.** El servicio de Windows correrá como **LocalSystem** (winsw sin
`<serviceaccount>`, `winsw.xml.example:13-28`). El Credential Manager es **por
usuario**: LocalSystem y el owner ven almacenes distintos.
- `/local/renovar` y `/admin/rotar` → `set_session_cookie()` → `_save_session_cookies()`
  escribe en el keyring **del proceso del proxy** = LocalSystem. ✅ Correcto.
- `rotate_creds.py` (icono del Escritorio / `--manual`) escribía **directo** al
  keyring **del owner** (`save_session_to_keyring()`). El servicio LocalSystem
  **nunca la vería** → tras un reinicio, `_load_session_cookies()` no encontraba
  nada o encontraba una cookie vieja.

**Solución implementada.** `save_session_to_keyring()` → **`push_session_cookie()`**
(`rotate_creds.py`), que ya no toca ningún keyring — empuja la cookie por HTTP:
- proxy local vivo → `POST /local/renovar` (sin admin key, es `127.0.0.1`).
- si no conecta → `POST /admin/rotar` con `X-Admin-Key`.
- si `/local/renovar` sí conecta pero **rechaza** la cookie (401) → **no**
  reintenta por `/admin/rotar` (sería la misma cookie mala); falla directo.
- El keyring del **servicio** queda como única fuente de verdad.
- `_verificar_proxy()` reusa la misma plomería, ahora contra `proxy_local_url`.

**Por qué así** (no la alternativa): evita configurar winsw con
`<serviceaccount>` + una contraseña de Windows del owner en el XML del servicio.
La extensión de Chrome ya funciona bien (inyecta por HTTP en el proceso vivo);
esto alinea `rotate_creds.py` con ese modelo.

**Bug latente arreglado de paso**: `rotate_creds._verificar_proxy` construía
`config.proxy_url` = `http://{proxy_host}:{proxy_port}`; en la PC de oficina
`proxy_host` será `0.0.0.0` → `http://0.0.0.0:8080/...` falla en Windows
(silencioso, era best-effort). Nueva property `config.proxy_local_url` =
`http://127.0.0.1:{proxy_port}`, ignora `proxy_host` a propósito (es un bind de
escucha, no un destino de cliente); la usan `push_session_cookie` y
`_verificar_proxy`. `tests/test_config.py::test_proxy_local_url_ignora_proxy_host`.

**Verificado**: 4 tests nuevos en `tests/test_login_asistido.py` con `httpx.post`
monkeypatcheado (éxito por local; fallback a admin si no conecta; sin reintento
si el local rechaza; falla limpio si nada responde) + smoke en vivo contra el
proxy real (cookie inválida → `/local/renovar` responde 401 real, no mockeado).
**129 tests, ruff limpio.**

**Pendiente para la Etapa D** (no bloquea, se confirma ahí): renovar con el
servicio corriendo como LocalSystem de verdad → `/admin/status` refleja
`creds_updated` reciente → reiniciar el servicio → `/health` sigue
`session_alive:true` (la cookie sobrevivió).

### Etapa C.12 — Modo standalone en la GUI  [EN COLA, opcional]

Probar el modo standalone pegando la `PHPSESSID`. Hoy exige borrar a mano
`JSWinClient/proxy_url` + `JSWinClient/proxy_token` del keyring, porque el modo
proxy siempre gana (`main_window.py:75-77`, `:175`) y el diálogo de proxy no
tiene botón de borrar. No bloquea nada; hacerlo solo si se necesita el standalone.

### Etapa D — PC owner oficial y servicio de Windows  [COMPLETADA 2026-09-29 — reportado por el usuario]

> **Resultado final**: el sistema quedó instalado en **todas las máquinas de
> la oficina**; el usuario reportó que funciona **sin incidencias**. Se
> asignó una **cuenta de WinForce de producción distinta** de la usada en
> desarrollo/pruebas en esta PC. RUC y CE (ver fix `9395033` del mismo día)
> confirmados funcionando en producción. Este resultado es un reporte directo
> del usuario sobre estado operativo real — no algo verificable leyendo el
> código. Falta monitorear la primera semana de uso real (observación, no
> una tarea con pasos). Los pasos 13-19 de abajo quedan como registro de lo
> que se siguió; no se borran.

> **Ensayo en la PC de desarrollo (2026-09-18)**: `install_service.bat` recorrió los 12
> pasos y se ejecutó dos veces (idempotente); servicio `RUNNING`, consola owner, agente
> contra el proxy y botón Reiniciar servicio probados. Hallazgos para el runbook (Etapa
> E): la extensión forzada por política **no** se aplica en PC no gestionada (carga manual
> impresa por el instalador); el instalador **no** crea regla de firewall (solo imprime el
> comando); la consola owner **no** crea acceso directo; `localhost` daba 403 (loopback
> ahora permitido); cualquier cambio de código/`config.yaml` exige reiniciar el servicio;
> las IP públicas del router no van en `allowed_networks`. **Sin cerrar aún**: sesión
> WinForce que murió 3 veces (hipótesis: dos logins en paralelo), persistencia tras
> reinicio del servicio, carga con `tools/probar_concurrencia.py`, firewall desde otra PC,
> desinstalar el ensayo y repetir en la PC oficial (ver [`docs/proxy-deploy.md`](docs/proxy-deploy.md), "Qué llevar
> a la PC owner").

**Resuelto 2026-09-25**: "el instalador no crea regla de firewall" del hallazgo de
arriba ya no aplica — `install_service.bat` (paso `[11/13]`) la crea sola,
idempotente, con fallback manual si el firewall está gobernado por dominio;
`uninstall_service.bat` la quita. Sigue pendiente probarlo en vivo desde otra PC
(ver "Sin cerrar aún" arriba).

13. Clonar/actualizar `main` en la PC owner oficial. Transferir
    `private_key.pem` por un canal privado, colocarla en
    `generator/private_key.pem` o junto a `JSConnect-Win-Owner.exe`, restringir
    su ACL y hacer una activación de control desde la consola owner.
14. `install_service.bat` **como Administrador**, recorrer los **12 pasos**
    verificando cada uno (Python, deps, Chromium, `winsw.exe`, tokens,
    `config.yaml`, extensión, `winsw.xml`, install, start, health, **tarea de
    aviso `JSWinProxy-AvisoSesion` + fuente de eventos JSWinProxy**, icono `.lnk`).
15. Iniciar sesión en WinForce y renovar por extensión o consola owner. El
    servicio **sobrevive a un reinicio** y recupera la cookie del keyring —
    prueba de fuego de la Etapa 0 (config.yaml se lee) y la 0.5 (keyring
    coherente) juntas.
16. Configurar un agente de prueba con URL completa `http://<ip>:8080` y token;
    validar cobertura y score reales.
17. Revisar `<repo>\logs\` (ahí escribe winsw, **no** el Visor de Eventos) y
    confirmar que **ningún token aparece en los logs**.
18. Verificar el aviso de la Etapa R end-to-end: forzar sesión muerta → evento
    101 en el Visor de Eventos + popup de la tarea programada + badge/toast de la
    extensión. (En foreground sin elevar `eventcreate` da "Acceso denegado"; bajo
    LocalSystem funciona.) **[2026-10-02]** Verificado en la PC oficina con Windows 11:
    con `eventcreate` NO salía (rechaza el origen de `New-EventLog`); ya se usa
    `ReportEventW` y la caducidad real de las 18:29 disparó el popup.
19. Regla de firewall para el puerto, **solo hacia la LAN** (`-Profile Domain,Private`).
    **[2026-10-02]** Cambiado a `-Profile Any -RemoteAddress <rangos LAN/Tailscale>`:
    Windows 11 dejó la red de la oficina como Pública y `Domain,Private` no aplicaba.
    Sigue siendo "solo LAN", ahora por rango de IP en vez de por perfil.

### Etapa E — Runbook de la PC de oficina  [COMPLETADA 2026-10-07]

El usuario compartió su procedimiento real (Python en la PC owner; repo, `.exe` y
`private_key.pem` por pendrive; agentes con `.exe` + URL + token por pendrive). Quedó
escrito en [`docs/proxy-deploy.md`](docs/proxy-deploy.md) → "Instalación con pendrive", con Python 3.14.7 (ver
0.6), copia a `C:\jsconnect`, ACL de la llave, `install_service.bat`, extensión manual,
firewall/red y alta de agentes. Lo que **no** está probado de punta a punta (recorrido
completo desde un pendrive en una PC limpia) y la mejora pendiente (que el agente lea
URL y token de un archivo del pendrive) están anotados ahí mismo.

### 0.6 — Versión de Python (decisión registrada 2026-09-09)

**No tocar `pyproject.toml`.** `requires-python = ">=3.12"` es un **piso mínimo,
no una versión fijada** — un seguro barato para la PC de oficina, cuya versión no
controlamos aún (si subiéramos a `>=3.14` y esa PC tuviera 3.12,
`install_service.bat` abortaría en `[1/12]`). Pero **producción se estandariza en
Python 3.14.7**, igual que desarrollo, para que dev y prod no diverjan — anotarlo
en [`docs/proxy-deploy.md`](docs/proxy-deploy.md). **[HECHO 2026-10-07]** [`docs/proxy-deploy.md`](docs/proxy-deploy.md), [`README.md`](README.md) y
[`AGENTS.md`](AGENTS.md) ya dicen "3.14.7 en producción, mínimo 3.12"; [`TestingLog.md`](TestingLog.md) y
[`SkillsPropuestas.md`](SkillsPropuestas.md) ya dicen `py312`. Sigue sin verificarse `>=3.12` con una
instalación real de 3.12 (desde 2026-08-27: ~40 tests entonces, 318 hoy).

### Luego — Fase 5  [COMPLETADA 2026-10-07]

Barrido de docs hecho el 2026-10-07 (detalle en la lista de la Fase 5 de arriba).

## Fuera de alcance de la sesión actual — próxima fase

- ~~**Login asistido con Playwright**~~ → **IMPLEMENTADO 2026-09-08** (Fase 2.5, ver
  arriba). `login_asistido.py` extrae la `PHPSESSID` de `context.cookies()` y
  `rotate_creds.py` la empuja al proceso del proxy por `/local/renovar`, con
  `/admin/rotar` como fallback si no conecta; el servicio LocalSystem la guarda
  en su propio keyring.

## Pendientes adicionales (cola activa)
- **Mapa de cobertura**: probar con asesores (Release `v2026.10.23`, 2026-10-23: arregla el mapa sin
  fondo) y poner en `capas_kml_url` la URL del My Maps de la empresa (creado 2026-10-21).
- **Aprobado 2026-10-21 — Cuenta dedicada, host 24/7 y cobertura observada** (en este orden):
  1. Cuenta dedicada de WinForce en el proxy (nadie la usa a mano) y medir 1-2 semanas con
     `logs/sesion_eventos.jsonl`. Si aun así muere: autologin desatendido con Playwright
     (`login_asistido.py`) + usuario/contraseña en el keyring del host (nunca en `config.yaml` ni en
     el `.exe`); viable porque el login es solo el SSO de Microsoft.
     **→ 2026-10-27: con cuenta dedicada sigue muriendo; plan detallado en
     "Plan aprobado — Proxy 24/7: autologin desatendido + Tailscale (2026-10-27)" (abajo).**
  2. Mini PC como host 24/7 (`install_service.bat`, encendido tras corte de luz, sin suspensión;
     túnel tipo Tailscale para lo "online"). **→ incluido en el mismo plan del 2026-10-27.**
  3. Cobertura observada (TDD): registro SQLite de cada `validar_cobertura` real con discrepancia
     frente a la capa local, capa "cobertura observada" en `/api/capas` y el mapa, sondeos acotados
     opcionales, exportación a KML. **No** se hace escaneo masivo de Lima (decisión 2026-10-21).
- **Reactivar los agentes con la huella estable** (Release `v2026.10.07`, 2026-10-07):
  25 hoy (18 + 7), 41 a futuro. Funcionan en "transición" mientras tanto.
  `huellas_legacy()` **NO se borra salvo petición expresa del usuario** (regla en
  [`AGENTS.md`](AGENTS.md) → "Versionado y actualizaciones").
- **Probar un agente W10 real contra el owner W11** y revisar en el owner
  `Get-NetConnectionProfile` / la regla `JSWinProxy API` (repos unificados 2026-10-07).
- **Reemplazar a mano el `.exe` del owner instalado** (`v2026.10.07`, sin actualizador) por el
  de `v2026.10.07.1`; desde ahí la consola owner se actualiza sola.
- **La sesión de WinForce muere ~10 min después de cada renovación**
  ([`actualizacion-windows-11/pendientes.md`](actualizacion-windows-11/pendientes.md) §1) — **solo observar**: hipótesis del dueño =
  login ajeno con la misma cuenta; pasos en [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md) → "Cómo
  investigar una muerte de sesión". El "tope de 9.5 h" es una medición no concluyente.
- **Que el agente lea la URL y el token de un archivo del pendrive** — mejora acordada
  2026-10-07, con su propio Release (ahora que la Fase 5 terminó).
- **Firma de código de los `.exe`** (Smart App Control en Windows 11).
- **Pasar `W11-JSConnect-Win-Coverage` a privado** (ya archivado) solo cuando los `.exe`
  de ese canal se hayan actualizado a `v2026.10.07`.
- **"Dos logins en paralelo" invalidan la sesión** (hipótesis abierta desde
  2026-09-18) — recontextualizada 2026-09-29: producción usa una cuenta de
  WinForce distinta de la de desarrollo, así que el escenario que se
  investigaba (dev/prod compartiendo cuenta) ya no aplica. Sigue en
  observación esta semana en producción. Tabla de experimentos en
  [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md) ("¿Por qué se cerró la sesión?") si hace
  falta retomarla.
- ~~Confirmar `tipo_doc=4` para CE~~ → **CONFIRMADO 2026-09-29**: probado en
  producción junto con RUC, ambos funcionando (reportado por el usuario).
- **Revisar la duda del usuario en [`Escalabilidad.md`](Escalabilidad.md)** (comentario a mano,
  2026-09-27, bajo "No hay que reescribir nada para escalar") — **diferida
  a pedido explícito del usuario (2026-09-29)**, no urgente, se revisa otro día.
- Decidir si la app llama a `actualizar_score_cliente` y/o `newsearch.php`
  — **a discutir en la próxima sesión**, según el usuario (2026-09-29).
- ~~Conectar GUI a core end-to-end~~ → **absorbido por el plan "Sesión WinForce robusta"
  (Fase 3)**.
- ~~Escribir `tests/test_proxy.py`~~ → **absorbido por el plan "Sesión WinForce robusta"
  (Fase 4)**.
- ~~`requirements.txt` no incluye `httpx`~~ → **RESUELTO 2026-09-08**: `httpx>=0.27`
  movido a `requirements.txt` (la GUI importa `ProxyClient` siempre); quitado el
  duplicado de `requirements-proxy.txt`.
- ~~`pyproject.toml` exige `Python>=3.14`~~ → **RESUELTO 2026-09-08**:
  `requires-python = ">=3.12"` (piso real probado; cero sintaxis 3.13/3.14 en el
  código), `ruff target-version = "py312"`, requisito de versión unificado en
  `3.12+` en todo el repo. El workaround `PYTHONPATH=.` para `tools/` tampoco hace
  falta desde `82f9a4c`.
- ~~[`resumenes/2026-09-04.md`](resumenes/2026-09-04.md) y `2026-09-05.md` sin crear~~ → **RESUELTO
  2026-09-08**: recuperados verbatim de git.
- ~~Corrida de keepalive v3~~ → **CERRADA 2026-09-08**: `keepalive_interval_seconds
  = 900` fijado; tope absoluto de sesión ≈ 9.5 h medido una vez (no concluyente, ver corrección 2026-10-07 en [`anotaciones.md`](anotaciones.md)). Ver Fase 0 (act.
  2026-09-08) y [`anotaciones.md`](anotaciones.md).

## Plan Mapa de cobertura y reglas de venta por zona — PRIMERA VERSIÓN IMPLEMENTADA (2026-10-09, sin Release)
Aprobado por el usuario y sacado de la cola; detalle en `ResumenDelDia`/[`resumenes/2026-10-09.md`](resumenes/2026-10-09.md).
- **Para qué**: cada score gasta una consulta de Equifax (riesgo de desactivar la cuenta si no se
  convierte en venta) y "sin cobertura" en un punto perdía ventas que se resuelven trayendo un cable
  del vecino. Se decide la zona **antes** del score.
- **Reglas del usuario**: bloqueada/fraude → no se vende ni se consulta; Preferente 2 → score ≥ 401;
  resto ≥ 201; sin cobertura con cobertura a ≤ 300 m → "extensible" (sin cruzar avenidas grandes de
  doble vía: hoy lo juzga el asesor mirando el mapa).
- **Decisiones**: capas embebidas en el .exe (el tercero puede desaparecer) y **nunca en el repo
  público**; solo la cobertura en vivo depende de WinForce; si WinForce dice NO nunca es "vender";
  fraude dentro bloquea, fraude cercano (≤ 300 m) avisa; Zona F era copia de Fraude y se retiró (2026-10-13);
  casillas de capas solo visuales (la decisión usa siempre todas); Fraude/Bloqueados se dibujan
  completas, Cobertura/Preferente 2 por cercanía; una sola medida de ventana + F11.
- **Sigue en cola**: `capas_kml_url` en el `config.yaml` del proxy (opcional), detección automática
  de avenidas de doble vía (vías OSM `highway=trunk/primary`), dibujar los huecos de los polígonos.
  (El Release salió como `v2026.10.13`, 2026-10-13.)

## Plan aprobado — Proxy 24/7: autologin desatendido + Tailscale (2026-10-27) — CÓDIGO IMPLEMENTADO 2026-10-28; pendiente verificación en vivo y migración

> **2026-11-06**: la parte de **Tailscale** de este plan queda en revisión: su plan gratis es de 6 usuarios y no comercial, y hay más de 25 remotos. Las alternativas y la preferencia del owner (NetBird propio) están en [`vpn.md`](vpn.md); AGENTS tarea 7i.
Aprobado por el usuario el 2026-10-27. **Se retoma el 2026-10-28.** Es el paso siguiente de los puntos 1 y 2
de "Aprobado 2026-10-21 — Cuenta dedicada, host 24/7 y cobertura observada" (cola activa, arriba). La
condición del punto 1 ya se cumplió: con cuenta dedicada la sesión **sigue muriendo** a horas aleatorias.
El punto 3 (cobertura observada) no entra en este plan.

### Contexto
- **Meta del usuario**: el sistema disponible 24/7. Hoy, cuando la sesión muere, el proxy solo avisa
  (badge de la extensión, Registro de eventos, webhook) y alguien la renueva a mano
  (`server.py:_marcar_sesion_muerta`).
- El login es el SSO de Microsoft Entra ID **solo con correo y contraseña** (corrección 2026-10-23,
  [`anotaciones.md`](anotaciones.md) → "SSO de Microsoft"), así que automatizarlo con Playwright es viable.
- Con cuenta "dedicada", el usuario sigue viendo cierres de sesión aleatorios. Lo más probable es que
  alguien más siga entrando con esa cuenta (incluido el propio owner desde su Chrome o su celular).
  Por eso el relogin lleva un **freno anti-bucle**, y la bitácora tiene que dejarlo en evidencia.
- **Decisiones**:
  - La credencial va en el **keyring del servicio** (DPAPI), **nunca** en `config.yaml` ni en el `.exe`.
  - No se extrae a mano `win-azure-oauth2-cookie`. El perfil persistente del navegador ya guarda todas
    las cookies de WinForce y de Microsoft: el primer intento siempre es el SSO silencioso.
  - **El proxy no se expone a Internet**: los agentes remotos entran por Tailscale.
- **Forma de trabajo**: se desarrolla y prueba en la PC de desarrollo, que hace de owner y host con el
  servicio instalado. Cuando todo funcione, se desinstala el servicio y se copia el proyecto al host
  definitivo (ver "Migración al host definitivo").

### Implementado (2026-10-28, TDD, 500 → 568 tests) — sacado de la cola
Pasos 1-6 y tests hechos; detalle en [`TestingLog.md`](TestingLog.md) (sesión 2026-10-28) y en
[`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md) → "Autologin desatendido".
- `validator_app/proxy/autologin.py`: `login_automatico()` (Chromium headless, perfil
  `.browser_profile_servicio/`, SSO silencioso primero, cada dato una sola vez, KMSI,
  `CredencialInvalidaError` sin reintento, captura `logs/autologin_fallo.png`), `FrenoAutologin` y CLI
  `--probar` (ventana visible, perfil temporal, no guarda nada).
- `server.py`: credencial en keyring `credentials_login`, `POST /local/credenciales` (admin key +
  loopback, sin eco), relogin en un hilo único desde `_marcar_sesion_muerta()` y desde el keepalive
  (también sin sesión), aviso al owner solo si falla/pausa/credencial inválida, eventos
  `autologin_fallido`/`autologin_pausado`/`credencial_guardada` (éxito = `renovada` con
  `origen: autologin`), `login_configurado` + bloque `autologin` en `/health` y `/admin/status`.
- `config.py`: `autologin_enabled`, `autologin_max_por_hora`, `autologin_muerte_rapida_s`.
- Guardar la credencial sin terminal (pedido del usuario, 2026-10-28): consola owner → sección
  "Autologin de WinForce" (estado + Configurar..., UAC solo para leer la admin key; la contraseña sale
  del proceso sin elevar) y pregunta `[AUTOLOGIN]` al final de `install_service.bat` (por defecto No).
  `rotate_creds.py --guardar-login` queda para técnicos. Desde la extensión **no** (no puede presentar
  la admin key; ver [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md)).
- Frenado configurable (pedido del usuario, 2026-10-28): perfiles + personalizado desde la consola owner
  ("Frenado...", `POST /local/freno`, `autologin_freno.json`); recomendado 0-1-2-3 min y luego cada 5.
  Sin opción de 30 s (decisión: no gana la pelea por la cuenta y arriesga la cuenta).
- Botón "Instalar extensión en Chrome": el instalador crea `.extension_build` siempre y la consola solo
  muestra la ruta si existe (si no, "Preparar carpeta" con UAC).
- `.ms-playwright/` compartido (instalador, `winsw.xml`, plantilla y
  `login_asistido.usar_navegadores_compartidos()`); runbook de Tailscale en
  [`docs/escalabilidad-remota.md`](docs/escalabilidad-remota.md).
- **Desvío del plan**: `PLAYWRIGHT_BROWSERS_PATH` además lo fija el código cuando existe la carpeta,
  para que el login asistido del owner (sin la variable del servicio) también encuentre el navegador.

### Hallazgos del ensayo sin credenciales (2026-10-30)
Se abrió `/login` con Playwright sin llenar ni enviar nada, y salieron dos cosas que la suite no veía:
- **El formulario de WinForce va antes que Microsoft**: el código iba directo a los selectores de
  Microsoft y habría agotado siempre el tiempo. **Corregido** (TDD, 637 → 643 tests): llena `#username` y
  `#password`, pulsa `#ingresar` una sola vez, y un aviso de error/advertencia de WinForce cuenta como
  credencial inválida (sin reintento). Los selectores `.swal2-*` se comprobaron en la página real.
- **WinForce rechaza el modo headless**: Chromium headless recibe **HTTP 410 "Request Denied!"**
  (User-Agent `HeadlessChrome`); con ventana, 200. El servicio llegó a acumular 47 rechazos en un día.
  **Decisión aprobada 2026-10-30: Chromium normal dentro del servicio** (la sesión 0 no muestra nada), sin
  cambiar el User-Agent. Pasa igualmente un filtro que WinForce puede haber puesto a propósito: si hay
  contacto con WinForce, conviene pedir su autorización. **Implementado (643 → 647 tests)**: un rechazo
  detiene el autologin y avisa una vez, y la consola dice que no es la contraseña. **Comprobado en vivo
  el mismo día**: como LocalSystem ya no hay 410 y WinForce acepta el formulario.
- **Tercera pantalla, la puerta de acceso** (`accesoventas.win.pe`, "Iniciar con Microsoft / Google"):
  cada intento se quedaba ahí 90 s (`logs/autologin_fallo.png`). **Corregido** (647 → 650 tests): pulsa
  `button.login-button.azure` una sola vez por intento. **Comprobado en vivo**: el autologin llega a
  Microsoft.
- **Falso "credencial inválida" en Microsoft** (2026-10-30, 15:28, 15:29 y 15:38). Desde hoy cada fallo
  guarda una imagen en `logs/autologin_fallos/` y el texto de Microsoft va a la bitácora (650 → 658 tests).
  La imagen mostró el campo de correo **vacío**: Siguiente se pulsó sin correo, así que Microsoft no
  llegó a rechazar nada. Causa probable, sin confirmar: la recarga `sso_reload` entre escribir y pulsar.
  **Corregido** (658 → 663 tests): reescribe el correo hasta 3 veces y ese aviso con el campo vacío ya no
  apaga el autologin. **Comprobado en vivo**: llega a "Escribir contraseña" con la cuenta correcta.
- **La contraseña se escribía pero no se enviaba** (15:48): sin error, la pantalla se quedó 90 s. Causa
  probable, sin confirmar: la transición entre vistas, que comparten `#idSIButton9`. **Corregido** (663 →
  667 tests): espera 1.5 s, escribe una sola vez y reenvía con Enter si no avanza (máximo 3 envíos).
- **Causa real, demostrada con `logs/autologin_pasos/`** (traza + imagen por paso): la pantalla del correo
  trae un campo de contraseña oculto (`.moveOffScreen`) que Playwright da por visible. La traza pasó de
  la puerta a `password` sin `correo`. Las causas anteriores (`sso_reload`, transición de vistas) quedan
  **descartadas**. **Corregido**: `_SEL_PASSWORD` lo excluye y se retiraron el asiento y el reenvío con
  Enter; la contraseña vuelve a enviarse una sola vez.
- **PRIMER LOGIN AUTOMÁTICO REAL (2026-10-30, 16:11:54)**: como LocalSystem, `renovada` con `origen:
  autologin` y `session_alive: true`. Flujo real, ~10 s: formulario → `accesoventas.win.pe` → correo →
  contraseña → KMSI → `controllers/auth_app.php` → `/consultarpedidos`. Pasos 0-1 de la verificación
  cubiertos (`--probar` no hizo falta). **Faltan** los pasos 2-5: muerte de sesión, contraseña incorrecta,
  reinicio sin sesión de Windows y Tailscale, además de una consulta real desde un agente.
- **Token `win-azure-oauth2`**: **decidido 2026-10-30, no se guarda aparte**. En las pruebas de muerte el
  perfil del servicio entró por SSO silencioso (sin pedir la contraseña) en 6-12 s.
- **Paso 2 HECHO (2026-10-30)**: muertes provocadas a las 19:00, 19:40 y 20:02, todas renovadas por el
  autologin. Consulta real desde un agente: 200. **Hecho (2026-11-03)**: la consulta del asesor que descubre la
  muerte esperó al autologin y se repitió sin error (`consulta_reintentada`: detección 3.5 s, autologin 7.8 s,
  consulta 0.4 s, total 11.7 s). Tres muertes provocadas en 6 min activaron la pausa del freno (lo diseñado):
  las pruebas se espacian más de 10 min. La confirmación de muerte bajó de 3 s a 1 s.

### Verificación en vivo (PENDIENTE — en la PC de desarrollo haciendo de owner)
0. `.venv\Scripts\python.exe -m validator_app.proxy.autologin --probar` (el `python` global no trae las
   dependencias de desarrollo): la ventana completa sola el formulario de WinForce y el login de Microsoft
   (confirma los selectores reales; si falla, ver `logs/autologin_fallo.png`). Bota la sesión del proxy.
1. Reinstalar el servicio (`install_service.bat`, opción C: baja Chromium a `.ms-playwright` y regenera
   `winsw.xml`) y guardar la credencial: responder **S** a la pregunta `[AUTOLOGIN]` del final, o
   `python -m generator.owner_app` → "Autologin de WinForce" → Configurar... (UAC). Luego `/health`
   debe mostrar `login_configurado: true` y la consola "Autologin: activo".
2. **[HECHO 2026-10-30; con la espera de la consulta, HECHO 2026-11-03 (total 11.7 s)]** Matar la sesión (login con la misma cuenta en otro navegador). La bitácora debe mostrar `muerta` y luego
   `renovada` con `origen: autologin` en menos de ~2 min, y `/health` debe volver a `session_alive: true`.
3. Contraseña incorrecta: debe quedar `autologin_fallido`, el autologin desactivado y el aviso, sin reintentos.
4. Reiniciar la PC sin iniciar sesión en Windows: el servicio y Tailscale tienen que estar arriba.
5. Desde un agente fuera de la LAN, por Tailscale: hacer una consulta de cobertura.

### Migración al host definitivo (cuando todo esté probado)
1. En la PC de desarrollo: `validator_app\proxy\uninstall_service.bat` como admin (quita el servicio, la
   política de la extensión y el `.crx`).
2. Copiar el proyecto **sin** estas carpetas y archivos, que dependen de la máquina o se regeneran solos:
   - `.venv\`
   - `build\`
   - `validator_app\proxy\.browser_profile\`
   - `validator_app\proxy\.browser_profile_servicio\`
   - `validator_app\proxy\.ms-playwright\`
   - `validator_app\proxy\.extension_build\`
   - `winsw.xml` y `winsw.exe`
   - `__pycache__\`
   - `logs\` (opcional)

   El `config.yaml` **sí** se copia, como admin: conserva los tokens, `capas_kml_url` y `geofinder_basic`.
   También van `validator_app\data\capas.json.gz`, `datos_capas\` y `generator\private_key.pem`.
3. En el host:
   1. Recrear `.venv` (`python -m venv .venv` + `pip install -r requirements-proxy.txt -r requirements.txt`).
   2. Correr `install_service.bat` como admin y elegir C, para conservar los tokens.
4. **El keyring no viaja**, porque es del usuario SYSTEM de cada PC. Hay que repetir
   `rotate_creds --guardar-login` en el host. La primera PHPSESSID la consigue el propio autologin.
5. Instalar Tailscale en el host y poner la **IP Tailscale del host** en los agentes.
   Preparar el host para quedar sin pantalla, teclado ni mouse (hallazgo 2026-10-30: la PC de desarrollo
   se suspendía y el proxy dejaba de atender):
   - sin suspensión ni hibernación con corriente (`install_service.bat` lo aplica en `[ENERGIA]`);
   - tarjeta de red sin "permitir que el equipo apague este dispositivo";
   - BIOS: encender al volver la luz ("AC Power Recovery" → On); idealmente UPS;
   - cable Ethernet, IP fija (reserva DHCP en el router) y horas activas de Windows Update;
   - acceso remoto para la consola owner (Escritorio remoto en Pro, o Tailscale + otra herramienta en Home);
   - sin probar: Chromium sin monitor conectado (aquí funcionó en sesión 0); lo dirá la verificación.
6. Repetir la "Verificación en vivo" en el host.

## Plan aprobado — Prototipo de interfaz web con la skill `modern-web-guidance` (2026-11-20) — FASE A A MEDIAS, EN PAUSA

Rama `worktree-prototipo-web` (el `.exe` de los asesores no cambia hasta que el owner elija). Tk no entiende
HTML/CSS: la interfaz web se mostraría con pywebview sobre Edge WebView2 (ya viene en Windows 10/11) y la lógica
seguiría en Python. Decisiones del owner: prototipo en una rama aparte, skill instalada sin telemetría y **probar varias
pantallas con transiciones animadas (bento grid y otras distribuciones) antes de decidir**.

- **Fase A — galería de 5 variantes con datos de ejemplo** (`validator_app/web/prototipos/`): bento grid, panel
  dividido, pasos guiados, compacta para call center y tarjeta protagonista. **Hecho**: `comun/` (tokens, base, datos,
  núcleo) y las 5 variantes, con tests que las comparan con `zonas.py`, `ficha.py` y `main_window.py`.
  **Falta**: `index.html`, `galeria.css` y `README.md` de la galería (con la política "Browser Support: solo
  Chromium/WebView2 reciente"), dejar los tests y `ruff` en verde, abrir las 5 páginas en un Chromium real (Playwright
  ya está en la venv) y que el owner elija una variante o una mezcla.
- **Fase B — conectar la variante elegida (no empezada)**: `validator_app/web/consulta.py` (la lógica de
  `_validar_en_hilo`, de `gui/main_window.py`, sin Tk), `puente.py` (clase `js_api` que nunca lanza), `main_web.py`
  (activación en solo lectura, cliente del keyring y capas), `build-web.ps1` → `JSConnect-Win-Coverage-Web.exe` (otro
  nombre: el actualizador no lo toca y no va a Releases) y `requirements-web.txt` con `pywebview`. Fuera de alcance:
  Mapa, configuración, activación y actualizador (siguen en la app Tk).
- El detalle de lo que queda, en orden, está en `ResumenDelDia.md` y en la tarea 13 de `AGENTS.md`.

## Plan aprobado — Asesores remotos por NetBird propio + tokens por asesor (2026-12-09)

**Hallazgo (verificado en el router con Chrome)**: el router de la oficina (Huawei EG8145X6-10 de Win) tiene IP
WAN privada `10.124.x.x` (CGNAT) y no hay IPv6 pública. Por eso WireGuard en el router, o con reenvío de puertos,
**no es posible**. Pasar la app a web o PWA tampoco lo resuelve: el navegador también tendría que llegar al proxy.
**Decisión del owner**: NetBird propio (WireGuard con panel web oficial) en Oracle Cloud Always Free + DuckDNS,
US$0, para que lo pueda administrar quien lo reemplace. Detalle de riesgos en [`vpn.md`](vpn.md).

- **Fase B — tokens por asesor (código, TDD): HECHA 2026-12-09** (`033b82e`, Release `v2026.12.09`). **Falta** actualizar el proxy de la oficina con ese código.
  - `proxy/tokens_agentes.py`: alta y baja, solo el SHA-256, ACL, relectura por mtime y límite por asesor.
  - `server.verify_proxy_token`: desde `redes_vpn` solo vale el token personal; registro en
    `logs/consultas_remotas.jsonl`.
  - Cliente: 429 → `ProxyLimiteError`, y el 401 muestra el motivo.
  - Consola owner: "Asesores remotos..." en el pie, con UAC por operación.
  - **Cambio sobre el plan**: no hay endpoints `/admin/agentes`. La consola escribe el archivo con UAC, como hace
    con `config.yaml`, así que no se agrega superficie HTTP.
- **Fase A — infraestructura (manual, EN COLA)**:
  - VM de Oracle (Pay As You Go + alerta de US$1), puertos 80/443 TCP y 3478 UDP en la VCN **y** en `iptables`,
    DuckDNS, `getting-started.sh`;
  - panel: sin política "Default", solo `asesores-remotos → proxy` por TCP 8080, aprobación de equipos;
  - NetBird como servicio en la PC del proxy;
  - copias semanales;
  - piloto con 2 asesores.
  - Se sigue el runbook [`docs/vpn-netbird.md`](docs/vpn-netbird.md).
- **Fase C — documentación: HECHA 2026-12-09** (arquitectura, README, `config.yaml.example`, decisión en
  [`vpn.md`](vpn.md) y runbook).

## Notas de seguridad
- Las capas del mapa (`datos_capas/`, `validator_app/data/*.json.gz`) y la URL `capas_kml_url` NO van al repo (público).
- Credenciales de Win rotan cada 1-2 meses; nunca hardcodear; en proxy solo viven en keyring PC proxy.
- NO subir a GitHub: `config.yaml`, `proxy_token.txt`, `admin_key.txt`, `tools/captura.json`, `tools/js/`, `generator/private_key.pem`, credenciales reales.
- Token proxy = secreto LAN (binding IP); admin key = solo owner.
