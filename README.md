# JSConnect-Win-Coverage

Aplicación de escritorio para validar en instantes cobertura y score crediticio de clientes en un call center de un proveedor de internet.

---

## Español

### ¿Qué es?
Aplicación de escritorio para Windows que acelera la validación de clientes. Consulta en milisegundos:
- **Cobertura de servicio** a partir de coordenadas (latitud, longitud).
- **Score crediticio** por documento: DNI (8 dígitos), RUC (11 dígitos) o Carnet de Extranjería (9 caracteres, puede incluir letras).

En lugar de scrapear HTML, replica directamente las llamadas HTTP (JSON) a la API interna del sistema de validación, sin cargar página, sin mapa ni navegador.

### Arquitectura Actual (2026-08-25)
```
┌─────────────┐     LAN/VPN      ┌──────────────┐     HTTPS      ┌─────────────┐
│  25 Agentes │ ◄──────────────► │  Proxy Local │ ◄────────────► │  WinForce   │
│   (.exe)    │  Token compartido │  (PC Oficina)│  1 sesión      │  + Equifax  │
└─────────────┘                  └──────────────┘                └─────────────┘
                                    │
                              winsw service
                              FastAPI + uvicorn
                              Puerto 8080
```
- **Proxy Local (Opción B)**: Decidida tras detectar que WinForce inicia sesión con el SSO de Microsoft (Entra ID) en el navegador, lo que hace inviable un login por máquina.
- ~25 agentes LAN (41 previstos) → 1 proxy → 1-2 sesiones WinForce desde una sola IP → sin riesgo de bloqueo.
- Sesión WinForce (cookie `PHPSESSID`) **solo en la PC del proxy** (Windows Keyring). **Autologin desatendido** (desde 2026-10-28): con la credencial de la cuenta dedicada guardada una vez (consola owner → **Autologin de WinForce → Configurar...**, o la pregunta del final de `install_service.bat`; para técnicos `python -m validator_app.proxy.rotate_creds --guardar-login` en consola de Administrador; queda en el keyring del servicio, nunca en `config.yaml`), el proxy vuelve a entrar solo cuando la sesión muere (Chromium dentro del servicio, la ventana no se ve), con un freno anti-bucle que pausa y avisa si otra persona está usando la cuenta. Renovar a mano sigue disponible: extensión de Chrome (1 clic) o **doble clic en el icono "Renovar sesion WinForce" del Escritorio**. No hay login directo por HTTP (el SSO de Microsoft se completa en un navegador). Detalle: [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md).
- Agentes remotos: la oficina está detrás de CGNAT, así que entran por una VPN **NetBird propia** (WireGuard) en Oracle Cloud Free, cada uno con su **token personal** revocable (ver [vpn.md](vpn.md)).

### Características
- Consulta directa a la API interna (rápido y ligero).
- Entrada de coordenadas en formato `-11.956037627741102, -77.04065381800075`.
- Detección automática del tipo de documento (DNI/RUC/CE).
- Sesión automática: el proxy revalida y recarga la cookie del keyring cuando lleva >120s inactivo, mantiene la sesión viva con un *keepalive* "latido perezoso" (pinga WinForce solo si no hubo tráfico real de los agentes) y **verifica la cookie al arrancar**. Si la sesión muere pese al keepalive (posible tope absoluto ≈ 9.5 h por login, medido una vez; o un login ajeno con la misma cuenta): el owner recibe un **aviso automático** (popup en su escritorio vía tarea programada + toast de la extensión de Chrome), y los agentes reciben un **HTTP 503 claro** ("reintenta en unos minutos") en vez de un error opaco — el proxy no martillea WinForce mientras tanto.
- Credenciales guardadas cifradas con el Administrador de Credenciales de Windows (keyring).
- Sistema de activación por código RSA (solo personal autorizado).
- Botón de actualizaciones contra GitHub Releases.
- Ejecutable único, portable, anclable a la barra de tareas.
- **Nuevo**: Configuración de proxy via GUI (menú ⚙️ Configuración → Configurar Proxy).
- **Mapa y reglas de venta por zona** (página 🗺 **Mapa**): pinta sobre OpenStreetMap la cobertura, el fraude, *Preferente 2* (solo score ≥ 401), los códigos bloqueados, con un círculo de 300 m. Decide **antes de gastar una consulta de score**: código bloqueado → no se vende ni se consulta; el fraude (dentro o a ≤ 300 m) **solo informa** desde 2026-11-03 (deciden el score, la cobertura y WinForce); sin cobertura en el punto pero con cobertura a ≤ 300 m → "extensible" (el asesor confirma). Las capas van **embebidas en el .exe**, así que **solo la cobertura en vivo depende de WinForce**: si falla, la app lo avisa y da igual las condiciones de venta de la zona. Marcar una capa solo la muestra u oculta (la decisión siempre usa todas). El resultado sale en **tres tarjetas** (Cobertura · Zona · Score) con frases cortas; **Ver detalle** muestra el error exacto y lo copia para WhatsApp.
- **Dirección y ficha del cliente** (páginas *Cobertura y Score* y *Mapa*): al poner coordenadas muestra la **dirección** (Geofinder de Equifax vía el proxy; si no está disponible, OpenStreetMap con un aviso de que es aproximada y de que el servicio debe reactivarse) y, al sacar el score, los **datos del documento** (apellidos y nombres, documento, fecha de nacimiento…). Cada dato se copia por separado y hay **Copiar todo** en el orden: apellidos y nombres, documento, nacionalidad y fecha de nacimiento, score, dirección detallada, departamento, provincia y distrito. El Geofinder del proxy requiere `geofinder_basic` en su `config.yaml` (ver [`docs/proxy-config.md`](docs/proxy-config.md)).
- Una sola medida de ventana para todas las páginas y **pantalla completa** (`F11`, `Esc` para salir).

### Requisitos
- **Agentes**: Windows 10 (probado). En Windows 11 con Smart App Control activo, el `.exe` sin firma se bloquea (ver Seguridad y avisos).
- **PC oficina (owner + proxy)**: Windows 10 o **Windows 11 Pro** (probado en 25H2, ver [`actualizacion-windows-11/`](actualizacion-windows-11/README.md)).
- Python 3.12+ (solo para desarrollo; el .exe final no necesita Python).
- **Para proxy (PC oficina)**: Python 3.12+ (producción estandarizada en **3.14.7**, instalado para todos los usuarios y con "Add to PATH"), puerto 8080 libre, permisos de Administrador. Pasos completos con pendrive en [`docs/proxy-deploy.md`](docs/proxy-deploy.md#instalación-con-pendrive).

### Uso (Agentes)
1. Ejecuta `JSConnect-Win-Coverage.exe` (o `python main.py` en desarrollo).
2. Actívalo con el código proporcionado por el encargado.
3. **Primera vez**: Menú **⚙️ Configuración** → **Configurar Proxy** → ingresa la URL del proxy (`http://<IP>:8080`; si escribes solo `IP:puerto` se agrega `http://` sola) + token → Probar conexión → Guardar.
4. Ingresa las coordenadas y/o el documento del cliente — **son independientes**:
   solo coordenadas valida cobertura, solo documento valida score, y ambos hace
   el flujo combinado de siempre (cobertura y, si hay, score).
5. Pulsa **Validar** (o Enter) → resultado de cobertura y/o score al instante. El botón del borrador limpia cada campo.
6. El score se clasifica con la **tabla comercial**: 0-200 MUY ALTO (rojo, "NO SE LE PUEDE VENDER") · 201-400 ALTO (naranja) · 401-600 REGULAR (dorado) · 601-800 BAJO (verde) · 801-999 MUY BAJO (azul). Se muestra el rango (ej. `SCORE: 401 - 500`) con un botón **Copiar** que lo lleva al portapapeles.
7. Página **🗺 Mapa**: pega las coordenadas (o clic derecho en el mapa → "Validar esta ubicación") y, si quieres, un documento. Verás la decisión de la zona y el score mínimo (201, o 401 en Preferente 2); el botón **Consultar score** solo se habilita donde corresponde. `F11` = pantalla completa.

En cualquier momento, **⚙️ Configuración → Activación / Huella de la PC** muestra el estado de activación y la huella de la PC (para pedir un código al encargado). Si aparece "IP no permitida", la IP del agente no está en la lista del proxy: ver [`docs/arquitectura.md`](docs/arquitectura.md) ("Control de acceso al proxy").

### Modo standalone (desarrollo / pruebas / owner — sin proxy)
Si no configuras proxy, la app va directa a WinForce. Como no hay login
directo por HTTP (SSO de Microsoft): Menú **⚙️ Configuración →
Configurar Sesión (standalone)** → pega la cookie `PHPSESSID` de un login manual
en el navegador (F12 → Application → Cookies) → **Probar y guardar**. Se valida
contra WinForce y se guarda cifrada en el keyring. Cuando expire, vuelve a pegarla.
**No usar en todos los agentes a la vez** (riesgo de bloqueo por sesiones concurrentes).

### Desarrollo
```powershell
pip install -r requirements-dev.txt
python -m playwright install chromium   # solo para tools/captura.py
python main.py
python tools/preparar_capas.py          # regenera validator_app/data/capas.json.gz desde datos_capas/
```
Las capas de cobertura/fraude son datos de terceros: `datos_capas/` y `validator_app/data/*.json.gz` están en `.gitignore` y **no se suben** (el repo es público). Sin ellas la app funciona igual, solo que sin mapa de cobertura.

### Build del .exe
```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```
El build incluye `validator_app/proxy/client.py` (cliente proxy) pero **NO** `server.py` (solo corre en PC oficina). Embebe `validator_app/data/capas.json.gz` si existe (si falta, avisa y compila sin capas).

### Consola del owner
La consola gráfica del owner genera códigos de activación, muestra el estado del
proxy local, abre la renovación asistida de WinForce y tiene un botón **Reiniciar
servicio** (pide permiso de administrador con el aviso UAC de Windows; la sesión
WinForce se conserva). Úsalo tras cambiar código o `allowed_networks`. La clave privada **no** se
incluye en los agentes ni se sube al repositorio.

También detecta la IP de LAN de la PC del proxy y muestra **"URL para los
agentes"** lista para copiar (`http://<ip-detectada>:<puerto>`) — evita
configurar por error `localhost` en un agente que corre en otra PC, que falla
con `WinError 10061` (conexión rechazada) porque ahí `localhost` apunta al
propio agente, no al proxy.

**Asesores remotos...** (pie de la consola) crea y revoca el **token personal** de cada
asesor que entra por la VPN. El token se muestra una sola vez, para copiarlo al asesor, y
el asesor lo pone en ⚙ → Configurar Proxy. Desde la VPN el `proxy_token` compartido no
sirve. Cada token tiene un tope de consultas y queda registrado en
`logs/consultas_remotas.jsonl`, sin DNI.

```powershell
python generator/owner_app.py
powershell -ExecutionPolicy Bypass -File build-owner.ps1
```

Para emitir códigos, `generator/private_key.pem` debe existir solo en la estación
autorizada del owner y tener permisos NTFS restringidos. El ejecutable resultante
es `dist/JSConnect-Win-Owner.exe`; copia el PEM como
`dist/private_key.pem` junto a esa aplicación, nunca junto a los `.exe` de
agentes.

Flujo de activación: el agente pulsa **Copiar huella**, el owner pega esa huella
completa en su consola, pulsa **Generar código** y **Copiar**, y el agente usa
**Pegar código** y **Activar**. El código es una firma RSA ligada a esa PC; si se
trunca o se usa en otra máquina, la app muestra una causa específica. La llave
privada se transfiere a la estación oficial por un canal privado, separado de
Git. Este flujo ya fue validado manualmente de extremo a extremo.

### Publicar una versión (Release)
```powershell
powershell -ExecutionPolicy Bypass -File publish-release.ps1
```
**Un solo repo para Windows 10 y 11:** desde el 2026-10-07 este repo incluye la
adaptación a Windows 11 (antes vivía en `W11-JSConnect-Win-Coverage`, ya archivado).
El mismo `.exe` sirve en ambos; el actualizador consulta siempre este repo.
`build.ps1 -RepoName` solo hace falta para un fork de pruebas.
Ver [`actualizacion-windows-11/README.md`](actualizacion-windows-11/README.md) para el detalle de la adaptación.

**La consola owner también se actualiza sola** (desde `v2026.10.07.1`): botón
**Buscar actualizaciones** y aviso al abrir. Compara el hash SHA-256 de su `.exe` con el
del Release. El owner ya instalado (`v2026.10.07`) se reemplaza a mano una sola vez.
El Release se publica con el .exe y su checksum SHA-256. La app detecta la nueva versión resolviendo el commit real al que apunta el tag del Release (vía `GET /commits/{tag}`, no `target_commitish` — ese campo trae la rama, no un SHA) y comparándolo con el embebido en el ejecutable.

**El agente se actualiza al abrir, como Steam** (desde 2026-11-20): antes de la activación busca la
última versión y, si hay una, la descarga, verifica su SHA-256 y se reinstala sola, sin preguntar. Primero
consulta al proxy (`GET /api/version`, que cachea GitHub 10 min para no agotar los 60 consultas/hora por IP)
y, si no responde, a GitHub directo. Sin conexión no bloquea: avisa y deja entrar. Un Release sin checksum
SHA-256 de su `.exe` no se instala. En desarrollo (sin compilar) no hace nada. Los agentes anteriores a esta
versión se actualizan una sola vez a mano desde ⚙ → "Buscar actualizaciones".

### Instalación del Proxy (PC Oficina — una sola vez)
```powershell
# 1. Clonar repo en PC oficina
git clone https://github.com/sys-connectsolutionsjs/JSConnect-Win-Coverage.git
cd JSConnect-Win-Coverage

# 2. Ejecutar como Administrador
.\validator_app\proxy\install_service.bat
```
El instalador:
- Verifica Python 3.12+ e instala dependencias (`requirements-proxy.txt`)
- Descarga `winsw.exe` automáticamente
- Genera `proxy_token` y `admin_key` seguros (auto)
- Crea `config.yaml` (gitignored) e instala servicio `JSWinProxy`
- Prueba `/health` y muestra tokens en consola + guarda en `proxy_token.txt` / `admin_key.txt`

Se puede ejecutar más de una vez: cada paso verifica si ya está hecho y lo salta, y si ya hay tokens pregunta si conservarlos o regenerarlos. La ventana no se cierra sola. La extensión de Chrome solo se instala sola en PC gestionadas (dominio/Azure AD); si no aparece en `chrome://extensions`, el instalador imprime cómo cargarla a mano.

Ver [`docs/proxy-deploy.md`](docs/proxy-deploy.md) para detalles completos, firewall, rotación de credenciales y troubleshooting.

### Seguridad y avisos
- Cada usuario usa su propia credencial del sistema de validación (modo standalone) **O** el proxy centralizado (modo producción).
- **Producción = Proxy Local**: agentes no tienen credenciales WinForce; solo token proxy LAN.
- Sin certificado de firma, Windows SmartScreen pedirá **Más información → Ejecutar de todas formas** la primera vez.
- En **Windows 11 con Smart App Control activo**, los `.exe` sin firma se **bloquean** (sin opción de "ejecutar de todas formas"). Alternativas: correr desde el código (`pythonw main.py`) o firmar el ejecutable. Detalle en [`actualizacion-windows-11/pendientes.md`](actualizacion-windows-11/pendientes.md).
- En Windows 11 las redes nuevas suelen quedar como **Públicas**: el instalador crea la regla de firewall para todos los perfiles, limitada a IP de LAN/Tailscale.
- Repositorio público sin licencia: todos los derechos reservados (ver Licencia).
- **NUNCA en repo**: `config.yaml`, `proxy_token.txt`, `admin_key.txt`, `tokens_agentes.json`, `generator/private_key.pem`, `tools/captura.json`, `tools/js/`, credenciales reales, `datos_capas/`, `validator_app/data/*.json.gz` y la URL del mapa de reglas de venta (`capas_kml_url`, solo en `config.yaml`).

### Licencia
Todos los derechos reservados. Este repositorio no incluye licencia de uso, modificación ni distribución.

### Implementaciones futuras
Ofertas/catálogo de venta · Instalador con auto-actualización · Servidor de activación en línea · Validación por lotes (CSV/Excel) · Historial/CRM básico. Detalle en [`AGENTS.md`](AGENTS.md).

### Documentación técnica (permanente, en `docs/`)
- `arquitectura.md` — Diagrama + decisiones clave + flujo de datos
- `proxy-deploy.md` — Instalación paso a paso PC proxy
- `proxy-config.md` — Configuración agentes (GUI + script masivo)
- `rotacion-credenciales.md` — Proceso rotación WinForce (RDP v1 → VPN v2)
- `escalabilidad-remota.md` — Guía para futuros programadores (VPN + auto-discovery)
- `diagramas/` — 8 diagramas PlantUML (actividad, estados, casos de uso, clases, componentes, despliegue, secuencia y actividad del owner)
- `../actualizacion-windows-11/` — Adaptación de la PC owner/proxy a Windows 11 (2026-10-02): cambios por archivo, verificación, pendientes

---

## English

### What is it?
A Windows desktop application that speeds up customer validation in an internet provider call center. It queries in milliseconds:
- **Service coverage** from coordinates (latitude, longitude).
- **Credit score** by document: DNI (8 digits), RUC (11 digits) or Foreigner Card (9 characters, may include letters).

Instead of scraping HTML, it directly replicates the HTTP (JSON) calls to the provider's internal validation API — no page loading, no map, no browser.

### Current Architecture (2026-08-25)
```
┌─────────────┐     LAN/VPN      ┌──────────────┐     HTTPS      ┌─────────────┐
│  25 Agents  │ ◄──────────────► │  Local Proxy │ ◄────────────► │  WinForce   │
│   (.exe)    │  Shared token    │  (Office PC) │  1 session     │  + Equifax  │
└─────────────┘                  └──────────────┘                └─────────────┘
                                    │
                              winsw service
                              FastAPI + uvicorn
                              Port 8080
```
- **Local Proxy (Option B)**: Decided after discovering WinForce signs in through Microsoft SSO (Entra ID) in the browser, making a login per machine unfeasible.
- 20 LAN agents → 1 proxy → 1-2 WinForce sessions from single IP → no blocking risk.
- WinForce session (`PHPSESSID` cookie) **only on proxy PC** (Windows Keyring). **Unattended autologin** (since 2026-10-28): once the dedicated account's credential is saved (owner console → **Autologin de WinForce → Configurar...**, or the question at the end of `install_service.bat`; for technicians `python -m validator_app.proxy.rotate_creds --guardar-login` in an Administrator console; it lives in the service keyring, never in `config.yaml`), the proxy logs back in by itself when the session dies (Chromium inside the service, its window is not visible), with an anti-loop brake that pauses and alerts if someone else is using the account. Manual renewal is still available: Chrome extension (1 click) or **double-click the "Renovar sesion WinForce" desktop icon**. There is no direct HTTP login (Microsoft SSO completes in a browser). Details: [`docs/rotacion-credenciales.md`](docs/rotacion-credenciales.md).
- Remote agents: the office is behind CGNAT, so they connect through a self-hosted **NetBird** VPN (WireGuard) on Oracle Cloud Free, each with a revocable **personal token** (see [vpn.md](vpn.md)).

### Features
- Direct internal API calls (fast and lightweight).
- Coordinates input as `-11.956037627741102, -77.04065381800075`.
- Automatic document type detection (DNI/RUC/CE).
- Automatic session management: the proxy revalidates and reloads the keyring cookie when idle >120s, keeps the session warm with a "lazy heartbeat" keepalive (it pings WinForce only when agents produced no real traffic), and **verifies the cookie on startup**. If the session dies despite the keepalive (a possible ≈9.5 h absolute cap per login, measured once; or someone else logging in with the same account): the owner gets an **automatic alert** (desktop popup via a scheduled task + Chrome-extension toast), and agents get a **clear HTTP 503** ("retry in a few minutes") instead of an opaque error — the proxy stops hammering WinForce meanwhile.
- Credentials stored encrypted via Windows Credential Manager (keyring).
- Activation-code licensing (authorized staff only).
- Update button against GitHub Releases.
- Single portable executable, pinnable to the taskbar.
- **New**: Proxy configuration via GUI (menu ⚙️ Configuración → Configurar Proxy).
- **Map and per-zone sales rules** (🗺 **Mapa** page): draws coverage, fraud, *Preferente 2* (score ≥ 401 only), blocked codes on OpenStreetMap, with a 300 m circle. It decides **before spending a score query**: blocked code → no sale and no query; fraud (inside or within ≤ 300 m) is **informational only** since 2026-11-03 (score, coverage and WinForce decide); no coverage at the point but coverage within ≤ 300 m → "extensible" (the agent confirms). The layers are **embedded in the .exe**, so **only live coverage depends on WinForce**: if it fails the app says so and still gives the zone's sales conditions. Ticking a layer only shows or hides it (the decision always uses all of them). The result is shown in **three cards** (Coverage · Zone · Score) with short phrases; **Ver detalle** shows the exact error and copies it for WhatsApp.
- **Address and customer card** (*Coverage & Score* and *Map* pages): with coordinates it shows the **address** (Equifax Geofinder through the proxy; if unavailable, OpenStreetMap with a notice that it is approximate and the service must be reactivated) and, after the score, the **document holder data** (names, document, birth date…). Each field copies on its own and **Copy all** follows this order: surnames and names, document, nationality and birth date, score, detailed address, department, province, district. The proxy's Geofinder needs `geofinder_basic` in its `config.yaml` (see [`docs/proxy-config.md`](docs/proxy-config.md)).
- One window size for every page and **full-screen mode** (`F11`, `Esc` to leave).

### Requirements
- **Agents**: Windows 10 (tested). On Windows 11 with Smart App Control on, the unsigned `.exe` is blocked (see Security & notices).
- **Office PC (owner + proxy)**: Windows 10 or **Windows 11 Pro** (tested on 25H2, see [`actualizacion-windows-11/`](actualizacion-windows-11/README.md)).
- Python 3.12+ (development only; the final .exe does not need Python).
- **For proxy (office PC)**: Python 3.12+ (production is standardized on **3.14.7**, installed for all users and added to PATH), port 8080 free, Administrator permissions. Full USB-drive steps in [`docs/proxy-deploy.md`](docs/proxy-deploy.md#instalación-con-pendrive).

### Usage (Agents)
1. Run `JSConnect-Win-Coverage.exe` (or `python main.py` in development).
2. Activate with the code provided by the manager.
3. **First time**: Menu **⚙️ Configuración** → **Configurar Proxy** → enter proxy IP:port + token → Test connection → Save.
4. Enter the coordinates and/or the customer document — **they're independent**:
   coordinates alone check coverage, document alone checks score, and both run
   the usual combined flow (coverage and, if covered, score).
5. Press **Validate** (or Enter) → coverage and/or score results instantly. The eraser button clears each field.
6. The score is classified with the **company table**: 0-200 VERY HIGH risk (red, "CANNOT BE SOLD") · 201-400 HIGH (orange) · 401-600 REGULAR (gold) · 601-800 LOW (green) · 801-999 VERY LOW (dark blue). The range (e.g. `SCORE: 401 - 500`) is shown with a **Copy** button for the clipboard.
7. **🗺 Mapa** page: paste the coordinates (or right-click the map → "Validar esta ubicación") and, optionally, a document. You get the zone decision and the minimum score (201, or 401 in Preferente 2); the **Consultar score** button is only enabled where it applies. `F11` = full screen.

At any time, **⚙️ Configuración → Activación / Huella de la PC** shows the activation status and the PC fingerprint (to request a code from the manager). If "IP no permitida" appears, the agent IP is not in the proxy allow-list: see [`docs/arquitectura.md`](docs/arquitectura.md) ("Control de acceso al proxy").

### Standalone mode (dev / testing / owner — no proxy)
Without a proxy configured, the app talks to WinForce directly. Since
there is no direct HTTP login (Microsoft SSO): menu **⚙️ Configuración →
Configurar Sesión (standalone)** → paste the `PHPSESSID` cookie from a manual
browser login (F12 → Application → Cookies) → **Probar y guardar**. It is
validated against WinForce and stored encrypted in the keyring; re-paste it when
it expires. **Do not use on all the agents at once** (concurrent-session block risk).

### Development
```powershell
pip install -r requirements-dev.txt
python -m playwright install chromium   # only for tools/captura.py
python main.py
python tools/preparar_capas.py          # rebuilds validator_app/data/capas.json.gz from datos_capas/
```
The coverage/fraud layers are third-party data: `datos_capas/` and `validator_app/data/*.json.gz` are in `.gitignore` and are **never pushed** (public repo). Without them the app still works, just without the coverage map.

### Build the .exe
```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```
The build includes `validator_app/proxy/client.py` (proxy client) but **NOT** `server.py` (runs only on office PC). It embeds `validator_app/data/capas.json.gz` when present (if missing it warns and builds without layers).

### Owner console
The owner graphical console generates activation codes, displays the local proxy
state, opens assisted WinForce session renewal, and has a **Reiniciar servicio**
(restart service) button that asks for administrator permission through the Windows
UAC prompt; the WinForce session is preserved. Use it after changing code or
`allowed_networks`. The private key is **not**
included in agent builds and is never committed to the repository.

It also detects the proxy PC's LAN IP and shows a ready-to-copy **"URL para
los agentes"** (`http://<detected-ip>:<port>`) — avoids accidentally setting
`localhost` on an agent running on a different PC, which fails with
`WinError 10061` (connection refused) because `localhost` there points at the
agent itself, not at the proxy.

**Asesores remotos...** (console footer) creates and revokes the **personal token** of each
agent connecting through the VPN. The token is shown once, to copy it to the agent, who
enters it in ⚙ → Configurar Proxy. From the VPN the shared `proxy_token` is rejected. Each
token is rate-limited and logged in `logs/consultas_remotas.jsonl`, with no ID numbers.

```powershell
python generator/owner_app.py
powershell -ExecutionPolicy Bypass -File build-owner.ps1
```

To issue codes, `generator/private_key.pem` must exist only on the authorized
owner workstation with restricted NTFS permissions. The build is written to
`dist/JSConnect-Win-Owner.exe`; copy the PEM as `dist/private_key.pem` beside
that owner application, never with agent `.exe` files.

Activation flow: the agent clicks **Copy fingerprint**, the owner pastes the
complete fingerprint into the owner console, clicks **Generate code** and
**Copy**, and the agent uses **Paste code** and **Activate**. The code is an RSA
signature bound to that PC; truncated codes and codes from another machine get
specific error messages. Transfer the private key to the official owner station
through a private channel, separately from Git. This flow has been manually
validated end to end.

### Publish a release
```powershell
powershell -ExecutionPolicy Bypass -File publish-release.ps1
```
**One repo for Windows 10 and 11:** since 2026-10-07 this repo includes the Windows 11
adaptation (it used to live in `W11-JSConnect-Win-Coverage`, now archived). The same
`.exe` works on both and the updater always checks this repo. `build.ps1 -RepoName`
is only needed for a test fork.
See [`actualizacion-windows-11/README.md`](actualizacion-windows-11/README.md) for the adaptation details.

**The owner console also self-updates** (since `v2026.10.07.1`): **Buscar actualizaciones**
button plus a notice on startup. It compares its `.exe`'s SHA-256 with the one in the
release. An already-installed owner (`v2026.10.07`) must be replaced by hand once.
The release includes the .exe and its SHA-256 checksum. The app detects a new version by resolving the actual commit the release's tag points to (via `GET /commits/{tag}`, not `target_commitish` — that field holds the branch, not a SHA) and comparing it with the one embedded in the executable.

**The agent updates itself on startup, Steam-style** (since 2026-11-20): before activation it looks for
the latest version and, if there is one, downloads it, verifies its SHA-256 and reinstalls itself without
asking. It asks the proxy first (`GET /api/version`, which caches GitHub for 10 min so the 60 requests/hour
per IP limit is not exhausted) and falls back to GitHub directly. With no connection it does not block: it
shows a notice and lets the user in. A release without the `.exe`'s SHA-256 checksum is not installed. Source
(uncompiled) runs do nothing. Agents older than this version update once by hand from ⚙ → "Buscar actualizaciones".

### Proxy Installation (Office PC — one time)
```powershell
# 1. Clone repo on office PC
git clone https://github.com/sys-connectsolutionsjs/JSConnect-Win-Coverage.git
cd JSConnect-Win-Coverage

# 2. Run as Administrator
.\validator_app\proxy\install_service.bat
```
The installer:
- Verifies Python 3.12+ and installs deps (`requirements-proxy.txt`)
- Downloads `winsw.exe` automatically
- Generates secure `proxy_token` and `admin_key` (auto)
- Creates `config.yaml` (gitignored) and installs `JSWinProxy` service
- Tests `/health` and shows tokens in console + saves to `proxy_token.txt` / `admin_key.txt`

It can be run more than once: every step checks whether it is already done and skips it, and if tokens already exist it asks whether to keep or regenerate them. The window never closes by itself. The Chrome extension is only installed automatically on managed PCs (domain/Azure AD); if it does not appear in `chrome://extensions`, the installer prints how to load it manually.

See [`docs/proxy-deploy.md`](docs/proxy-deploy.md) for full details, firewall, credential rotation, and troubleshooting.

### Security & notices
- Each user uses their own validation-system credentials (standalone mode) **OR** the centralized proxy (production mode).
- **Production = Local Proxy**: agents have no WinForce credentials; only LAN proxy token.
- Without a signing certificate, Windows SmartScreen will ask for **More info → Run anyway** on first launch.
- On **Windows 11 with Smart App Control on**, unsigned `.exe` files are **blocked** (no "run anyway"). Options: run from source (`pythonw main.py`) or sign the executable. See [`actualizacion-windows-11/pendientes.md`](actualizacion-windows-11/pendientes.md).
- On Windows 11 new networks are usually **Public**: the installer creates the firewall rule for all profiles, restricted to LAN/Tailscale IPs.
- Public repository with no license: all rights reserved (see License).
- **NEVER in repo**: `config.yaml`, `proxy_token.txt`, `admin_key.txt`, `tokens_agentes.json`, `generator/private_key.pem`, `tools/captura.json`, `tools/js/`, real credentials, `datos_capas/`, `validator_app/data/*.json.gz` and the sales-rules map URL (`capas_kml_url`, only in `config.yaml`).

### License
All rights reserved. This repository carries no license to use, modify or distribute its contents.

### Future implementations
Sales offers/catalog · Installer with auto-update · Online activation server · Batch validation (CSV/Excel) · Basic history/CRM. Details in [`AGENTS.md`](AGENTS.md).

### Technical documentation (permanent, in `docs/`)
- `arquitectura.md` — Diagram + key decisions + data flow
- `proxy-deploy.md` — Step-by-step proxy PC installation
- `proxy-config.md` — Agent configuration (GUI + mass deploy script)
- `rotacion-credenciales.md` — WinForce credential rotation process (RDP v1 → VPN v2)
- `escalabilidad-remota.md` — Guide for future programmers (VPN + auto-discovery)
- `diagramas/` — 8 PlantUML diagrams (activity, state, use cases, classes, components, deployment, sequence and owner activity)
- `../actualizacion-windows-11/` — Windows 11 adaptation of the owner/proxy PC (2026-10-02): changes per file, verification, open items
