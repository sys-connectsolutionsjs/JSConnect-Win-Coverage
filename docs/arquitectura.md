# Arquitectura del Sistema

> Documento técnico permanente. No cambiar sin análisis de impacto.

---

## Diagrama General

```mermaid
flowchart LR
    subgraph LAN[Red LAN Oficina]
        A1[Agente 1\n.exe] --> P[Proxy\nPC Oficina]
        A2[Agente 2\n.exe] --> P
        A3[Agente ...\n.exe] --> P
        A20[Agente 20\n.exe] --> P
    end

    P -->|1 IP, 1-2 sesiones| WF[WinForce\nappwinforce.win.pe]
    WF --> EQ[Equifax API\napi.latam.equifax.com]

    subgraph REMOTO[Agentes Remotos - VPN NetBird]
        R1[Agente Remoto\nPC personal] --> VPN[Túnel WireGuard\nNetBird]
        R2[Agente Remoto\nPC personal] --> VPN
        VPN -->|solo TCP 8080\ntoken personal| P
    end

    NB[Central NetBird\nOracle Cloud Free] -.->|llaves y reglas| VPN

    subgraph ADMIN[Administración]
        OWNER[Consola Owner\nllave privada RSA] -->|código firmado| A1
        OWNER -->|renovar sesión\n/admin/* o localhost| P
    end
```

Vistas detalladas (clases, componentes, estados, secuencias) en
[`docs/diagramas/`](diagramas/README.md).

---

## Componentes

### Agentes (25 máquinas LAN hoy, 41 previstas)
- **Ejecutable**: `JSConnect-Win-Coverage.exe` (PyInstaller, portable)
- **Comunicación**: HTTP POST a `http://<proxy-ip>:8080/api/cobertura` y `/api/score`
- **Autenticación**: Header `X-Proxy-Token`: token compartido en la LAN; **token personal** por
  asesor en los remotos que llegan por la VPN (ver "Control de acceso al proxy")
- **Configuración**: URL del proxy (`http://<IP>:8080`) + token guardados en **Windows Keyring** (`JSWinClient`/`proxy_url` y `JSWinClient`/`proxy_token`)
- **Modo standalone**: Si no hay config proxy → usa `validator_app.core.api` directo (desarrollo/pruebas)

### Consola del owner (estación autorizada)
- **Ejecutable**: `JSConnect-Win-Owner.exe`, separado del agente
- **Activación**: firma la huella exacta del agente con `private_key.pem`; el
  agente verifica el código con la llave pública embebida
- **Operación**: consulta el servicio/proxy local y abre la renovación asistida
  de WinForce
- **Límite de seguridad**: la llave privada nunca entra en Git ni en el ejecutable
  del agente. En un build empaquetado vive junto al ejecutable owner, protegida
  por ACL NTFS

### Proxy Server (PC Oficina - única máquina)
- **Proceso**: `python -m validator_app.proxy.server` envuelto en **winsw service** (`JSWinProxy`); host y puerto salen de `ProxyConfig` (`validator_app/proxy/install_service.bat`)
- **Framework**: FastAPI (async, concurrencia nativa)
- **Estado**: Stateless salvo sesión WinForce en memoria + cookies persistidas en keyring
- **Endpoints**:
  - `POST /api/cobertura` — Valida coordenadas contra WinForce
  - `POST /api/score` — Consulta score crediticio (DNI/RUC/CE)
  - `GET /health` — Health check + info sesión
  - `GET /admin/config` — Configuración protegida por `X-Admin-Key`; incluye token
  - `POST /admin/login` — Owner inyecta la cookie `PHPSESSID` obtenida de un login manual en navegador (via RDP)
  - `POST /admin/rotar` — Owner rota la cookie `PHPSESSID` (via RDP; `/admin/*` solo responde desde la propia PC del proxy); idéntico a `/admin/login`
  - **Nota**: no hay login programático por HTTP — WinForce redirige al SSO de Microsoft (Entra ID, solo correo y contraseña). Hoy la cookie `PHPSESSID` se obtiene de un login en navegador y se inyecta por estos endpoints o con `tools/probar_con_cookie.py` / `validator_app/proxy/rotate_creds.py`.
  - `GET /admin/status` — Estado sesión proxy + bloque `keepalive` (`enabled`, `last_ping_at`, `last_ping_ok`, `consecutive_failures`, `session_dead_since`)
- **Keepalive ("latido perezoso")**: un loop `asyncio` en el `lifespan` pinga
  `validar_cobertura` (coordenada pública rotada) cada `keepalive_interval_seconds`
  (**900s**), **pero solo si no hubo tráfico real de los agentes en ese intervalo**
  (`ProxyValidatorAPI._last_activity`). Con ~25 agentes el trabajo normal ya
  mantiene la sesión; el ping cubre los huecos (almuerzo, primera hora). Si un
  ping falla, se confirma contra WinForce con `validar_cookie_sesion()`: fallo del
  endpoint → transitorio; sesión muerta → `log.error` con **aviso al owner** +
  `session_dead_since` en `/admin/status`, **sin reintentar en silencio**. El
  keepalive vence al idle-timeout (~20 min) pero **no** a un posible tope absoluto de
  sesión ≈ 9.5 h desde el login (medido una vez, no concluyente; ahí el owner renueva
  la cookie ~1 vez por jornada; aún sin re-login automático). Config: `keepalive_enabled`,
  `keepalive_interval_seconds`.
- **Autenticación**:
  - `/api/*`: `X-Proxy-Token` + IP en rangos LAN/VPN permitidos (loopback siempre); desde la
    VPN (`redes_vpn`) solo vale el token personal del asesor
  - `/admin/*`: `X-Admin-Key` + **solo desde 127.0.0.1** (no viaja por LAN: el admin
    key expone el `proxy_token` vía `/admin/config`, así que nunca se acepta remoto)
  - Detalle y FAQ en "Control de acceso al proxy" (abajo)
- **Persistencia**: Cookies de sesión WinForce en **Windows Keyring** (`JSWinProxy`/`credentials_cookies`) → sobreviven a reinicios del servicio

### WinForce (Sistema externo ISP)
- **Base URL**: `https://appwinforce.win.pe`
- **Login**: `POST /controllers/acceso.php` → cookie `PHPSESSID` + **redirige al SSO de Microsoft (Entra ID)**
- **Cobertura**: `GET /controllers/coordenada.php?accion=validar_cobertura`
- **Score**: `POST /controllers/cliente.php` con `accion=score_cliente` → reporte SOAP Equifax doble-encodificado
- **Límites**: 2-3 sesiones concurrentes por cuenta; timeout 3 min inactividad; rotación credenciales cada 1-2 meses

### Equifax (API externa crediticia)
- **OAuth**: `client_credentials` (credenciales embebidas en JS del sitio WinForce)
- **Endpoints**: `coordinates`, `coordinates-ref`, `intersectz`, `capas` (geodata: distrito, ubigeo, cod_postal, segmentación)
- **Nota**: El proxy **NO replica geocoding Equifax**; el payload `score_cliente` envía campos geodata vacíos (el servidor los rellena o no son obligatorios). Ver `validator_app/core/api.py:141-151`.

---

## Flujo de Datos Detallado

### Validación Cobertura
```
Agente                    Proxy                        WinForce
  │                         │                            │
  ├─ POST /api/cobertura──►│                            │
  │  {lat, lon}            │                            │
  │  X-Proxy-Token         │                            │
  │                        ├─ GET /coordenada.php ─────►│
  │                        │  accion=validar_cobertura   │
  │                        │  data[latitud], data[long]  │
  │                        │  Cookie: PHPSESSID          │
  │                        ◄──── {cobertura: SI, tipo...}│
  ◄──── {hay_cobertura: true,                            │
  │      cobertura: "SI", tipo: "HORIZONTAL",           │
  │      id_celda: "9754"}                               │
```

### Validación Score
```
Agente                    Proxy                        WinForce              Equifax
  │                         │                            │                    │
  ├─ POST /api/score ─────►│                            │                    │
  │  {tipo_doc, num_doc,   │                            │                    │
  │   lat, lon, cobertura} │                            │                    │
  │                        ├─ POST /cliente.php ────────►│                    │
  │                        │  accion=score_cliente       │                    │
  │                        │  data[tipo_doc]=1           │                    │
  │                        │  data[documento_identidad]  │                    │
  │                        │  data[latitud], [longitud]  │                    │
  │                        │  data[serv_cobertura]=SI    │                    │
  │                        │  + 25 campos geodata vacíos │                    │
  │                        │◄──── {response:success,      │                    │
  │                        │       data: "<JSON-SOAP>"}  │                    │
  │                        │         (parsea SOAP)       │                    │
  │                        │         Puntaje: 423        │                    │
  │                        │         NivelRiesgo: ALTO   │                    │
  │                        │         DeudaTotal: 15000   │                    │
  ◄──── {valor: 423, riesgo: "MUY ALTO",                │                    │
  │      conclusion: "NO APTO", deuda_total: 15000,     │                    │
  │      nombre: "JUAN PEREZ", documento: "75020496"}   │                    │
```

---

## Mapa de cobertura y reglas de venta por zona (2026-10-09)
Decide la zona **antes** de gastar una consulta de score (cada una consume una petición de Equifax).
- **Capas** (`COBERTURA`, `FRAUDE`, `PREFERENTE 2`, `CODIGOS BLOQUEADOS`; la antigua `ZONA F` era copia de Fraude y se retiró el 2026-10-13): embebidas en el
  .exe (`validator_app/data/capas.json.gz`, generado por `tools/preparar_capas.py` desde `datos_capas/`).
  Son datos de terceros: **gitignored**, nunca en el repo público.
- **Lógica pura** en `core/geo.py` (`decidir_venta`): `CODIGOS BLOQUEADOS` → no se vende ni se consulta; `FRAUDE` (dentro o a ≤ 300 m) solo informa (`en_fraude` / `fraude_m`, 2026-11-03);
  score mínimo 401 en Preferente 2 y 201 en el resto; sin cobertura pero con cobertura a ≤ 300 m →
  `EXTENSIBLE`; `hay_cobertura=None` (WinForce no respondió) → `SIN_CONFIRMAR` con los datos locales.
  Si WinForce dice NO nunca es `VENDER`. `core/api.py` no cambia.
- **Solo la cobertura en vivo depende de WinForce** (`POST /api/cobertura`); lo demás es local.
- **Reglas al día**: `GET /api/capas?version=` (token como el resto de `/api/*`) sirve las reglas
  (Preferente 2 / Bloqueados) que el proxy descarga una vez al día de un mapa de Google My Maps
  exportado como KML; la URL (`capas_kml_url`) va solo en `config.yaml`. El agente las mezcla con las
  embebidas (`core/capas_local.py`, `CapasCargadas`): lo local queda listo al instante y el proxy solo
  actualiza después (caché en `%APPDATA%\JSConnectWinCoverage\capas_reglas.json`).
- **Versión al abrir el agente** (2026-11-20): `GET /api/version` (token como el resto de `/api/*`)
  devuelve `{"release": ...}` con el último Release del agente; el proxy lo consulta a GitHub y lo cachea
  10 min (`proxy/version_cache.py`; si GitHub falla sirve el último dato bueno, y sin dato responde 503).
  El agente (`updater/check.py::chequeo_inicio`) pregunta primero al proxy y, si no responde, a GitHub
  directo; ignora una descarga del proxy que no sea de los Releases de este repo.
- **GUI**: página Mapa (`gui/map_page.py`, `tkintermapview`); compuerta del score también en la
  pantalla principal (`gui/zonas.py`: `plan_score`, `condiciones_de_venta`).

---

## Decisiones Arquitectónicas Clave (No Cambiar Sin Análisis)

| # | Decisión | Rationale | Impacto si cambia |
|---|----------|-----------|-------------------|
| 1 | **Proxy = Stateless** (salvo sesión WinForce) | Permite múltiples proxies detrás de load balancer futuro | Requiere session store compartido (Redis) |
| 2 | **Token compartido en la LAN + token personal por asesor desde la VPN** (2026-12-09; antes, un único token para todos) | En la oficina, simplicidad operativa. En PCs personales el compartido terminaría filtrándose: el personal se revoca uno a uno, tiene límite y deja registro | Si se filtra el compartido → rotar en proxy + redistribuir a los agentes de la LAN (desde la VPN no sirve). Si se filtra uno personal → revocar solo ese |
| 3 | **FastAPI + uvicorn** (no stdlib) | Concurrencia real, validación automática, docs Swagger | Más deps (+~10MB .exe proxy), pero cero bugs de concurrencia |
| 4 | **config.yaml gitignored** + `config.yaml.example` en repo | Cero secretos en GitHub público | Owner debe generar config.yaml en instalación |
| 5 | **Requirements separados** (`requirements-proxy.txt`) | .exe agentes no arrastra fastapi/uvicorn | Dos archivos requirements; documentado en README_PROXY.md |
| 6 | **Endpoints `/admin/*` preparados** para v2 remota | Hoy solo via RDP; futuro VPN + HTTPS | Requiere cert TLS + VPN para exponer seguro |
| 7 | **Auto-recuperación de sesión** en proxy (120s idle) | Agentes no ven errores de sesión expirada mientras la cookie del keyring siga viva | Lógica en `ProxyValidatorAPI.auto_relogin_if_needed()` / `_relogin_silent()` (`server.py`); revalida la última `PHPSESSID` del keyring y **deja rastro en el log** de cada fallo (cookie expirada vs. fallo de red) |
| 8 | **Geodata vacíos en score_cliente** | Servidor WinForce los rellena o no son obligatorios | Si WinForce cambia y exige geodata → replicar Equifax OAuth |
| 9 | **Keepalive "latido perezoso"** (ping solo tras N min sin tráfico real) | Mantiene la sesión viva en huecos sin martillear la cuenta de Win con consultas fantasma | `_keepalive_loop` / `ProxyValidatorAPI._keepalive_tick` (`server.py`). Las sesiones mueren cuando otra persona inicia sesión con la misma cuenta (log 2026-10-21; no hay tope de 9.5 h) → aviso al owner, aún sin re-login automático (SSO de Microsoft) |
| 10 | **Remotos por VPN NetBird propia** en una VM de Oracle Cloud Always Free (2026-12-09) | La oficina está detrás de CGNAT (no recibe conexiones) y el presupuesto es US$0 para 100–200 asesores; el proxy no se publica en internet. Una sola política: `asesores-remotos → proxy` por TCP 8080 | Si Oracle reclama la VM → restaurar la copia semanal en otra VM con el mismo subdominio (~1 h). Alternativas y porqué en [vpn.md](../vpn.md); runbook en [vpn-netbird.md](vpn-netbird.md) |

---

## Seguridad

| Capa | Mecanismo |
|------|-----------|
| **Red** | LAN (`192.168.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12`) + VPN NetBird (`100.64.0.0/10`): cada remoto solo llega al proxy por TCP 8080, ni a otros asesores ni a la LAN. Ningún puerto abierto en el router (CGNAT) |
| **Aplicación** | Token compartido 256-bit (hex 64 chars) en la LAN + tokens personales por asesor desde la VPN (solo su SHA-256 en disco; límite y registro) + Admin key 256-bit separado |
| **Sesión WinForce** | Cookie `PHPSESSID` solo en keyring de PC proxy (`JSWinProxy`/`credentials_cookies`); NUNCA en agentes |
| **Credenciales Equifax** | Solo en JS del sitio WinForce; proxy NO las maneja |
| **Activación agentes** | RSA asimétrica por huella HW (`validator_app/activation/`) — independiente del proxy |
| **Llave de activación** | Pública embebida en agentes; privada solo en la estación owner, fuera de Git |
| **Auditoría** | Salida de WinSW en `<repo>\logs\`; eventos 101/102 para alertas de sesión |

---

## Puntos de Extensión Preparados

1. **Rate limiting por máquina**: Middleware listo para header `X-Client-ID`
2. **Métricas Prometheus**: `/metrics` endpoint (descomentar en `server.py`)
3. **Múltiples proxies**: DNS round-robin o load balancer (arquitectura stateless)
4. **HTTPS en LAN**: Self-signed cert + `uvicorn --ssl-keyfile --ssl-certfile`
5. **Provisionamiento administrado**: `GET /admin/config` devuelve `proxy_url`,
   `token`, `timeouts` con `X-Admin-Key`; no debe exponerse como discovery público

---

## Control de acceso al proxy

`/api/*` exige **dos cosas**: (1) que la IP de origen esté en `allowed_networks`
(o sea loopback, que siempre se permite) y (2) el header `X-Proxy-Token`.
`/admin/*` exige `X-Admin-Key` **y** que la petición venga de `127.0.0.1` — a
diferencia de `/api/*`, esto no es configurable vía `allowed_networks`: el admin
key da acceso total (incluye el `proxy_token` vía `/admin/config`), así que nunca
se acepta desde la LAN, aunque la IP esté en los rangos permitidos. La consola
owner (`JSConnect-Win-Owner.exe`) y `rotate_creds.py` siempre corren en la misma
PC que el proxy, así que no dependen de acceso remoto a `/admin/*`.
`/health` es público (solo estado, sin datos).

**Asesores remotos (VPN, desde 2026-12-09)**: además del `proxy_token` compartido, cada
asesor remoto tiene un **token personal** (`validator_app/proxy/tokens_agentes.py`), que el
owner crea y revoca en la consola (botón "Asesores remotos..."). Se guardan en
`tokens_agentes.json` junto a `config.yaml`: solo el SHA-256, con la misma ACL, y gitignored.
El proxy relee el archivo cuando cambia, sin reiniciar. Reglas:
- Desde `redes_vpn` (por defecto `100.64.0.0/10`, el rango de NetBird) **solo** vale un token
  personal activo: el compartido responde 401. Así, un token compartido filtrado no sirve
  fuera de la oficina.
- Desde la LAN valen los dos (los agentes de la oficina no cambian nada).
- Con token personal, `cobertura`, `score` y `direccion` tienen un tope por asesor
  (`limite_consultas_minuto` / `limite_consultas_dia`; 429 al pasarse), y cada petición se
  anota en `logs/consultas_remotas.jsonl` (`ts`, `agente`, `nombre`, `ruta`, `estado`; sin DNI,
  coordenadas ni query string).
- La oficina está detrás de **CGNAT de Win** (IP WAN privada `10.124.x.x`): no se puede abrir
  un puerto hacia el proxy. Los remotos llegan por NetBird propio en Oracle Cloud Free (ver
  [vpn.md](../vpn.md)).
Por defecto el instalador permite `192.168.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12` y
`100.64.0.0/10` (VPN NetBird/Tailscale) para `/api/*` — **el sistema no es de acceso público**.

- **Error "IP no permitida: <ip>" (HTTP 403)**: la IP que aparece en el mensaje es la
  que ve el proxy. Si es la de la propia PC del proxy usada como agente
  (`http://localhost:8080`) ya no ocurre: loopback siempre pasa. Si es una IP legítima
  fuera de los rangos, añade su CIDR a `allowed_networks` en
  `validator_app/proxy/config.yaml` (como Administrador) y ejecuta
  `Restart-Service JSWinProxy` (o el botón **Reiniciar servicio** de la consola
  owner, que pide permiso UAC). El servicio carga código y `config.yaml` solo al
  arrancar: sin reiniciar, un arreglo no se aplica (caso real del 2026-09-18: el
  fix de loopback no surtió efecto hasta reiniciar).
- **Las IP públicas con las que sale la oficina a Internet NO se agregan** (y no se anotan
  en el repo, que es público). Dentro de la LAN el proxy ve la
  IP privada del agente (192.168.x.x), ya permitida. Esas IP públicas son la salida
  NAT hacia Internet, que solo ven WinForce/Equifax. Agregarlas solo tendría efecto
  con el puerto 8080 expuesto a Internet, que está prohibido.
- **Agentes remotos por VPN NetBird** (2026-12-09): llegan con IP `100.64.0.0/10`, ya
  permitida en `allowed_networks`, en `redes_vpn` y en la regla de firewall `JSWinProxy API`.
  En el agente solo cambian la URL (`http://<IP NetBird del proxy>:8080`) y el token (el
  personal). Montaje paso a paso en [vpn-netbird.md](vpn-netbird.md); resumen para
  programadores en [escalabilidad-remota.md](escalabilidad-remota.md).
- **Otra VPN** (por ejemplo el respaldo `wg-easy`, WireGuard/OpenVPN propia) o un subnet
  router: añadir el rango de origen que vea el proxy a `allowed_networks` **y a `redes_vpn`**;
  si no, desde ahí se aceptaría el token compartido.
- Para endurecer la LAN (p. ej. solo `192.168.18.0/24`), reemplazar la lista en
  `config.yaml` y reiniciar el servicio.
