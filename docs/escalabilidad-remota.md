# Escalabilidad a Agentes Remotos

> Guía para futuros programadores: cómo extender la arquitectura a agentes fuera de la LAN.
>
> **Actualizado el 2026-12-09**: la VPN elegida es **NetBird propio en Oracle Cloud Always Free**
> (antes esta guía hablaba de Tailscale). El porqué de la decisión está en
> [`../vpn.md`](../vpn.md) → "Decisión (2026-12-09)" y el paso a paso para el owner, en
> [`vpn-netbird.md`](vpn-netbird.md). Esta guía resume lo que un programador necesita saber.

---

## Situación Actual (2026-12-09)

| Métrica | Valor |
|---------|-------|
| Agentes | ~50; más de 25 remotos con **PC personal**; se esperan 100–200 |
| Proxy | 1 (PC fija oficina) |
| Red de la oficina | Detrás de **CGNAT** de Win (sin IPv4 ni IPv6 pública): no recibe conexiones desde internet |
| Autenticación | LAN: token compartido + IP en `allowed_networks`. VPN: **token personal por asesor** (en desarrollo) |
| Credenciales WinForce | Solo en keyring PC proxy |
| Acceso owner | RDP a PC proxy |

---

## Objetivo Futuro

Soportar **N agentes remotos** (home office, vendedores en campo, otras sedes) **sin cambiar la
arquitectura del proxy**: el proxy sigue siendo uno, en la oficina, y la sesión de WinForce no sale
de ahí.

Cada agente remoto sigue necesitando activación por huella. El código lo emite la
consola del owner; `private_key.pem` nunca se distribuye a agentes, proxies
secundarios ni repositorios.

---

## Solución Elegida: VPN NetBird propia + Mismo Proxy

### Por qué una VPN propia (y por qué NetBird)

- **El CGNAT manda**: como la oficina no puede recibir conexiones, hace falta un punto de encuentro
  **afuera**, al que la PC del proxy y los asesores se conectan de salida. Eso descarta WireGuard en
  el router, el reenvío de puertos, mTLS directo y abrir el proxy a internet.
- **Presupuesto US$0 con 100–200 usuarios**: descarta Tailscale (gratis solo 6 usuarios, no
  comercial; de pago ~US$8 por usuario), NetBird Cloud y Cloudflare Access pasados los 50.
- **El proxy no se publica en internet**: descarta Cloudflare Tunnel como opción principal.
- **Panel oficial** para altas, bajas y reglas: por eso NetBird y no Headscale.
- Comparación completa, costos y riesgos: [`../vpn.md`](../vpn.md).

| Opción | Escalabilidad | Seguridad | Mantenimiento | Costo |
|--------|---------------|-----------|---------------|-------|
| **NetBird propio en Oracle Free (elegida)** | ✅ Sin límite de usuarios (Community) | ✅ WireGuard, políticas por grupo, proxy fuera de internet | ⚠️ Una VM Linux: actualizar al mes y revisar copias | US$0 |
| Headscale propio en Oracle Free | ✅ | ✅ | ⚠️ Sin panel oficial (comandos + archivo ACL) | US$0 |
| Cloudflare Tunnel | ✅ | ⚠️ Proxy publicado en internet; todo depende del token | ✅ Casi nulo | ~US$12/año (dominio); Access gratis solo ≤50 |
| Tailscale / NetBird Cloud de pago | ✅ | ✅ | ✅ Nulo | ~US$300–1,600/mes |
| AnyDesk / TeamViewer | ❌ Manual 1-a-1 | ⚠️ Acceso remoto completo | ❌ No automatizable | $ |
| API pública en VPS | ✅ Escalable | ❌ Superficie ataque | ⚠️ Hosting + hardening | $ |

**Decisión** (2026-12-09): **NetBird Community** en una VM ARM de Oracle Cloud Always Free, con un
subdominio de DuckDNS. Plan B: la misma instalación en un VPS de ~US$5 al mes; respaldo si NetBird
pesa demasiado: `wg-easy` ([`../vpn.md`](../vpn.md)).

**A diferencia de lo que se planeaba con Tailscale, sí hay cambios de código**: con PCs personales,
el token compartido terminaría filtrándose. Desde la VPN el proxy exige un **token por asesor**,
revocable, con límite de consultas y registro (ver "VPN y lista de IP permitidas" más abajo).

### Cómo queda
```
 Asesor en casa ──túnel WireGuard (directo o por relay)──► PC del proxy (oficina) :8080
        │                                                        │
        └────── llaves y reglas ──► VM Oracle (central NetBird) ◄┘
```
- La central (panel, gestión, señalización, relay, STUN) solo coordina; las consultas van cifradas
  del asesor al proxy.
- Grupos en el panel: `proxy`, `asesores-remotos` y `pendientes` (sin políticas: sustituye a la
  "aprobación de equipos", que **no** viene en la edición Community).
- **Una sola política**: `asesores-remotos → proxy`, TCP 8080. La política "Default" (todos con
  todos) se borra. Sin rutas ni *Networks*: nadie llega a la LAN de la oficina ni a otro asesor.
- DNS no administrado en los equipos de los asesores: se llega al proxy por su IP NetBird
  `100.x.y.z`.

---

## Implementación Paso a Paso (Para Futuro Dev)

El runbook completo, con comandos, es [`vpn-netbird.md`](vpn-netbird.md). Resumen:

### 1. Central NetBird en Oracle (una vez)
- Cuenta de Oracle en *Pay As You Go* con alerta de presupuesto de US$1; VM Ampere A1 con Ubuntu e
  IP pública reservada; TCP 80/443 y UDP 3478 abiertos en la *Security List* **y** en `iptables`;
  subdominio DuckDNS; `getting-started.sh` con `NETBIRD_DOMAIN`; admin local creado enseguida.
- Copias semanales de los datos de NetBird a la PC del owner (`scp`). Restaurarlas en una VM nueva
  con el **mismo subdominio** reconecta a todos sin tocar las PCs.

### 2. NetBird en la PC del proxy
```powershell
# En PC proxy (como Admin), con el MSI oficial ya instalado (registra el servicio de Windows)
& "$env:ProgramFiles\NetBird\netbird.exe" up --management-url https://<subdominio>.duckdns.org --setup-key <CLAVE-OFICINA-PROXY>
& "$env:ProgramFiles\NetBird\netbird.exe" status -d   # Management y Signal: Connected
```
- Clave de **un solo uso** con grupo automático `proxy`. En el panel, renombrar el equipo a
  `proxy-oficina` y **anotar su IP NetBird** (`100.x.y.z`): es la URL de los remotos.
- NetBird corre como **servicio de Windows**: sigue conectado sin que nadie inicie sesión (24/7).
  Los equipos registrados con setup key no dependen del vencimiento de sesión de NetBird (*peer login
  expiration*, que aplica a los registrados con SSO); comprobarlo en *Settings* → *Authentication*.
- **No abrir el puerto 8080 en el router** (además, el CGNAT no lo permite) ni agregar la IP pública
  a `allowed_networks`. `/admin/*` sigue siendo solo loopback.
- Host 24/7 (plan "Proxy 24/7", [`PlanesAprobados.md`](../PlanesAprobados.md)): plan de energía sin
  suspensión (`install_service.bat` → `[ENERGIA]`), encendido automático tras corte de luz (BIOS) y horas activas de Windows
  Update; el autologin del proxy se encarga de la sesión de WinForce.
- Si el proxy se muda a otra PC (mini PC, tarea 7d de [`AGENTS.md`](../AGENTS.md)), el equipo nuevo
  recibe **otra IP NetBird** y los remotos tienen que cambiar la URL: planificarlo con esa migración.

### 3. NetBird en cada PC remota
- El asesor instala el MSI oficial de NetBird y ejecuta (como administrador) el `.bat` que le pasa
  el owner, con `netbird up --management-url ... --setup-key ...` (clave reutilizable, con
  vencimiento, grupo automático `pendientes`).
- El owner reconoce el equipo en el panel, lo pasa de `pendientes` a `asesores-remotos` y le crea
  su **token personal** en la consola owner (panel "Asesores remotos").
- Baja: borrar el equipo en el panel y revocar su token.

### 4. Verificar Conectividad
```powershell
# Desde la PC remota (100.x.y.z = IP NetBird de proxy-oficina)
Test-NetConnection 100.x.y.z -Port 8080        # True
curl.exe http://100.x.y.z:8080/health          # {"status":"ok",...}
$t = Read-Host "Token"                          # token personal, sin dejarlo en el historial
curl.exe -s -o NUL -w "%{http_code}`n" -H "X-Proxy-Token: $t" http://100.x.y.z:8080/api/version   # 200
```
Con el token **compartido** de la oficina, la misma llamada da `401`. Otros puertos del proxy
(445, 3389) y las IP de otros asesores no responden. Checklist completo del piloto en
[`vpn-netbird.md`](vpn-netbird.md), paso 11.

### 5. Configurar Agentes Remotos
- ⚙ → *Configurar Proxy* ([`proxy-config.md`](proxy-config.md)).
- URL proxy: `http://100.x.y.z:8080` (IP NetBird, no LAN). HTTP dentro del túnel está bien:
  WireGuard ya cifra.
- Token: **el personal del asesor**, nunca el compartido de la LAN.
- Keyring: `JSWinClient`/`proxy_url` = `http://100.x.y.z:8080`.

**Resultado**: para la app, el agente remoto funciona igual que uno de la LAN; para el proxy, cada
consulta remota queda atada a un asesor con nombre, que se puede cortar sin tocar a los demás.

---

## VPN y lista de IP permitidas (`allowed_networks`)

`/api/*` exige IP de origen en `allowed_networks` **y** `X-Proxy-Token`. Por defecto:
`192.168.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12`, `100.64.0.0/10`; loopback siempre.

- **NetBird**: los equipos llegan con IP de `100.64.0.0/10` → ya permitido, sin cambios. La
  regla de firewall `JSWinProxy API` (de `install_service.bat`) también admite ese rango.
- **`redes_vpn`** (por defecto `100.64.0.0/10`, en `config.yaml`): desde esas redes el proxy
  **solo acepta tokens personales de asesor** (`tokens_agentes.json`, creados y revocados desde la
  consola owner); el `proxy_token` compartido responde 401. Así, un token compartido filtrado no
  sirve fuera de la oficina. Los tokens personales tienen límite por minuto y por día
  (`limite_consultas_minuto`, `limite_consultas_dia`; 429 al pasarse) y cada consulta remota queda
  registrada. *(En desarrollo el 2026-12-09; ver [`arquitectura.md`](arquitectura.md) cuando se
  documente.)*
- **Otra VPN** (`wg-easy`, WireGuard/OpenVPN propio, subnet router): añadir su rango a
  `allowed_networks` **y a `redes_vpn`** en `config.yaml`, y reiniciar el servicio
  (`Restart-Service JSWinProxy`). Ejemplo: el `10.8.0.0/24` de `wg-easy` ya entra en
  `allowed_networks` por `10.0.0.0/8`, pero sin agregarlo a `redes_vpn` aceptaría el token
  compartido.
- **Diagnóstico**: el error 403 dice `IP no permitida: <ip>`; esa es la IP a permitir
  si es legítima.
- **No** agregar las IP públicas de la oficina (salida NAT): el proxy nunca las ve y
  sería abrir el sistema a Internet. Ver [`docs/arquitectura.md`](arquitectura.md), "Control de acceso".

---

## Provisionamiento Administrado

### Endpoint Ya Preparado en Proxy
```
GET /admin/config  (requiere X-Admin-Key, y solo responde desde la propia PC del proxy)
```
> **Limitación actual (2026-10-07):** `/admin/*` rechaza (403) cualquier conexión que no
> venga de loopback, aunque la clave sea correcta. Para provisionar agentes remotos hay
> que **cambiar esa restricción en el servidor** (p. ej. permitir la red VPN con la
> clave); no basta con configurar DNS o VPN.
>
> **Con los tokens por asesor (2026-12-09)** este endpoint no sirve para los remotos: devuelve el
> token **compartido**, que desde la VPN se rechaza. El token de un remoto se crea en la consola
> owner, uno por asesor.

Respuesta:
```json
{
  "proxy_url": "http://100.64.12.34:8080",
  "token": "a1b2c3d4e5f6...",
  "timeouts": {"connect": 5, "read": 30},
  "version": "dev"
}
```

### Cliente disponible (no funciona remotamente hoy: ver la limitación de arriba)
```python
# validator_app/proxy/client.py
@classmethod
def from_discovery(cls, discovery_url: str = "http://proxy.oficina.local:8080/admin/config") -> "ProxyClient":
    resp = httpx.get(discovery_url, timeout=5)
    resp.raise_for_status()
    cfg = resp.json()
    return cls(base_url=cfg["proxy_url"], token=cfg["token"], timeout=cfg["timeouts"]["read"])
```

`/admin/config` devuelve el token en claro. No debe exponerse a agentes como un
endpoint público; una herramienta de IT puede usarlo con `X-Admin-Key` y guardar
la URL/token en el keyring del usuario.

### DNS Interno (descartado por ahora)
- NetBird podría dar un nombre al proxy (DNS de la VPN), pero se decidió **no administrar el DNS**
  de las PCs personales de los asesores, para no alterarlas. Los remotos usan la IP NetBird.
- La IP NetBird de un equipo es estable mientras no se vuelva a registrar (y se conserva al
  restaurar una copia de la central). Si cambia (otra PC de proxy), hay que actualizar la URL en
  cada agente remoto: es otra razón para la idea de que el agente lea URL y token de un archivo
  (tarea 7 de [`AGENTS.md`](../AGENTS.md)).

---

## Múltiples Proxies (High Availability / Load Balancing)

Cuando la carga crezca (>100 agentes) o quieran redundancia:

### Arquitectura
```
                    ┌─────────────┐
                    │  Load Balancer  │ (nginx/HAProxy, dentro de la VPN)
                    │  proxy.oficina.local │
                    └──────┬──────┘
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
      ┌─────────┐    ┌─────────┐    ┌─────────┐
      │ Proxy 1 │    │ Proxy 2 │    │ Proxy 3 │
      │(PC Ofic)│    │(PC Resp)│    │(Cloud VM)│
      └────┬────┘    └────┬────┘    └────┬────┘
           │              │              │
           └──────────────┼──────────────┘
                          ▼
                   ┌─────────────┐
                   │  WinForce   │
                   │ (1 cuenta)  │
                   └─────────────┘
```

### Requisitos
1. **Session affinity** (sticky sessions) O **session store compartido** (Redis)
   - Opción A: LB con sticky sessions (cookie `PHPSESSID` → mismo proxy)
   - Opción B: Proxies comparten cookies via Redis (complejo, WinForce no soporta multi-session bien)
2. **Token compartido** igual en todos los proxies, y el mismo `tokens_agentes.json` (tokens por
   asesor) replicado
3. **Credenciales WinForce** → solo en **UNO** proxy (el "master"); otros hacen forward interno
   - O más simple: solo 1 proxy activo (activo-pasivo), failover manual
4. En NetBird, todos los proxies van en el grupo `proxy` (la política ya los cubre)

### Configuración Proxy Múltiple (config.yaml)
```yaml
# Proxy master (habla con WinForce)
proxy_token: "shared-token"
admin_key: "admin-key-1"
win_keyring_service: "JSWinProxy"
is_master: true

# Proxy replicas (forward a master)
proxy_token: "shared-token"
admin_key: "admin-key-2"
win_keyring_service: "JSWinProxy"
is_master: false
master_url: "http://100.64.12.34:8080"  # IP NetBird del master
```

---

## Métricas y Observabilidad (Preparado)

### Prometheus Metrics (Descomentar en `server.py`)
```python
# En server.py, descomentar:
from prometheus_client import Counter, Histogram, generate_latest

REQUEST_COUNT = Counter('proxy_requests_total', 'Total requests', ['endpoint', 'status'])
REQUEST_LATENCY = Histogram('proxy_request_duration_seconds', 'Request latency', ['endpoint'])

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### Dashboards Grafana Sugeridos
- Requests/sec por endpoint (/api/cobertura, /api/score)
- Latencia p50/p95/p99
- Error rate (4xx, 5xx)
- Sesión WinForce age (cuándo hará auto-relogin)
- Agentes activos (unique IPs / hora; en remotos, por token de asesor)

---

## Checklist para Futuro Dev (Cuando Pidan Agentes Remotos)

- [ ] Tokens por asesor, límite y registro funcionando en el proxy y en la consola owner
- [ ] Central NetBird en Oracle según [`vpn-netbird.md`](vpn-netbird.md) (pasos 1–6), con la política
      "Default" borrada y solo `asesores-remotos → proxy` por TCP 8080
- [ ] Copias semanales llegando a la PC del owner (paso 10)
- [ ] NetBird como servicio en la PC proxy; IP NetBird anotada (paso 7)
- [ ] Verificar `curl http://<ip-netbird>:8080/health` desde una PC remota
- [ ] Configurar el agente remoto con la IP NetBird + **su token personal**
- [ ] Piloto de una semana con 2 asesores (paso 11): 200 con token personal, 401 con el compartido,
      sin acceso a la LAN ni a otros asesores
- [x] Documentar en [`README_PROXY.md`](../README_PROXY.md) sección "Agentes Remotos (VPN NetBird)"
      (2026-12-09)
- [ ] Escalar a N PCs, por tandas

---

## Lo Que NO Hay Que Hacer

| ❌ No Hacer | Por Qué |
|-------------|---------|
| Exponer proxy en internet público (puerto 8080 en router) | Superficie de ataque, credenciales WinForce en riesgo (y el CGNAT tampoco lo permite) |
| Crear API pública en VPS separada | Doble mantenimiento, credenciales en la nube, costo |
| Usar AnyDesk/TeamViewer para "conectar agentes remotos" | No escala, manual, seguridad cuestionable |
| Dar credenciales WinForce a agentes remotos | Rompe modelo de seguridad; rotación cada 1-2 meses imposible |
| Hardcodear IP proxy en .exe agentes | Impide migración, failover, DNS |
| Dar el token compartido a los remotos | Se filtra en PCs personales; desde la VPN se rechaza (401) |
| Dejar la política "Default" de NetBird o crear rutas a la LAN | Los asesores se verían entre sí y llegarían a la red de la oficina |
| Subir al repo setup keys, la IP de la VM, el token de DuckDNS o las copias de NetBird | El repo es público |

---

## Referencias

- [`../vpn.md`](../vpn.md) — Alternativas evaluadas y decisión de la VPN
- [`vpn-netbird.md`](vpn-netbird.md) — Runbook de NetBird en Oracle (owner)
- [`docs/arquitectura.md`](arquitectura.md) — Diagrama y decisiones base
- [`docs/proxy-deploy.md`](proxy-deploy.md) — Instalación proxy (base para réplicas)
- `validator_app/proxy/client.py` — `ProxyClient.from_discovery()`
- `validator_app/proxy/server.py` — `GET /admin/config`, `verify_proxy_token` (`redes_vpn`)
- NetBird docs: https://docs.netbird.io
