# vpn-netbird.md — Runbook: VPN NetBird propia en Oracle Cloud para los asesores remotos

> Runbook paso a paso para el **owner** (2026-12-09). Implementa la decisión de
> [vpn.md](../vpn.md) → "Decisión (2026-12-09)": NetBird propio (edición Community, gratuita) en
> una VM de Oracle Cloud Always Free, con un subdominio de DuckDNS. **Todavía no se ha ejecutado**:
> al hacerlo por primera vez, anotar aquí lo que haya cambiado.
>
> Los comandos de NetBird se confirmaron en <https://docs.netbird.io> el 2026-12-09. NetBird cambia
> rápido: **antes de cada paso, revisar la página oficial enlazada**. Los nombres de los menús de
> Oracle y del panel de NetBird pueden variar un poco entre versiones.
>
> **Nunca van al repo** (es público): la IP pública de la VM, el token de DuckDNS, las setup keys,
> la contraseña del panel, las llaves SSH, las copias de NetBird ni los tokens de los asesores.
> En este documento todo eso aparece como `<marcador>`.

---

## 0. Antes de empezar

**Qué se arma** (detalle y diagrama en [vpn.md](../vpn.md), sección 5.1):

```
 Asesor en casa ──túnel WireGuard (directo o por relay)──► PC del proxy (oficina) :8080
        │                                                        │
        └────── llaves y reglas ──► VM Oracle (central NetBird) ◄┘
```

- La central (en Oracle) solo reparte llaves y reglas. Las consultas van cifradas del asesor al
  proxy; el router de la oficina **no abre ningún puerto** (de hecho no puede: está detrás de
  CGNAT, ver [vpn.md](../vpn.md)).
- Cada asesor remoto solo llega a **un** destino: la PC del proxy, por **TCP 8080**. No ve a los
  otros asesores ni a la LAN de la oficina.
- La VPN no reemplaza a los tokens: desde la VPN el proxy exige el **token personal** de cada
  asesor (el compartido de la oficina responde 401). Ver [arquitectura.md](arquitectura.md).

**Hace falta**:
- Una tarjeta de la empresa (Oracle la pide para verificar identidad; con PAYG y dentro de la cuota
  no cobra).
- Un correo del owner para Oracle, Let's Encrypt y DuckDNS (cuenta de GitHub o Google).
- La PC del owner con Windows 10/11: trae `ssh` y `scp` (cliente OpenSSH) de serie.
- El proxy ya instalado y funcionando en la oficina ([proxy-deploy.md](proxy-deploy.md)).
- La consola owner con el botón **"Asesores remotos..."** en el pie (tokens por asesor, implementado el
  2026-12-09). Hace falta un Release que la incluya: sin ella **no se abre a los asesores** (el piloto del
  paso 11 la necesita).

**Glosario**: VPN, WireGuard, CGNAT, relay, setup key, etc. están explicados en
[vpn.md](../vpn.md), sección 3.

---

## 1. Cuenta de Oracle Cloud, Pay As You Go y alerta de US$1

1. Registrarse en <https://www.oracle.com/cloud/free/>.
   - **Región principal**: una de Sudamérica (Santiago, Bogotá o São Paulo). **No se puede cambiar
     después**, y la cuota gratuita de VMs ARM vive en esa región.
   - Usar un correo de la empresa al que tenga acceso el owner, no uno personal de un asesor.
2. Activar el **doble factor** en la cuenta (menú del perfil → *My profile* → *Multi-factor
   authentication*). Una sola persona con acceso a la consola (ver [vpn.md](../vpn.md), 5.3).
3. **Pasar la cuenta a Pay As You Go (PAYG)**: *Billing & Cost Management* → *Upgrade and Manage
   Payment* → *Upgrade to Pay As You Go*.
   - Por qué: Oracle puede reclamar las VMs "inactivas" de las cuentas solo-gratuitas, y una
     central NetBird casi no usa CPU. En PAYG los recursos *Always Free* siguen costando US$0.
   - Oracle puede hacer una **retención temporal** en la tarjeta al pasar a PAYG, que luego libera.
     Confirmar las condiciones en la página de Oracle al momento de hacerlo.
4. **Alerta de presupuesto de US$1**: *Billing & Cost Management* → *Budgets* → *Create Budget*.
   - Alcance: el compartimento raíz (toda la cuenta). Monto mensual: **1** (USD).
   - Regla de alerta: tipo **gasto real** (*Actual Spend*), umbral **1 %** (= US$0.01), al correo
     del owner. Así avisa apenas aparezca cualquier cobro.
   - Agregar una segunda regla de **gasto previsto** (*Forecast Spend*) al 100 %, por si acaso.
5. Regla de la casa: **no crear nada que no diga "Always Free-eligible"**.

---

## 2. VM Ampere A1 con Ubuntu y IP pública reservada

1. *Compute* → *Instances* → *Create instance*.
   - **Imagen**: *Canonical Ubuntu 24.04* (la versión **aarch64**, con la etiqueta *Always
     Free-eligible*).
   - **Shape**: *Ampere* → `VM.Standard.A1.Flex` con **1 OCPU y 6 GB** de RAM.
     NetBird pide 1 CPU y 2 GB. Usar poco deja cuota libre para una segunda VM (la del simulacro de
     restauración, paso 11), aunque se confirme el recorte a 2 OCPU / 12 GB que mencionan algunas
     fuentes ([vpn.md](../vpn.md), 5.2).
   - **Red**: crear una VCN nueva con su subred **pública** (el asistente lo ofrece).
   - **Llave SSH**: subir la llave pública del owner o descargar el par que genera Oracle y
     guardarlo **fuera del repo** (por ejemplo en `%USERPROFILE%\.ssh\`).
   - **Disco de arranque**: el tamaño por defecto (~47–50 GB) entra en los 200 GB gratuitos.
2. Si sale **"Out of capacity"**: reintentar más tarde, probar otro *Availability Domain* o
   esperar unas horas. Es normal en las regiones populares.
3. **IP pública reservada** (para que no cambie si la VM se reinicia o se recrea):
   - *Networking* → *IP Management* → *Reserved Public IPs* → *Reserve public IP address*.
   - En la VM: *Attached VNICs* → la VNIC → *IPv4 Addresses* → editar la IP privada → *No public
     IP* → guardar; volver a editar → *Reserved public IP* → elegir la reservada.
   - Oracle no cobra las IP públicas mientras estén asignadas; confirmar que la cuenta tenga cupo
     para una reservada.
4. Entrar por SSH desde la PC del owner y dejar el sistema al día:
   ```powershell
   ssh -i $env:USERPROFILE\.ssh\<llave-oracle> ubuntu@<ip-publica-vm>
   ```
   ```bash
   sudo apt update && sudo apt -y upgrade
   sudo timedatectl set-timezone America/Lima
   ```
   Ubuntu ya trae las actualizaciones de seguridad automáticas (`unattended-upgrades`).

---

## 3. Abrir los puertos: Security List **y** `iptables` (la trampa de Oracle)

NetBird necesita **TCP 443** y **UDP 3478** públicos. **TCP 80** no es obligatorio (Traefik saca el
certificado por 443), pero se abre para que `http://` redirija a `https://`.

En Oracle hay **dos firewalls** y hay que abrir los puertos en ambos. Si falta el segundo,
"todo parece bien pero nada conecta".

**3.1 Security List de la VCN** (consola web):
*Networking* → *Virtual Cloud Networks* → la VCN → *Security Lists* (o la pestaña *Security*) →
*Default Security List* → *Add Ingress Rules*. Una regla por fila, todas con *Source CIDR*
`0.0.0.0/0`:

| Protocolo | Puerto destino | Para qué |
|---|---|---|
| TCP | 80 | Redirección a HTTPS |
| TCP | 443 | Panel, API de gestión, señalización y relay |
| UDP | 3478 | STUN (para que los equipos se encuentren directo) |

El puerto 22 (SSH) ya viene abierto. Solo acepta llaves, nunca contraseñas: no cambiar eso.

**3.2 `iptables` de la imagen Ubuntu de Oracle** (por SSH):

La imagen trae una regla `REJECT` al final de la cadena `INPUT`. Las nuevas se insertan **antes**:
```bash
sudo iptables -L INPUT -n --line-numbers
```
Anotar el número de la línea `REJECT` (suele ser la 6) y usarlo en lugar del `6` de abajo:
```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo iptables -I INPUT 6 -p udp --dport 3478 -j ACCEPT
sudo netfilter-persistent save
sudo iptables -L INPUT -n --line-numbers
```
La última lista debe mostrar las tres reglas nuevas **antes** del `REJECT`. `netfilter-persistent
save` las conserva tras reiniciar.

**Comprobación** (después del paso 5, con NetBird ya escuchando), desde la PC del owner:
```powershell
Test-NetConnection <subdominio>.duckdns.org -Port 443
```
`TcpTestSucceeded : True`. UDP no se puede probar así; se ve en el paso 7 con `netbird status -d`.

---

## 4. Subdominio en DuckDNS

1. Entrar a <https://www.duckdns.org> con la cuenta de GitHub o Google de la empresa.
2. Crear el subdominio (por ejemplo `<subdominio>.duckdns.org`; un nombre que no delate a la
   empresa ni al sistema es mejor).
3. En *current ip*, poner la **IP pública reservada** de la VM y pulsar *update ip*. Como la IP es
   fija, no hace falta instalar el actualizador automático de DuckDNS.
4. Comprobar desde la PC del owner:
   ```powershell
   Resolve-DnsName <subdominio>.duckdns.org
   ```
   Debe devolver la IP de la VM.
5. El **token de DuckDNS** (arriba en su página) permite cambiar la IP del subdominio: guardarlo
   como una contraseña, **nunca en el repo**.

> **Importante**: la central NetBird queda atada a este nombre. Si algún día se cambia, todos los
> equipos (proxy y asesores) tienen que volver a registrarse. Las copias del paso 10 solo sirven
> con el **mismo** subdominio.

---

## 5. Instalar NetBird (`getting-started.sh`) y crear el admin local

Fuente: <https://docs.netbird.io/selfhosted/selfhosted-quickstart> (confirmar antes de ejecutar).

1. Docker (con *compose v2*), `jq` y `curl`, por SSH en la VM:
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo apt install -y jq curl
   sudo usermod -aG docker ubuntu
   exit
   ```
   Volver a entrar por SSH (para que valga el grupo `docker`) y comprobar:
   ```bash
   docker compose version
   ```
2. Instalar en una carpeta nueva (el script **no** pisa una instalación existente):
   ```bash
   mkdir -p ~/netbird && cd ~/netbird
   export NETBIRD_DOMAIN=<subdominio>.duckdns.org
   export NETBIRD_LETSENCRYPT_EMAIL=<correo-del-owner>
   curl -fsSL https://github.com/netbirdio/netbird/releases/latest/download/getting-started.sh | bash
   ```
   - Las variables tienen que llegar a `bash`, no a `curl`: por eso van con `export` antes.
   - Si el script pregunta por el *reverse proxy*, elegir la opción por defecto `[0]` (Traefik
     incluido, con certificado automático de Let's Encrypt).
   - Si ofrece componentes extra (el *Reverse Proxy* de NetBird para publicar servicios, CrowdSec),
     **no** activarlos: no se usan y agrandan lo que hay que respaldar.
   - Para una instalación sin preguntas existe `NETBIRD_NON_INTERACTIVE=true` (NetBird v0.77.1 o
     posterior); la primera vez conviene hacerlo con preguntas.
   - Las imágenes de NetBird se publican para ARM64; si el script falla por arquitectura, revisar
     el repositorio oficial antes de seguir.
3. Resultado en `~/netbird`: `docker-compose.yml`, `config.yaml`, `dashboard.env` (y `.env` si el
   script lo genera). **`config.yaml` y `.env` traen secretos**: no copiarlos fuera de la VM salvo
   en la copia cifrada del paso 10.
4. **Crear el admin local ENSEGUIDA**: abrir `https://<subdominio>.duckdns.org`. Redirige a
   `/setup`: correo, nombre y una contraseña larga y única → *Create Account*.
   - `/setup` solo está disponible **mientras no exista ningún usuario**: hasta que el owner cree el
     suyo, cualquiera que adivine el dominio podría hacerse admin. No dejar pasar tiempo entre el
     paso 2 y este.
   - Guardar la contraseña en el gestor de contraseñas del owner.
5. Comprobar que todo corre:
   ```bash
   cd ~/netbird && docker compose ps
   ```

---

## 6. Configurar el panel (antes de conectar cualquier equipo)

Todo en `https://<subdominio>.duckdns.org`, con el admin del paso 5. **Hacerlo en este orden**: la
política "Default" tiene que desaparecer antes de que entre el primer equipo.

**6.1 Borrar la política "Default".**
*Access Control* → *Policies* → `Default` (todos con todos) → borrar. Si queda, los asesores se ven
entre sí y llegan a todos los puertos de la PC del proxy.

**6.2 Crear los grupos** (*Access Control* → *Groups*, o escribiendo el nombre nuevo al armar una
política o una setup key):

| Grupo | Quién entra | Para qué |
|---|---|---|
| `proxy` | Solo la PC del proxy | Destino de la única política |
| `asesores-remotos` | Asesores ya verificados por el owner | Origen de la única política |
| `pendientes` | Equipo recién registrado, todavía sin revisar | **Sin ninguna política**: no llega a nada |

> **Sobre la "aprobación de equipos"**: NetBird tiene un interruptor *Peer approval* (*Settings* →
> *Authentication*), pero **la edición Community no lo incluye**: es solo de NetBird Cloud Business
> o de la licencia Enterprise (confirmado en <https://docs.netbird.io/manage/peers/approve-peers>,
> 2026-12-09). En paneles viejos el interruptor aparece pero no hace nada. En su lugar se usa el
> grupo **`pendientes`**: la setup key de los asesores los mete ahí, y el owner los pasa a
> `asesores-remotos` cuando confirma quién es (paso 8). El efecto es el mismo: nadie llega al proxy
> sin el visto bueno del owner.

**6.3 La única política: `asesores-remotos → proxy` por TCP 8080.**
*Access Control* → *Policies* → *Add Policy*:
- Nombre: `asesores-remotos → proxy`.
- Origen: `asesores-remotos`. Destino: `proxy`.
- Protocolo: **TCP**. Puertos: **8080**. Dirección: solo de origen a destino.
- Sin *posture checks* por ahora.

No crear ninguna otra política, **ni rutas ni *Networks*** (*Network Routes* / *Networks*): sin
ellas ningún asesor llega a la LAN de la oficina.

**6.4 No empujar DNS.**
- *DNS* → *Nameservers*: **no** crear ningún grupo de servidores DNS. En Windows, NetBird no toca
  el DNS del equipo si no hay servidores configurados.
- *DNS* → *DNS Settings*: poner `asesores-remotos` y `pendientes` en **modo no administrado**
  (*disable DNS management* para esos grupos), por si alguien crea servidores DNS más adelante.
- Consecuencia: el asesor llega al proxy por **IP** (`100.x.y.z`), no por nombre. Está bien.

**6.5 Setup keys** (*Settings* → *Setup Keys* → *Create Setup Key*).
Fuente: <https://docs.netbird.io/manage/peers/register-machines-using-setup-keys>.

| Clave | Tipo | Usos | Vence | Grupo automático | Efímera |
|---|---|---|---|---|---|
| `oficina-proxy` | **De un solo uso** (*one-off*) | 1 | 1 día | `proxy` | No |
| `asesores-<mes>` | **Reutilizable** | Los previstos en la tanda (ej. 30) | 30 días | `pendientes` | No |

- La clave se copia **una sola vez**, al crearla: pegarla directo donde se use, no guardarla en
  chats ni correos.
- Una clave vencida deja de servir para nuevos equipos, pero **los ya registrados siguen
  conectados**. Rotarla cada mes (o antes, si se filtra) no molesta a nadie.
- **No** usar *Peers* → *Add Peer* → *Generate Key*: crea una clave de 24 h **sin grupo
  automático**.
- *Ephemeral* desactivado: un equipo efímero se borra solo tras 10 minutos apagado, y el asesor
  tendría que volver a registrarse cada día.

**6.6 Usuarios del panel**: solo el admin del owner. No invitar a nadie más.

---

## 7. PC del proxy: NetBird como servicio de Windows

En la PC de la oficina donde corre el proxy (ver [proxy-deploy.md](proxy-deploy.md)), como
**administrador**.

1. Descargar el instalador oficial: MSI <https://pkgs.netbird.io/windows/msi/x64> (o EXE
   <https://pkgs.netbird.io/windows/x64>). El instalador deja NetBird en `C:\Program Files\NetBird`
   y **registra el servicio de Windows** solo, así que arranca aunque nadie inicie sesión (igual
   que el proxy). Instalación silenciosa: `msiexec /i <archivo>.msi /quiet`.
   Fuente: <https://docs.netbird.io/get-started/install/windows>.
2. Registrar la PC con la clave **de un solo uso**, en PowerShell como administrador:
   ```powershell
   & "$env:ProgramFiles\NetBird\netbird.exe" up --management-url https://<subdominio>.duckdns.org --setup-key <CLAVE-OFICINA-PROXY>
   & "$env:ProgramFiles\NetBird\netbird.exe" status -d
   ```
   `Management: Connected` y `Signal: Connected`. Fuente: <https://docs.netbird.io/get-started/cli>.
3. En el panel (*Peers*): renombrar el equipo a `proxy-oficina`, comprobar que está en el grupo
   `proxy` y **anotar su IP NetBird** (`100.x.y.z`). Esa es la URL que usarán los asesores.
4. Lo que **ya está listo** en el proxy (no hay que tocarlo):
   - `allowed_networks` incluye `100.64.0.0/10` por defecto ([arquitectura.md](arquitectura.md),
     "Control de acceso al proxy").
   - La regla de firewall `JSWinProxy API` (de `install_service.bat`) admite `100.64.0.0/10` con
     perfil *Any*. Comprobarlo:
     ```powershell
     Get-NetFirewallRule -DisplayName 'JSWinProxy API' | Get-NetFirewallAddressFilter
     ```
     `RemoteAddress` debe incluir `100.64.0.0/10`.
   - Con los tokens por asesor (otra tarea), desde la VPN (`redes_vpn`, por defecto
     `100.64.0.0/10`) solo vale el **token personal**: el `proxy_token` compartido responde 401.
5. Reiniciar la PC del proxy **sin iniciar sesión** y comprobar desde la consola del panel que
   `proxy-oficina` vuelve a estar en línea.
6. Si la PC del proxy se cambia por otra (por ejemplo el mini PC, tarea 7d de
   [AGENTS.md](../AGENTS.md)), el equipo nuevo recibe **otra IP NetBird** y cada asesor tendría que
   cambiar la URL en ⚙. Planificarlo junto con esa migración.

---

## 8. Alta de un asesor remoto

**8.1 El asesor** (en su PC, como administrador):
1. Instala NetBird para Windows desde <https://pkgs.netbird.io/windows/msi/x64>.
2. Ejecuta el `.bat` que le pasa el owner (clic derecho → *Ejecutar como administrador*).

Ejemplo de `.bat` (**sin claves reales**: el owner completa los dos `<...>` justo antes de
entregarlo, por un canal privado, y le pide al asesor que lo borre después de usarlo):

```bat
@echo off
rem conectar-vpn-jsconnect.bat - registra esta PC en la VPN de JSConnect (NetBird).
rem Ejecutar con clic derecho > "Ejecutar como administrador". Borrarlo al terminar.
set "NB_URL=https://<subdominio>.duckdns.org"
set "NB_KEY=<SETUP-KEY-ASESORES>"
set "NB_EXE=%ProgramFiles%\NetBird\netbird.exe"

net session >nul 2>&1
if errorlevel 1 (
    echo Ejecuta este archivo como administrador.
    pause
    exit /b 1
)
if not exist "%NB_EXE%" (
    echo Primero instala NetBird: https://pkgs.netbird.io/windows/msi/x64
    pause
    exit /b 1
)

"%NB_EXE%" up --management-url %NB_URL% --setup-key %NB_KEY%
"%NB_EXE%" status
echo.
echo Envia al owner tu nombre y el nombre de esta PC: %COMPUTERNAME%
pause
```

**8.2 El owner**:
1. En el panel (*Peers*), busca el equipo nuevo por el nombre de PC que le mandó el asesor. Está en
   `pendientes`, así que todavía no llega a nada.
2. Lo **renombra** con el nombre del asesor (ej. `asesor-maria-gomez`), le **quita** el grupo
   `pendientes` y le **pone** `asesores-remotos`. Esta es la "aprobación" (ver 6.2).
3. Si no reconoce el equipo: lo **borra**. Si aparecen equipos desconocidos, la setup key se
   filtró: borrarla y crear otra.
4. En la consola owner (`JSConnect-Win-Owner.exe`), botón **"Asesores remotos..."** (pie de la consola): crea el **token
   personal** del asesor. El token se muestra una sola vez: dárselo al asesor por un canal privado.

**8.3 El asesor**, en la app JSConnect: ⚙ → *Configurar Proxy* (ver
[proxy-config.md](proxy-config.md)):
- URL: `http://100.x.y.z:8080` (la IP NetBird de `proxy-oficina`, paso 7.3). Que sea HTTP dentro
  del túnel está bien: WireGuard ya cifra todo.
- Token: **su token personal**, nunca el compartido de la oficina.
- *Probar conexión* → verde → *Guardar*.

**Si no conecta**: `netbird status -d` en la PC del asesor (¿`Connected`? ¿el peer `proxy-oficina`
aparece?), ¿el equipo está en `asesores-remotos` y no en `pendientes`?, ¿el token es el personal? Si
el asesor ya usa **Tailscale** personal, ambos comparten el rango `100.64.0.0/10` y pueden chocar:
se resuelve caso por caso (lo más simple es cerrar Tailscale mientras trabaja).

---

## 9. Baja de un asesor

El mismo día que deja de trabajar:
1. Panel NetBird → *Peers* → su equipo → **borrar**. Pierde la VPN al momento.
2. Consola owner → "Asesores remotos..." → **revocar su token**. Aunque volviera a entrar a la VPN,
   el proxy le respondería 401.
3. Si todavía tenía en su poder una setup key reutilizable vigente (por ejemplo la del `.bat`),
   **borrar esa key** y crear otra para las próximas altas.
4. No hace falta tocar a los demás asesores ni reiniciar nada.

---

## 10. Copias semanales y restauración

La idea ([vpn.md](../vpn.md), 5.4): perder la VM gratuita debe ser **una molestia de una hora, no un
desastre**. Con la copia restaurada en el **mismo subdominio**, los asesores no reinstalan ni
reconfiguran nada: sus equipos se reconectan solos.

Fuente: <https://docs.netbird.io/selfhosted/maintenance/backup> (confirmar antes de usar).

**10.1 En la VM: un usuario solo para las copias y un `cron` semanal.**

Usuario `respaldo`, sin contraseña ni `sudo`, que solo recibe el archivo:
```bash
sudo adduser --disabled-password --gecos "" respaldo
sudo install -d -m 700 -o respaldo -g respaldo /home/respaldo/.ssh
```

Script `/usr/local/sbin/respaldo-netbird.sh` (crearlo con `sudo nano` y pegar):
```bash
#!/bin/bash
set -euo pipefail
cd /home/ubuntu/netbird
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"; docker compose start >/dev/null 2>&1 || true' EXIT
umask 077
docker compose stop
cp docker-compose.yml config.yaml dashboard.env "$TMP"/
if [ -f .env ]; then cp .env "$TMP"/; fi
docker compose cp -a netbird-server:/var/lib/netbird/ "$TMP"/
docker compose start
tar czf /home/respaldo/netbird-backup.tar.gz.tmp -C "$TMP" .
mv /home/respaldo/netbird-backup.tar.gz.tmp /home/respaldo/netbird-backup.tar.gz
chown respaldo:respaldo /home/respaldo/netbird-backup.tar.gz
echo "$(date -Is) copia OK"
```
```bash
sudo chmod 700 /usr/local/sbin/respaldo-netbird.sh
sudo /usr/local/sbin/respaldo-netbird.sh
sudo crontab -e
```
En el `crontab` de root, una línea (sábado 03:00, hora de Lima):
```
0 3 * * 6 /usr/local/sbin/respaldo-netbird.sh >> /var/log/respaldo-netbird.log 2>&1
```
- NetBird se **detiene unos segundos** para copiar la base de datos sin corromperla (lo pide la
  guía oficial). Los túneles ya abiertos siguen funcionando mientras tanto.
- Los certificados de Let's Encrypt no se copian: al restaurar se vuelven a emitir solos.
- Si alguna vez se activa CrowdSec o el *Reverse Proxy* de NetBird, agregar sus archivos y
  volúmenes según la guía oficial.

**10.2 En la PC del owner: una tarea programada que trae la copia por `scp`.**

1. Crear la llave SSH de las copias (Enter dos veces: sin frase, para que la tarea corra sola):
   ```powershell
   New-Item -ItemType Directory -Force "$env:USERPROFILE\respaldos-vpn" | Out-Null
   ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\respaldo_netbird" -C "respaldo-netbird"
   Get-Content "$env:USERPROFILE\.ssh\respaldo_netbird.pub"
   ```
   Pegar esa línea pública en la VM:
   ```bash
   sudo nano /home/respaldo/.ssh/authorized_keys
   sudo chown respaldo:respaldo /home/respaldo/.ssh/authorized_keys
   sudo chmod 600 /home/respaldo/.ssh/authorized_keys
   ```
2. Primera conexión a mano (acepta la huella del servidor y prueba la llave):
   ```powershell
   scp -i "$env:USERPROFILE\.ssh\respaldo_netbird" respaldo@<subdominio>.duckdns.org:netbird-backup.tar.gz "$env:USERPROFILE\respaldos-vpn\prueba.tar.gz"
   ```
3. Script `%USERPROFILE%\respaldos-vpn\traer-respaldo.ps1` (guarda las 8 últimas copias):
   ```powershell
   $destino = Join-Path $env:USERPROFILE "respaldos-vpn"
   $llave = Join-Path $env:USERPROFILE ".ssh\respaldo_netbird"
   $archivo = Join-Path $destino ("netbird-backup-" + (Get-Date -Format "yyyy-MM-dd") + ".tar.gz")
   scp -i $llave -o BatchMode=yes "respaldo@<subdominio>.duckdns.org:netbird-backup.tar.gz" $archivo
   if ($LASTEXITCODE -ne 0) { exit 1 }
   Get-ChildItem $destino -Filter "netbird-backup-*.tar.gz" |
       Sort-Object Name -Descending | Select-Object -Skip 8 | Remove-Item
   ```
4. Registrar la tarea (domingo 09:00; si la PC estaba apagada, corre al encenderla):
   ```powershell
   $accion = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$env:USERPROFILE\respaldos-vpn\traer-respaldo.ps1`""
   $disparo = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 9am
   $ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable
   Register-ScheduledTask -TaskName "JSConnect respaldo VPN" -Action $accion -Trigger $disparo -Settings $ajustes
   ```
5. **Cuidado con las copias**: traen las llaves de cifrado de NetBird y la lista de equipos. Se
   quedan en `%USERPROFILE%\respaldos-vpn` (no en `Documentos`, que OneDrive puede sincronizar),
   **nunca en el repo**. Una copia extra en un pendrive o en un Drive de la empresa, solo dentro de
   un `.zip` cifrado con contraseña.
6. **Revisión mensual**: que haya una copia de cada domingo y que `tar -tzf <archivo>` liste
   `config.yaml` y la carpeta `netbird/`.

**10.3 Restaurar en una VM nueva** (~1 hora). Fuente: la misma guía oficial.
1. Crear la VM y abrir los puertos (pasos 2 y 3). Instalar Docker y `jq` (paso 5.1).
   **No** ejecutar `getting-started.sh`: generaría secretos nuevos y los equipos no se
   reconectarían.
2. Apuntar el **mismo** subdominio de DuckDNS a la IP nueva (paso 4). Sin el mismo nombre, todos
   tendrían que registrarse otra vez.
3. Subir la copia más reciente desde la PC del owner:
   ```powershell
   scp -i $env:USERPROFILE\.ssh\<llave-oracle> "$env:USERPROFILE\respaldos-vpn\netbird-backup-<fecha>.tar.gz" ubuntu@<ip-nueva>:
   ```
4. En la VM nueva:
   ```bash
   cd ~
   mkdir -p netbird backup
   tar xzf netbird-backup-<fecha>.tar.gz -C backup
   cd netbird
   cp ../backup/docker-compose.yml ../backup/config.yaml ../backup/dashboard.env .
   if [ -f ../backup/.env ]; then cp ../backup/.env .; fi
   docker compose create netbird-server
   docker compose cp -a ../backup/netbird/. netbird-server:/var/lib/netbird/
   docker compose up -d
   ```
5. Comprobar: entrar al panel con el mismo admin, ver la lista de equipos, `netbird status` en la
   PC del proxy (`Connected`), y una consulta de un asesor. Los equipos pueden tardar unos minutos
   en reconectarse; si alguno no lo hace, en esa PC: `netbird down` y `netbird up` (sin clave).
6. Volver a crear el usuario `respaldo`, el script y el `cron` (10.1), y borrar la VM vieja si
   todavía existe.

**10.4 Si Oracle reclama la VM.**

| Qué pasó | Qué hacer |
|---|---|
| La VM aparece **detenida** (reclamo por inactividad) | Encenderla desde la consola: los datos siguen ahí. Confirmar que la cuenta sigue en PAYG. |
| La VM fue **borrada** | Restaurar en una VM nueva de Oracle (10.3). |
| Sin capacidad en Oracle, o la **cuenta cerrada** | Restaurar en un VPS barato (~US$4–6 al mes, x86 o ARM; [vpn.md](../vpn.md), 5.8) con el mismo procedimiento. |

Mientras la central está caída: los asesores de la **oficina no se ven afectados** (van por la LAN);
los remotos con túnel ya abierto pueden seguir un rato, pero nadie nuevo entra
([vpn.md](../vpn.md), 5.7).

**10.5 Mantenimiento mensual** (fuente: <https://docs.netbird.io/selfhosted/maintenance/upgrade>):
1. Hacer una copia a mano (`sudo /usr/local/sbin/respaldo-netbird.sh`) y leer las notas de versión
   de NetBird.
2. Actualizar:
   ```bash
   cd ~/netbird
   docker compose pull netbird-server dashboard
   docker compose up -d --force-recreate netbird-server dashboard
   ```
3. **Nunca** `docker compose down -v` (borra los volúmenes, es decir, la red entera). Volver a
   ejecutar `getting-started.sh` **no** es una actualización.
4. Revisar que en Oracle el gasto siga en US$0.00.

---

## 11. Piloto: la PC del proxy y 2 asesores durante una semana

Antes de abrir a los 25+ remotos. Requisitos: pasos 1–10 hechos y el botón "Asesores remotos..." de la
consola owner disponible.

Para las pruebas con `curl`, pedir el token sin que quede en el historial ni en pantalla:
```powershell
$t = Read-Host "Token"
curl.exe -s -o NUL -w "%{http_code}`n" -H "X-Proxy-Token: $t" http://100.x.y.z:8080/api/version
```

**Checklist de verificación** (marcar en cada asesor del piloto):

- [ ] `netbird status -d` en el asesor: `Management` y `Signal` en `Connected`; el peer
      `proxy-oficina` aparece conectado (anotar si es directo, *P2P*, o por *relay*).
- [ ] Recién registrado (en `pendientes`): `Test-NetConnection 100.x.y.z -Port 8080` → `False`.
- [ ] Ya en `asesores-remotos`: `Test-NetConnection 100.x.y.z -Port 8080` → `True`.
- [ ] ⚙ → *Probar conexión* en verde, y una **consulta real** (DNI de prueba) responde bien
      (HTTP **200** en el proxy).
- [ ] `curl` con el **token personal** → `200`.
- [ ] `curl` con el **token compartido** de la oficina desde la VPN → `401` ("Desde fuera de la
      oficina se necesita tu token personal de asesor").
- [ ] `curl` sin token o con uno inventado → `401`.
- [ ] Solo llega al 8080: `Test-NetConnection 100.x.y.z -Port 445` y `-Port 3389` → `False`.
- [ ] No llega al otro asesor: `Test-NetConnection <IP-NetBird-del-otro-asesor> -Port 445` y un
      `ping` a esa IP → fallan.
- [ ] No llega a la LAN de la oficina: `netbird status -d` no muestra rutas ni *Networks*, y una IP
      de la LAN de la oficina (ej. la de otra PC de la oficina) no responde.
- [ ] La consulta del asesor queda en el registro del proxy, con su nombre (ver consola owner,
      "Asesores remotos").
- [ ] Revocar el token de un asesor de prueba → su siguiente consulta da `401`. Crearle uno nuevo.
- [ ] Borrar y volver a registrar un equipo de prueba (alta y baja completas, pasos 8 y 9).
- [ ] Reiniciar la PC del proxy **sin iniciar sesión** → los asesores vuelven a consultar.
- [ ] Los asesores de la oficina (LAN) siguen igual durante toda la semana.
- [ ] El domingo llegó la copia a `%USERPROFILE%\respaldos-vpn`, y `tar -tzf` la lista bien.
- [ ] **Simulacro de restauración** (mientras solo hay 3 equipos, molesta poco): restaurar la copia
      en una segunda VM A1 (10.3), apuntar DuckDNS a ella, comprobar que los 3 equipos se
      reconectan solos, y borrar la VM vieja. Anotar cuánto tardó.
- [ ] Oracle: gasto **US$0.00** al final de la semana y la alerta de presupuesto configurada.

**Al terminar el piloto**: anotar en este documento lo que cambió respecto a lo escrito, y recién
entonces hacer el despliegue gradual al resto (tandas de 5–10 asesores, con una setup key por
tanda).

---

## Fuentes

Consultadas el 2026-12-09:
- NetBird, instalación self-hosted (quickstart): <https://docs.netbird.io/selfhosted/selfhosted-quickstart>
- NetBird, copias y restauración: <https://docs.netbird.io/selfhosted/maintenance/backup>
- NetBird, actualización: <https://docs.netbird.io/selfhosted/maintenance/upgrade>
- NetBird, setup keys: <https://docs.netbird.io/manage/peers/register-machines-using-setup-keys>
- NetBird, aprobación de equipos (no incluida en Community): <https://docs.netbird.io/manage/peers/approve-peers>
- NetBird, cliente Windows: <https://docs.netbird.io/get-started/install/windows>
- NetBird, CLI (`netbird up`): <https://docs.netbird.io/get-started/cli>
- NetBird, DNS: <https://docs.netbird.io/manage/dns>
- Oracle, recursos Always Free: <https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm>
- Análisis completo de alternativas, costos y riesgos: [vpn.md](../vpn.md)
