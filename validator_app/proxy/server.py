"""Servidor Proxy FastAPI para JSConnect Win Coverage.

Endpoints:
- POST /api/cobertura  {lat, lon} -> CoberturaResponse
- POST /api/score      {tipo_doc, num_doc, lat, lon, cobertura?} -> ScoreResponse
- GET  /api/capas       ?version= -> reglas de venta por zona (poligonos) + version
- GET  /api/version     -> ultimo Release del agente (cache 10 min; evita agotar la API de GitHub)
- GET  /health        -> {status, version, session_age, logged_in, session_alive}
- GET  /admin/config   -> {proxy_url, token, timeouts} (auto-discovery)
- POST /admin/login    {php_sessid} -> inyecta y valida cookie de sesion WinForce
- POST /admin/rotar    {php_sessid} -> rota la cookie de sesion WinForce
- GET  /admin/status   -> {logged_in, session_age, creds_updated, session_alive}
- POST /local/credenciales {usuario, password} -> credencial del autologin (keyring)

Nota: no hay login programatico por HTTP: WinForce usa el SSO de Microsoft
(ver anotaciones.md). La cookie PHPSESSID sale de un login en navegador: el del
owner (extension, /admin/login, /admin/rotar) o el autologin desatendido del
propio proxy (autologin.py, Chromium sin ventana) cuando la sesion muere.

Auth:
- /api/*      -> X-Proxy-Token header + IP en allowed_networks
- /admin/*    -> X-Admin-Key header + solo desde 127.0.0.1 (el admin key expone
  el proxy_token via /admin/config, asi que nunca viaja por LAN)
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import ipaddress
import json
import logging
import random
import secrets
import threading
import time
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from validator_app.core import api as core_api
from validator_app.core import direccion, geo
from validator_app.proxy import autologin, tokens_agentes
from validator_app.proxy.capas import CapasCache, CapasNoDisponiblesError
from validator_app.proxy.config import ProxyConfig, get_config, reset_config
from validator_app.proxy.geofinder import GeofinderEquifax
from validator_app.proxy.version_cache import VersionCache

log = logging.getLogger(__name__)

# Segundos que se reutiliza el ultimo resultado de validar la cookie antes de
# volver a preguntarle a WinForce (evita una peticion de red por cada /health).
SESSION_ALIVE_TTL_SECONDS = 30

# Aviso al owner (Etapa R): IDs de evento de Windows que escribe el proxy cuando
# la sesion WinForce muere / revive. Una tarea programada disparada por el 101
# (la registra install_service.bat) le saca un popup al owner en su escritorio.
EVENTO_SESION_CADUCADA = 101
EVENTO_SESION_RENOVADA = 102
# Segundos que espera el primer tick del keepalive tras arrancar (en vez del
# intervalo completo): acorta la ventana ciega si el arranque no pudo confirmar
# el estado de la sesion (WinForce/red caidos en ese momento).
KEEPALIVE_PRIMER_TICK_SEGUNDOS = 60

# Antes de declarar la sesion muerta por una sola respuesta fallida de WinForce
# (que puede ser un timeout o un error puntual, no la cookie invalida), se
# espera este tiempo y se reintenta una vez (3 s hasta el 2026-11-03; 1 s tras
# medirlo en vivo). Los tests lo ponen en 0
# (ver tests/conftest.py) para no volverse lentos.
SESSION_CONFIRM_DELAY_SECONDS = 1.0

# Bitacora persistente de eventos de sesion (renovada/muerta/etc), para poder
# diagnosticar despues de que una cookie caduco: sin esto, todo el estado vive
# en memoria y se pierde al reiniciar el proceso. Anclada a la raiz del repo
# (no al cwd, que el servicio de Windows fija pero un test no) para que quede
# junto a logs/winsw.*.log.
EVENTOS_LOG_PATH = Path(__file__).resolve().parents[2] / "logs" / "sesion_eventos.jsonl"

# Frenado del autologin elegido en la consola owner (POST /local/freno). No es un
# secreto; vive junto al proxy (gitignored) para sobrevivir a los reinicios. Si falta o
# es invalido se usa el perfil recomendado.
FRENO_PATH = Path(__file__).resolve().parent / "autologin_freno.json"

# Asesores remotos (tarea 7i): tokens personales junto a config.yaml (gitignored, los
# escribe la consola owner con UAC) y bitacora de sus consultas, sin DNI ni coordenadas.
TOKENS_AGENTES_PATH = Path(__file__).resolve().parent / tokens_agentes.ARCHIVO
CONSULTAS_REMOTAS_LOG_PATH = (
    Path(__file__).resolve().parents[2] / "logs" / "consultas_remotas.jsonl"
)


_RENOVAR_A_MANO = (
    "Abre Chrome y pulsa el icono 'Renovar sesion' (badge rojo)."
)
_MENSAJES_AVISO = {
    "sesion_caducada": f"La sesion de WinForce del proxy caduco. {_RENOVAR_A_MANO}",
    "autologin_credencial_invalida": (
        "El proxy no pudo volver a entrar a WinForce: WinForce o Microsoft rechazo el "
        "usuario o la contrasena guardados. Guarda la credencial nueva con "
        "'python -m validator_app.proxy.rotate_creds --guardar-login' (consola de "
        f"Administrador). Mientras tanto: {_RENOVAR_A_MANO}"
    ),
    "autologin_pausado": (
        "La sesion de WinForce del proxy se cerro dos veces seguidas a minutos de "
        "volver a entrar: otra persona esta usando la cuenta del proxy. El autologin se "
        "pausa {pausa_min} min. " + _RENOVAR_A_MANO
    ),
    "autologin_detenido": (
        "El proxy no logro volver a entrar a WinForce por su cuenta (ver "
        f"logs/autologin_fallo.png). {_RENOVAR_A_MANO}"
    ),
    "autologin_navegador_rechazado": (
        "WinForce rechazo el navegador automatico del proxy (no es la contrasena). El "
        "autologin queda detenido hasta reiniciar el servicio o volver a guardar la "
        f"credencial. {_RENOVAR_A_MANO}"
    ),
}


def _puede_ser_sesion_muerta(e: core_api.APIError) -> bool:
    """Errores de WinForce que pueden venir de una sesion muerta. "Respuesta
    inesperada" es la pagina de login (HTML) en vez de JSON: la cookie puede haber
    pasado la validacion y morir segundos despues (2026-10-30). Solo es sospecha: el
    caller lo confirma validando la cookie antes de reintentar."""
    if isinstance(e, SesionCaducadaError):
        return False
    if isinstance(e, core_api.LoginError):
        return True
    texto = str(e).lower()
    return any(p in texto for p in ("sesion", "expirada", "respuesta inesperada"))


class SesionCaducadaError(core_api.APIError):
    """La sesion del proxy con WinForce esta marcada como muerta. Se lanza ANTES
    de tocar WinForce para no martillearlo (y para fallar rapido y claro). El
    owner ya fue avisado por _marcar_sesion_muerta()."""

    def __init__(
        self,
        message: str = (
            "La sesion del proxy con WinForce caduco. El administrador ya fue "
            "avisado. Reintenta en unos minutos."
        ),
        code: str = "ERR_SESION_CADUCADA",
    ):
        super().__init__(message, code)

# Coordenadas que el keepalive rota al azar en cada ping, para no martillear
# siempre el mismo query contra WinForce. Subconjunto de ubicaciones PUBLICAS de
# Lima (Jesus Maria / Lince / San Isidro) de tools/coords_prueba.txt, donde
# viven las 49 completas que usa tools/medir_keepalive.py. NO son domicilios de
# clientes. Embebidas (no leidas de disco) porque el cwd del servicio no es
# fiable y tools/ puede no estar en el deploy.
_KEEPALIVE_COORDS: list[tuple[float, float]] = [
    (-12.0712441748165, -77.03826026511716),
    (-12.063877213667501, -77.04326554484533),
    (-12.065493554702455, -77.02953115727665),
    (-12.057527207575193, -77.0408649786354),
    (-12.062260862664193, -77.04716154605693),
    (-12.052716496803216, -77.03354521899678),
    (-12.058066001705464, -77.04680736412837),
    (-12.053332272583939, -77.04047144316046),
    (-12.055987789450054, -77.02547774198794),
    (-12.050676729437065, -77.04956211237528),
    (-12.068486573439170, -77.039798169965209),
    (-12.061203707094689, -77.037233988170613),
]


def _cookie_id(php_sessid: str) -> str:
    """Identificador corto y no reversible de una cookie, para la bitacora:
    permite ver si la cookie cambio entre dos eventos sin guardar el secreto."""
    return hashlib.sha256(php_sessid.encode("utf-8")).hexdigest()[:8]


def _leer_eventos_sesion(limite: int = 10) -> list[dict]:
    """Ultimos `limite` eventos de la bitacora, mas reciente al final. Best
    effort: un archivo ausente o corrupto no debe tumbar /admin/status."""
    if not EVENTOS_LOG_PATH.exists():
        return []
    eventos: list[dict] = []
    with contextlib.suppress(Exception), EVENTOS_LOG_PATH.open("r", encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            with contextlib.suppress(ValueError):
                eventos.append(json.loads(linea))
    return eventos[-limite:]


def _edad_cookie_s(cookie_id: str) -> float | None:
    """Segundos desde el ultimo evento `renovada` de esta cookie, releyendo la
    bitacora en disco -- asi la edad sobrevive a un reinicio del proceso.
    None si esta cookie nunca aparecio como renovada (bitacora nueva/vacia)."""
    ultimo_ts: str | None = None
    for evento in _leer_eventos_sesion(limite=10**6):
        if evento.get("evento") == "renovada" and evento.get("cookie_id") == cookie_id:
            ultimo_ts = evento.get("ts")
    if not ultimo_ts:
        return None
    with contextlib.suppress(ValueError):
        epoch = time.mktime(time.strptime(ultimo_ts, "%Y-%m-%dT%H:%M:%S"))
        return time.time() - epoch
    return None


def _registrar_evento_sesion(
    evento: str, origen: str, php_sessid: str | None, detalle: str = ""
) -> None:
    """Anota un evento en `logs/sesion_eventos.jsonl`. Best-effort: nunca debe
    tumbar al caller (ni la peticion HTTP ni el tick del keepalive)."""
    cookie_id = _cookie_id(php_sessid) if php_sessid else None
    edad = _edad_cookie_s(cookie_id) if cookie_id and evento != "renovada" else None
    registro = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "evento": evento,
        "origen": origen,
        "cookie_id": cookie_id,
        "edad_cookie_s": round(edad) if edad is not None else None,
        "detalle": detalle[:200],
    }
    with contextlib.suppress(Exception):
        EVENTOS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with EVENTOS_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


# Modelos Pydantic para requests/responses
class CoberturaRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class CoberturaResponse(BaseModel):
    hay_cobertura: bool
    cobertura: str
    tipo: str
    id_celda: str
    comment: str


class ScoreRequest(BaseModel):
    tipo_doc: str = Field(..., pattern="^(DNI|RUC|CE)$")
    num_doc: str = Field(..., min_length=8, max_length=11)
    # None = validar solo por documento, sin coordenadas (ver AGENTS.md 2026-09-25).
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    cobertura: str | None = "SI"


class ScoreResponse(BaseModel):
    # WinForce manda deuda_total como int 0 cuando no hay deuda y como string
    # cuando la hay; el core ya normaliza a str, esto es defensa en profundidad.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    valor: int | None
    riesgo: str | None
    conclusion: str | None
    deuda_total: str | None
    nombre: str | None
    documento: str | None
    valido: bool
    # Datos de la persona/empresa del reporte (opcional: proxies viejos no lo mandan).
    persona: dict[str, str] | None = None


class AutologinStatus(BaseModel):
    habilitado: bool
    en_curso: bool = False
    ultimo_intento: str | None = None
    ultimo_resultado: str | None = None
    pausado_hasta: str | None = None
    motivo: str = ""
    freno: dict | None = None


class HealthResponse(BaseModel):
    status: str
    version: str
    session_age: int | None
    logged_in: bool
    session_alive: bool
    # True si el proxy tiene la credencial de Geofinder (direccion de coordenadas).
    geofinder: bool = False
    login_configurado: bool = False
    autologin: AutologinStatus | None = None


class AdminConfigResponse(BaseModel):
    proxy_url: str
    token: str
    timeouts: dict[str, int]
    version: str


class AdminCookieRequest(BaseModel):
    php_sessid: str


class LoginCredRequest(BaseModel):
    usuario: str
    password: str


class FrenoRequest(BaseModel):
    perfil: str
    minutos: list[int] | None = None


class KeepaliveStatus(BaseModel):
    enabled: bool
    last_ping_at: str | None
    last_ping_ok: bool | None
    consecutive_failures: int
    session_dead_since: str | None


class AdminStatusResponse(BaseModel):
    logged_in: bool
    session_age: int | None
    creds_updated: str | None
    proxy_version: str
    session_alive: bool
    keepalive: KeepaliveStatus
    sesion_eventos: list[dict] = []
    login_configurado: bool = False
    autologin: AutologinStatus | None = None


# Wrapper ValidatorAPI para el proxy (singleton con persistencia)
class ProxyValidatorAPI:
    def __init__(self, config: ProxyConfig):
        self.config = config
        self._client: core_api.ValidatorAPI | None = None
        self._last_activity: float = 0
        self._creds_updated: str | None = None
        self._session_alive: bool = False
        self._session_alive_cookie: str | None = None
        self._session_alive_checked_at: float = 0.0
        # Estado del keepalive (Fase 2A)
        self._keepalive_last_ping_at: float = 0.0
        self._keepalive_last_ping_ok: bool | None = None
        self._keepalive_consecutive_failures: int = 0
        self._session_dead_since: float | None = None
        # Autologin desatendido (plan Proxy 24/7)
        self._freno_perfil, self._freno_minutos = self._cargar_freno()
        self._freno = autologin.FrenoAutologin(
            muerte_rapida_s=config.autologin_muerte_rapida_s,
            esperas=autologin.esperas_de(self._freno_minutos),
        )
        self._autologin_lock = threading.Lock()
        self._autologin_corriendo = False
        self._dormir = time.sleep
        # Despierta a las consultas que esperan al autologin (sesion viva, intento
        # fallido o fin del hilo).
        self._cambio_sesion = threading.Condition()

    def _get_client(self) -> core_api.ValidatorAPI:
        if self._client is None:
            self._client = core_api.ValidatorAPI()
            # El proxy gestiona la frescura de la sesion por su cuenta
            # (auto_relogin_if_needed + _relogin_silent + el loop de keepalive).
            # El guard idle interno del cliente-core lanzaria SessionError en
            # cada hueco de trafico >120s, antes de tocar la red; se neutraliza.
            self._client._session_max_idle = 10**9
        return self._client

    def auto_relogin_if_needed(self) -> None:
        """Re-login silencioso si sesión >120s idle o expirada.

        NO refresca `_last_activity` aquí: eso solo lo hace una llamada REAL y
        exitosa a WinForce (ver `validar_cobertura` / `validar_score` y el tick
        del keepalive). Si lo refrescara siempre, 20 agentes reintentando contra
        una sesión muerta mantendrían `_last_activity` fresco para siempre y el
        keepalive nunca llegaría a pinchar → nadie se enteraría de la muerte."""
        now = time.time()
        if now - self._last_activity > self.config.session_max_idle_seconds:
            self._relogin_silent()

    def _marcar_actividad(self) -> None:
        self._last_activity = time.time()

    def _relogin_silent(self) -> None:
        """Recupera la sesion recargando y revalidando la cookie mas reciente
        guardada en keyring (por si el owner la roto con rotate_creds.py
        mientras el proxy seguia corriendo). Aun no hay re-login
        automatico con el SSO de Microsoft; esta es la unica recuperacion
        automatica posible.

        Nunca propaga: los callers siguen adelante y dejan que la peticion
        real falle con su propio error. Pero cada motivo de fallo queda
        registrado, porque una recuperacion que no ocurre es invisible de
        otro modo."""
        import json

        import keyring

        keyring_ref = f"{self.config.win_keyring_service}/{self.config.win_keyring_user}_cookies"
        remedio = (
            "Haz login manual en el navegador y envia la PHPSESSID con "
            "POST /admin/rotar (o ejecuta rotate_creds.py)."
        )

        cookies_json = keyring.get_password(
            self.config.win_keyring_service,
            self.config.win_keyring_user + "_cookies",
        )
        if not cookies_json:
            log.warning(
                "Relogin omitido: no hay cookies guardadas en keyring (%s). %s",
                keyring_ref,
                remedio,
            )
            return

        try:
            cookies = json.loads(cookies_json)
        except ValueError as e:
            log.error(
                "Relogin fallido: las cookies del keyring (%s) no son JSON valido: %s. "
                "El valor guardado esta corrupto. %s",
                keyring_ref,
                e,
                remedio,
            )
            return

        php_sessid = cookies.get("PHPSESSID")
        if not php_sessid:
            log.warning(
                "Relogin omitido: las cookies del keyring (%s) no traen PHPSESSID "
                "(claves presentes: %s). %s",
                keyring_ref,
                sorted(cookies) if isinstance(cookies, dict) else type(cookies).__name__,
                remedio,
            )
            return

        try:
            core_api.validar_cookie_sesion(php_sessid)
        except core_api.LoginError as e:
            estado, detalle = self._confirmar_muerte(php_sessid)
            if estado == "VIVA":
                log.info(
                    "Relogin: la PHPSESSID del keyring (%s) parecia caducada pero se "
                    "confirmo viva en el segundo intento.",
                    keyring_ref,
                )
                _registrar_evento_sesion("falso_positivo_evitado", "relogin", php_sessid)
            elif estado == "INDETERMINADO":
                log.warning(
                    "Relogin: no se pudo confirmar si la PHPSESSID del keyring (%s) "
                    "sigue viva (%s); se reintentara en el proximo ciclo.",
                    keyring_ref,
                    detalle,
                )
                return
            else:
                log.warning(
                    "Relogin fallido: la PHPSESSID guardada en keyring (%s) ya no esta activa "
                    "en WinForce: %s. %s",
                    keyring_ref,
                    e,
                    remedio,
                )
                self._marcar_sesion_muerta(
                    "relogin: la cookie del keyring tampoco vale", detalle, php_sessid
                )
                return
        except Exception as e:
            log.exception(
                "Relogin fallido: error inesperado validando la PHPSESSID contra WinForce: %s. "
                "Si es un fallo de red o WinForce esta caido, se reintentara solo; "
                "si persiste, revisa conectividad antes de rotar la cookie.",
                e,
            )
            return

        self._get_client().set_session_cookies({"PHPSESSID": php_sessid})
        self._invalidate_session_alive_cache()
        self._marcar_sesion_viva()
        log.info("Relogin OK: sesion restaurada desde la cookie del keyring.")

    def _save_session_cookies(self) -> None:
        """Persiste cookies de sesion en keyring."""
        import json

        import keyring

        client = self._get_client()
        cookies = client.get_session_cookies()
        if cookies:
            keyring.set_password(
                self.config.win_keyring_service,
                self.config.win_keyring_user + "_cookies",
                json.dumps(cookies),
            )

    def _load_session_cookies(self) -> None:
        """Restaura cookies de sesion desde keyring al arrancar el proxy.

        No propaga: el proxy debe levantar aunque no haya sesion, para poder
        recibir la cookie por /admin/login. Pero deja dicho en el log por que
        arranco sin sesion y como arreglarlo, porque si no el primer /api/*
        falla sin ninguna pista."""
        import json

        import keyring

        keyring_ref = f"{self.config.win_keyring_service}/{self.config.win_keyring_user}_cookies"
        remedio = (
            "Haz login manual en el navegador y envia la PHPSESSID con "
            "POST /admin/rotar (o ejecuta rotate_creds.py)."
        )

        cookies_json = keyring.get_password(
            self.config.win_keyring_service,
            self.config.win_keyring_user + "_cookies",
        )
        if not cookies_json:
            log.warning(
                "Arranque sin sesion: no hay cookies guardadas en keyring (%s). %s",
                keyring_ref,
                remedio,
            )
            return

        try:
            cookies = json.loads(cookies_json)
        except ValueError as e:
            log.error(
                "Arranque sin sesion: las cookies del keyring (%s) no son JSON valido: %s. "
                "El valor guardado esta corrupto. %s",
                keyring_ref,
                e,
                remedio,
            )
            return

        try:
            self._get_client().set_session_cookies(cookies)
        except Exception as e:
            log.exception(
                "Arranque sin sesion: no se pudieron aplicar las cookies del keyring (%s): %s. %s",
                keyring_ref,
                e,
                remedio,
            )
            return

        # Verificar la cookie AHORA, no dejar que /health mienta con
        # logged_in:true hasta que un agente falle. No abortamos el arranque en
        # ningun caso: el proxy tiene que levantar para recibir /local/renovar.
        php_sessid = cookies.get("PHPSESSID") if isinstance(cookies, dict) else None
        if not php_sessid:
            log.warning(
                "Arranque: cookies del keyring (%s) sin PHPSESSID. %s", keyring_ref, remedio
            )
            return
        try:
            core_api.validar_cookie_sesion(php_sessid)
        except core_api.LoginError:
            estado, detalle = self._confirmar_muerte(php_sessid)
            if estado == "VIVA":
                log.info(
                    "Arranque: la cookie del keyring (%s) parecia caducada pero se "
                    "confirmo viva en el segundo intento.",
                    keyring_ref,
                )
                _registrar_evento_sesion(
                    "falso_positivo_evitado", "keyring_arranque", php_sessid
                )
            elif estado == "INDETERMINADO":
                log.warning(
                    "Arranque: no se pudo confirmar si la cookie del keyring (%s) "
                    "sigue viva (%s); se reintentara en el primer tick del keepalive.",
                    keyring_ref,
                    detalle,
                )
                return
            else:
                log.warning(
                    "Arranque: la cookie del keyring (%s) ya no esta activa en WinForce. %s",
                    keyring_ref,
                    remedio,
                )
                self._marcar_sesion_muerta(
                    "cookie del keyring caducada al arrancar", detalle, php_sessid
                )
                return
        except Exception as e:
            log.warning(
                "Arranque: no se pudo verificar la sesion contra WinForce (%s); "
                "se reintentara en el primer tick del keepalive.",
                e,
            )
            return

        self._marcar_actividad()
        log.info("Sesion restaurada y verificada desde keyring (%s).", keyring_ref)

    def validar_cobertura(self, lat: float, lon: float) -> dict:
        return self._consultar(
            "cobertura", lambda client: client.validar_cobertura(lat, lon)
        )

    def validar_score(
        self,
        tipo_doc: str,
        num_doc: str,
        lat: float | None,
        lon: float | None,
        cobertura: str = "SI",
    ) -> dict:
        return self._consultar(
            "score",
            lambda client: client.validar_score(
                tipo_doc, num_doc, lat, lon, cobertura=cobertura
            ),
        )

    def _consultar(self, nombre: str, consulta) -> dict:
        """Consulta a WinForce para un agente. Si la sesion esta muerta (o muere en
        esta misma consulta) espera al autologin y la repite una sola vez, para que
        el asesor no reciba un error; sin autologin que esperar, 503 al instante.
        Mide cada fase (deteccion, autologin, consulta) para ajustar los tiempos."""
        fases = {"deteccion": 0.0, "autologin": 0.0, "consulta": 0.0}
        inicio = time.monotonic()
        self._esperar_o_abortar(nombre, fases, inicio)
        marca = time.monotonic()
        self.auto_relogin_if_needed()
        fases["deteccion"] += time.monotonic() - marca
        self._esperar_o_abortar(nombre, fases, inicio)
        marca = time.monotonic()
        try:
            resultado = consulta(self._get_client())
        except core_api.APIError as e:
            if not _puede_ser_sesion_muerta(e):
                raise
            cookie_antes = self._php_actual()
            self._relogin_silent()
            fases["deteccion"] += time.monotonic() - marca
            if self._session_dead_since is None and self._php_actual() == cookie_antes:
                raise
            self._esperar_o_abortar(nombre, fases, inicio)
            marca = time.monotonic()
            resultado = consulta(self._get_client())
        fases["consulta"] += time.monotonic() - marca
        self._marcar_actividad()
        if fases["autologin"] > 0:
            detalle = self._detalle_fases(fases, inicio)
            log.info("consulta %s salvada por el autologin: %s.", nombre, detalle)
            _registrar_evento_sesion(
                "consulta_reintentada", nombre, self._php_actual(), detalle
            )
        return resultado

    @staticmethod
    def _detalle_fases(fases: dict, inicio: float) -> str:
        partes = [f"{fase} {seg:.1f} s" for fase, seg in fases.items()]
        partes.append(f"total {time.monotonic() - inicio:.1f} s")
        return ", ".join(partes)

    def _esperar_o_abortar(self, nombre: str, fases: dict, inicio: float) -> None:
        """Con la sesion muerta, espera al autologin y suma esa espera a `fases`. Si
        no revive, la consulta termina en 503 (`SesionCaducadaError`)."""
        if self._session_dead_since is None:
            return
        marca = time.monotonic()
        revivio = self._esperar_autologin()
        fases["autologin"] += time.monotonic() - marca
        if not revivio:
            detalle = self._detalle_fases(fases, inicio)
            log.warning("consulta %s sin sesion tras esperar al autologin: %s.", nombre, detalle)
            _registrar_evento_sesion("consulta_sin_sesion", nombre, None, detalle)
            raise SesionCaducadaError()

    def _esperar_autologin(self) -> bool:
        """Espera a que el autologin renueve la sesion, hasta
        `autologin_espera_consulta_s`. False si no hay autologin que esperar (sin
        credencial, apagado, en pausa o esperando su frenado) o no termino a tiempo:
        sin eso, 20 agentes quedarian colgados minutos."""
        if not self._autologin_corriendo:
            self._programar_autologin("consulta de un agente con la sesion muerta")
        if not self._autologin_corriendo or self._freno.espera_restante() > 0:
            return False
        with self._cambio_sesion:
            self._cambio_sesion.wait_for(
                lambda: self._session_dead_since is None
                or not self._autologin_corriendo
                or self._freno.espera_restante() > 0,
                timeout=self.config.autologin_espera_consulta_s,
            )
        return self._session_dead_since is None

    def _avisar_cambio_sesion(self) -> None:
        with self._cambio_sesion:
            self._cambio_sesion.notify_all()

    def set_session_cookie(self, php_sessid: str, origen: str = "desconocido") -> None:
        """Inyecta y valida una cookie PHPSESSID obtenida de un login manual
        en navegador (usado por /admin/login, /admin/rotar y /local/renovar).
        Lanza LoginError si la cookie no esta activa. `origen` identifica el
        canal en la bitacora de eventos (extension, admin_rotar, admin_login)."""
        core_api.validar_cookie_sesion(php_sessid)
        client = self._get_client()
        client.set_session_cookies({"PHPSESSID": php_sessid})
        self._save_session_cookies()
        self._creds_updated = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._marcar_actividad()
        # El owner renovo la cookie: la sesion vuelve a estar sana.
        self._marcar_sesion_viva()
        self._invalidate_session_alive_cache()
        _registrar_evento_sesion("renovada", origen, php_sessid)

    def _invalidate_session_alive_cache(self) -> None:
        """Fuerza que el proximo get_status() vuelva a preguntarle a WinForce."""
        self._session_alive_checked_at = 0.0

    # ------------------- autologin desatendido (plan Proxy 24/7) ------------------

    def _keyring_login(self) -> tuple[str, str]:
        return self.config.win_keyring_service, self.config.win_keyring_user + "_login"

    def _leer_credencial_login(self) -> tuple[str, str] | None:
        import keyring

        try:
            datos = json.loads(keyring.get_password(*self._keyring_login()) or "")
            return datos["usuario"], datos["password"]
        except Exception:
            return None

    def guardar_credencial_login(self, usuario: str, password: str) -> None:
        """Guarda usuario/contrasena de WinForce en el keyring DEL SERVICIO (lo
        llama POST /local/credenciales). Nunca en config.yaml ni en el log."""
        import keyring

        usuario = (usuario or "").strip()
        if not usuario or not password:
            raise ValueError("Usuario y contrasena son obligatorios.")
        keyring.set_password(
            *self._keyring_login(), json.dumps({"usuario": usuario, "password": password})
        )
        self._freno.reactivar()
        _registrar_evento_sesion("credencial_guardada", "local_credenciales", None)
        log.info("autologin: credencial de WinForce guardada en el keyring del servicio.")
        if self._session_dead_since is not None or not self._php_actual():
            self._programar_autologin("credencial nueva")

    @staticmethod
    def _cargar_freno() -> tuple[str, tuple[int, int, int, int]]:
        try:
            datos = json.loads(FRENO_PATH.read_text(encoding="utf-8"))
            return autologin.resolver_freno(datos["perfil"], datos.get("minutos"))
        except Exception:
            return autologin.resolver_freno(autologin.PERFIL_RECOMENDADO)

    def configurar_freno(self, perfil: str, minutos=None) -> None:
        """Cambia el frenado del autologin en vivo (POST /local/freno) y lo guarda.
        Lanza ValueError si no cumple las reglas; en ese caso no cambia nada."""
        perfil, minutos = autologin.resolver_freno(perfil, minutos)
        FRENO_PATH.write_text(
            json.dumps({"perfil": perfil, "minutos": list(minutos)}), encoding="utf-8"
        )
        self._freno_perfil, self._freno_minutos = perfil, minutos
        self._freno.configurar(autologin.esperas_de(minutos))
        _registrar_evento_sesion("freno_cambiado", perfil, None, str(list(minutos)))
        log.info("autologin: frenado cambiado a %s %s.", perfil, list(minutos))

    def _freno_status(self) -> dict:
        nombre = autologin.PERFILES_FRENO.get(self._freno_perfil, {}).get(
            "nombre", autologin.NOMBRE_PERSONALIZADO
        )
        return {
            "perfil": self._freno_perfil,
            "nombre": nombre,
            "minutos": [0, *self._freno_minutos],
            "pausa_min": round(self._freno.pausa_s / 60),
        }

    def _php_actual(self) -> str | None:
        client = self._get_client()
        return client._sesion.cookies.get("PHPSESSID") if client._sesion else None

    def _necesita_sesion(self) -> bool:
        return self._session_dead_since is not None or not self._php_actual()

    def _autologin_disponible(self) -> bool:
        if not self.config.autologin_enabled or self._leer_credencial_login() is None:
            return False
        ok, motivo = self._freno.puede_intentar()
        return ok or motivo == "esperando"

    def _lanzar_hilo(self, target) -> None:
        # Hilo propio, no asyncio.to_thread: Playwright sync no corre en un hilo con
        # loop de asyncio, y un relogin de 90 s no debe ocupar el pool de FastAPI.
        threading.Thread(target=target, name="autologin", daemon=True).start()

    def _programar_autologin(self, motivo: str) -> bool:
        """Lanza el autologin si hace falta y se puede. Single-flight: True solo si
        lo lanzo esta llamada."""
        with self._autologin_lock:
            if self._autologin_corriendo or not self._autologin_disponible():
                return False
            self._autologin_corriendo = True
        log.info("autologin: lanzado (%s).", motivo)
        self._lanzar_hilo(self._ejecutar_autologin)
        return True

    def _ejecutar_autologin(self) -> None:
        try:
            self._bucle_autologin()
        except Exception:
            log.exception("autologin: error inesperado (el proxy sigue)")
        finally:
            self._autologin_corriendo = False
            self._avisar_cambio_sesion()

    def _bucle_autologin(self) -> None:
        credencial = self._leer_credencial_login()
        if credencial is None:
            return
        usuario, password = credencial
        while self._necesita_sesion():
            ok, motivo = self._freno.puede_intentar()
            if not ok:
                if motivo == "esperando":
                    self._dormir(self._freno.espera_restante())
                    continue
                log.error("autologin: detenido (%s). Se avisa al owner.", motivo)
                self._disparar_aviso("autologin_detenido", motivo)
                return
            self._freno.registrar_intento()
            try:
                php = autologin.login_automatico(usuario, password)
                self.set_session_cookie(php, origen="autologin")
                self._ping_tras_autologin()
            except autologin.CredencialInvalidaError as e:
                self._freno.registrar_credencial_invalida()
                log.error("autologin: credencial rechazada; no se reintenta.")
                _registrar_evento_sesion("autologin_fallido", "credencial_invalida", None, str(e))
                self._disparar_aviso("autologin_credencial_invalida", str(e))
                return
            except autologin.NavegadorRechazadoError as e:
                self._freno.registrar_navegador_rechazado()
                log.error("autologin: %s No se reintenta.", e)
                _registrar_evento_sesion("autologin_fallido", "navegador_rechazado", None, str(e))
                self._disparar_aviso("autologin_navegador_rechazado", str(e))
                return
            except Exception as e:
                self._freno.registrar_fallo()
                self._avisar_cambio_sesion()
                log.warning(
                    "autologin: intento fallido (%s); reintento en %.0f s.",
                    e,
                    self._freno.espera_restante(),
                )
                _registrar_evento_sesion("autologin_fallido", "autologin", None, str(e))
                continue
            self._freno.registrar_exito()
            log.info("autologin: sesion de WinForce renovada sin intervencion.")
            return

    def _ping_tras_autologin(self) -> None:
        """Consulta real de cobertura para confirmar que la sesion nueva sirve. Un
        LoginError cuenta como fallo del autologin; un fallo de red solo se anota
        (la cookie ya la valido set_session_cookie)."""
        lat, lon = random.choice(_KEEPALIVE_COORDS)
        try:
            self._get_client().validar_cobertura(lat, lon)
        except core_api.LoginError:
            self._session_dead_since = self._session_dead_since or time.time()
            raise
        except Exception as e:
            log.warning("autologin: el ping de cobertura fallo (%s); la cookie es valida.", e)
            return
        self._marcar_actividad()

    def _autologin_status(self) -> dict:
        estado = self._freno.estado()
        estado["habilitado"] = bool(
            self.config.autologin_enabled
            and estado["habilitado"]
            and self._leer_credencial_login() is not None
        )
        estado["en_curso"] = self._autologin_corriendo
        estado["freno"] = self._freno_status()
        return estado

    # ------------------- estado de la sesion + aviso al owner ------------------

    def _confirmar_muerte(self, php_sessid: str) -> tuple[str, str]:
        """Reconfirma una `LoginError` antes de declarar la sesion muerta: una
        sola respuesta fallida de WinForce puede ser un timeout o un error
        puntual, no la cookie invalida (ver AGENTS.md, falso positivo
        2026-09-29: `/health` marco MUERTA una sesion que seguia viva tras un
        solo ReadTimeout). Espera SESSION_CONFIRM_DELAY_SECONDS y reintenta.

        Devuelve (estado, detalle):
        - ("MUERTA", detalle) si el segundo intento tambien da LoginError.
        - ("VIVA", "") si el segundo intento pasa.
        - ("INDETERMINADO", detalle) si el segundo intento es otro error
          (red/WinForce caido): no se puede confirmar en ningun sentido."""
        time.sleep(SESSION_CONFIRM_DELAY_SECONDS)
        try:
            core_api.validar_cookie_sesion(php_sessid)
        except core_api.LoginError as e:
            return "MUERTA", str(e)[:200]
        except Exception as e:
            return "INDETERMINADO", str(e)[:200]
        return "VIVA", ""

    def _marcar_sesion_muerta(
        self, motivo: str, detalle: str = "", php_sessid: str | None = None
    ) -> None:
        """Único sitio que pone `_session_dead_since`. Idempotente: si ya estaba
        marcada, no re-loguea ni re-notifica (evita spam mientras el owner
        renueva)."""
        if self._session_dead_since is not None:
            return
        self._session_dead_since = time.time()
        _registrar_evento_sesion("muerta", motivo, php_sessid, detalle)
        if self._freno.registrar_muerte():
            log.error(
                "sesion WinForce MUERTA (%s) por segunda vez seguida a minutos de un "
                "autologin: otra persona esta entrando con la cuenta del proxy. "
                "Autologin en pausa; AVISO AL OWNER: renueva la sesion a mano si urge.",
                motivo,
            )
            _registrar_evento_sesion("autologin_pausado", "muertes_rapidas", php_sessid)
            self._disparar_aviso("autologin_pausado", motivo)
            return
        if self._programar_autologin(motivo):
            log.warning(
                "sesion WinForce MUERTA (%s)%s. Autologin en marcha; solo se avisara "
                "al owner si no logra renovarla.",
                motivo,
                f" [detalle: {detalle}]" if detalle else "",
            )
            return
        log.error(
            "sesion WinForce MUERTA (%s)%s. Autologin no disponible (sin credencial "
            "guardada, apagado o en pausa). AVISO AL OWNER: renueva la cookie -> badge "
            "rojo de la extension de Chrome (1 clic), o icono 'Renovar sesion "
            "WinForce' del Escritorio, o POST /admin/rotar.",
            motivo,
            f" [detalle: {detalle}]" if detalle else "",
        )
        self._disparar_aviso("sesion_caducada", motivo)

    def _marcar_sesion_viva(self) -> None:
        """Único sitio que limpia `_session_dead_since`. Idempotente."""
        if self._session_dead_since is None:
            return
        self._session_dead_since = None
        self._keepalive_consecutive_failures = 0
        self._avisar_cambio_sesion()
        log.info("sesion WinForce renovada; el proxy vuelve a estar operativo.")
        self._disparar_aviso("sesion_renovada", "")

    def _disparar_aviso(self, evento: str, detalle: str) -> None:
        """Lanza los canales de aviso en un hilo daemon: ninguno puede bloquear
        ni tumbar la peticion / el tick que lo disparo. Cada canal va aislado."""
        threading.Thread(
            target=self._enviar_avisos, args=(evento, detalle), daemon=True
        ).start()

    def _enviar_avisos(self, evento: str, detalle: str) -> None:
        if evento == "sesion_renovada":
            mensaje = "La sesion de WinForce del proxy se renovo. Proxy operativo."
            event_id, tipo = EVENTO_SESION_RENOVADA, "INFORMATION"
        else:
            mensaje = _MENSAJES_AVISO.get(evento, _MENSAJES_AVISO["sesion_caducada"]).replace(
                "{pausa_min}", str(round(self._freno.pausa_s / 60))
            )
            event_id, tipo = EVENTO_SESION_CADUCADA, "ERROR"

        with contextlib.suppress(Exception):
            self._aviso_event_log(event_id, tipo, mensaje)
        if self.config.alert_webhook_url:
            with contextlib.suppress(Exception):
                self._aviso_webhook(mensaje if not detalle else f"{mensaje} ({detalle})")

    @staticmethod
    def _aviso_event_log(event_id: int, tipo: str, mensaje: str) -> None:
        """Escribe un evento en el Registro de Windows (origen JSWinProxy). Una
        tarea programada disparada por el ID 101 le muestra el popup al owner.

        Usa la API Win32 (`ReportEventW`) via ctypes, sin dependencia nueva.
        Antes era `eventcreate.exe`, pero eventcreate solo escribe en origenes
        creados por el mismo (`CustomSource=1`): install_service.bat registra
        JSWinProxy con `New-EventLog`, y eventcreate lo rechazaba siempre
        ("El parametro de origen se usa para identificar solo las
        aplicaciones/scripts"), incluso como LocalSystem -> el popup nunca
        salia (2026-10-02)."""
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        advapi32.RegisterEventSourceW.restype = wintypes.HANDLE
        advapi32.RegisterEventSourceW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        advapi32.ReportEventW.restype = wintypes.BOOL
        advapi32.ReportEventW.argtypes = [
            wintypes.HANDLE, wintypes.WORD, wintypes.WORD, wintypes.DWORD,
            wintypes.LPVOID, wintypes.WORD, wintypes.DWORD,
            ctypes.POINTER(wintypes.LPCWSTR), wintypes.LPVOID,
        ]
        advapi32.DeregisterEventSource.argtypes = [wintypes.HANDLE]

        # EVENTLOG_ERROR_TYPE = 1, EVENTLOG_INFORMATION_TYPE = 4
        tipo_win = 1 if tipo == "ERROR" else 4
        handle = advapi32.RegisterEventSourceW(None, "JSWinProxy")
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            cadenas = (wintypes.LPCWSTR * 1)(mensaje)
            if not advapi32.ReportEventW(
                handle, tipo_win, 0, event_id, None, 1, 0, cadenas, None
            ):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            advapi32.DeregisterEventSource(handle)

    def _aviso_webhook(self, texto: str) -> None:
        """POST fire-and-forget al webhook configurado. `{"text": ...}` es la
        forma que aceptan Teams, Slack y Discord. Best-effort."""
        datos = json.dumps({"text": f"[JSWinProxy] {texto}"}).encode("utf-8")
        req = urllib.request.Request(
            self.config.alert_webhook_url,
            data=datos,
            headers={"Content-Type": "application/json"},
        )
        # La URL la pone el owner en config.yaml; no es entrada de un agente.
        with urllib.request.urlopen(req, timeout=3):
            pass

    def _is_session_alive(self, php_sessid: str) -> bool:
        """Valida la cookie contra WinForce, reutilizando el ultimo resultado
        durante SESSION_ALIVE_TTL_SECONDS.

        /health se sondea con frecuencia y cada validacion es una peticion de
        red a WinForce; sin cache un monitor cada segundo genera una peticion
        por segundo. El cache se ata a la cookie concreta, asi que inyectar una
        nueva sesion nunca devuelve un resultado viejo."""
        now = time.time()
        if (
            self._session_alive_cookie == php_sessid
            and now - self._session_alive_checked_at < SESSION_ALIVE_TTL_SECONDS
        ):
            return self._session_alive

        detalle = ""
        try:
            core_api.validar_cookie_sesion(php_sessid)
            alive = True
        except core_api.LoginError as e:
            # No declarar muerte con una sola respuesta fallida: puede ser
            # WinForce lento, no la cookie invalida (falso positivo real visto
            # el 2026-09-29: un ReadTimeout puntual marco MUERTA una sesion
            # que seguia viva). Reconfirmar antes de decidir.
            estado, detalle = self._confirmar_muerte(php_sessid)
            if estado == "INDETERMINADO":
                log.warning(
                    "No se pudo confirmar si la sesion sigue viva tras el segundo "
                    "intento (%s); session_alive se reporta como False sin cachear.",
                    detalle,
                )
                return False
            alive = estado == "VIVA"
            if alive:
                log.info(
                    "La sesion parecia caducada (%s) pero se confirmo viva en el "
                    "segundo intento -- se evito un falso positivo.",
                    e,
                )
                _registrar_evento_sesion("falso_positivo_evitado", "health", php_sessid)
        except Exception as e:
            # Un fallo de red no prueba que la sesion este muerta: se reporta
            # como no-viva para este chequeo, pero no se cachea.
            log.exception(
                "No se pudo comprobar si la sesion sigue viva: %s. "
                "session_alive se reporta como False sin cachear; probablemente "
                "sea red o WinForce caido, no una cookie expirada.",
                e,
            )
            return False

        self._session_alive = alive
        self._session_alive_cookie = php_sessid
        self._session_alive_checked_at = now
        # Este chequeo tocó WinForce de verdad: si delata muerte/vida, que sea
        # también un disparador de aviso, no solo un dato de /health.
        if alive:
            self._marcar_sesion_viva()
        else:
            self._marcar_sesion_muerta(
                "verificación de estado (/health · /admin/status)", detalle, php_sessid
            )
        return alive

    # ---------------------- keepalive ("latido perezoso") ----------------------

    def _keepalive_tick(self) -> dict:
        """Un ciclo del keepalive. Sincrono y sin estado global: el loop async
        lo llama con asyncio.to_thread.

        "Latido perezoso": si los agentes ya generaron trafico real dentro del
        intervalo, no se pinga (su trabajo normal ya mantiene la sesion viva).
        El ping solo cubre los huecos (almuerzo, primera hora).

        Si tras el tick no hay sesion (nunca la hubo, o sigue muerta), relanza el
        autologin: asi el proxy se recupera solo tras una pausa del freno y, en un
        host recien instalado, consigue su primera PHPSESSID sin intervencion."""
        resultado = self._keepalive_tick_ping()
        if self._necesita_sesion():
            self._programar_autologin("keepalive")
        return resultado

    def _keepalive_tick_ping(self) -> dict:
        now = time.time()
        inactivo = now - self._last_activity
        if self._last_activity and inactivo < self.config.keepalive_interval_seconds:
            return {"accion": "omitido", "motivo": "trafico_reciente"}

        client = self._get_client()
        php_sessid = client._sesion.cookies.get("PHPSESSID") if client._sesion else None
        if not php_sessid:
            return {"accion": "omitido", "motivo": "sin_sesion"}

        lat, lon = random.choice(_KEEPALIVE_COORDS)
        try:
            client.validar_cobertura(lat, lon)
        except Exception as exc:
            return self._keepalive_registrar_fallo(php_sessid, exc)

        self._keepalive_last_ping_at = time.time()
        self._last_activity = self._keepalive_last_ping_at
        self._keepalive_last_ping_ok = True
        self._keepalive_consecutive_failures = 0
        self._marcar_sesion_viva()
        return {"accion": "ping", "resultado": "VIVA", "coord": (lat, lon)}

    def _keepalive_registrar_fallo(self, php_sessid: str, exc: Exception) -> dict:
        """Clasifica un ping fallido: muerte de sesion vs. fallo del endpoint vs.
        indeterminado. Confirma contra WinForce con validar_cookie_sesion(),
        igual que _confirmar_muerte() de tools/medir_keepalive.py."""
        self._keepalive_last_ping_at = time.time()
        self._keepalive_last_ping_ok = False
        self._keepalive_consecutive_failures += 1
        try:
            core_api.validar_cookie_sesion(php_sessid)
        except core_api.LoginError:
            estado, detalle = self._confirmar_muerte(php_sessid)
            if estado == "VIVA":
                log.warning(
                    "keepalive: el ping fallo pero la sesion sigue viva tras "
                    "reconfirmar -> fallo del endpoint, no de la sesion (%s).",
                    exc,
                )
                _registrar_evento_sesion("falso_positivo_evitado", "keepalive", php_sessid)
                return {"accion": "ping", "resultado": "TRANSITORIO", "error": str(exc)}
            if estado == "INDETERMINADO":
                log.warning(
                    "keepalive: el ping fallo y no se pudo confirmar si la sesion "
                    "sigue viva tras reintentar (%s); se reintenta en el proximo "
                    "ciclo. Detalle del ping: %s",
                    detalle,
                    exc,
                )
                return {"accion": "ping", "resultado": "INDETERMINADO", "error": str(exc)}
            if self._session_dead_since is None:
                self._marcar_sesion_muerta(
                    f"keepalive: ping fallido ({exc})", detalle, php_sessid
                )
            else:
                log.warning(
                    "keepalive: la sesion WinForce sigue muerta (%s fallos "
                    "seguidos); esperando a que el owner renueve la cookie.",
                    self._keepalive_consecutive_failures,
                )
            return {"accion": "ping", "resultado": "SESION_MUERTA", "error": str(exc)}
        except Exception as exc2:
            log.warning(
                "keepalive: el ping fallo y no se pudo confirmar si la sesion "
                "sigue viva (%s). Probablemente red/WinForce caido; se reintenta "
                "en el proximo ciclo. Detalle del ping: %s",
                exc2,
                exc,
            )
            return {"accion": "ping", "resultado": "INDETERMINADO", "error": str(exc)}

        log.warning(
            "keepalive: el ping fallo pero la sesion sigue viva -> fallo del "
            "endpoint, no de la sesion (%s).",
            exc,
        )
        return {"accion": "ping", "resultado": "TRANSITORIO", "error": str(exc)}

    def _keepalive_status(self) -> dict:
        def _iso(ts: float | None) -> str | None:
            return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts)) if ts else None

        return {
            "enabled": self.config.keepalive_enabled,
            "last_ping_at": _iso(self._keepalive_last_ping_at or None),
            "last_ping_ok": self._keepalive_last_ping_ok,
            "consecutive_failures": self._keepalive_consecutive_failures,
            "session_dead_since": _iso(self._session_dead_since),
        }

    def get_status(self) -> dict:
        client = self._get_client()
        session_age = int(time.time() - self._last_activity) if self._last_activity else None
        logged_in = client._sesion is not None
        php_sessid = client._sesion.cookies.get("PHPSESSID") if client._sesion else None
        session_alive = self._is_session_alive(php_sessid) if php_sessid else False
        return {
            "logged_in": logged_in,
            "session_age": session_age,
            "creds_updated": self._creds_updated,
            "proxy_version": "dev",
            "session_alive": session_alive,
            "keepalive": self._keepalive_status(),
            "login_configurado": self._leer_credencial_login() is not None,
            "autologin": self._autologin_status(),
        }


_proxy_api: ProxyValidatorAPI | None = None


def get_proxy_api() -> ProxyValidatorAPI:
    global _proxy_api
    if _proxy_api is None:
        config = get_config()
        _proxy_api = ProxyValidatorAPI(config)
        _proxy_api._load_session_cookies()
    return _proxy_api


_capas_cache: CapasCache | None = None
_geofinder: GeofinderEquifax | None = None


def get_geofinder() -> GeofinderEquifax:
    global _geofinder
    if _geofinder is None:
        _geofinder = GeofinderEquifax(get_config().geofinder_basic)
    return _geofinder


def get_capas_cache() -> CapasCache:
    global _capas_cache
    if _capas_cache is None:
        config = get_config()
        _capas_cache = CapasCache(config.capas_kml_url, ttl_s=config.capas_ttl_seconds)
    return _capas_cache


_version_cache: VersionCache | None = None


def get_version_cache() -> VersionCache:
    global _version_cache
    if _version_cache is None:
        from validator_app.updater import check

        _version_cache = VersionCache(lambda: check.ultimo_release_agente(timeout=10))
    return _version_cache


_verificador_tokens: tokens_agentes.VerificadorTokens | None = None
_limite_consultas: tokens_agentes.LimiteConsultas | None = None


def get_verificador_tokens() -> tokens_agentes.VerificadorTokens:
    global _verificador_tokens
    if _verificador_tokens is None:
        _verificador_tokens = tokens_agentes.VerificadorTokens(TOKENS_AGENTES_PATH)
    return _verificador_tokens


def get_limite_consultas() -> tokens_agentes.LimiteConsultas:
    global _limite_consultas
    if _limite_consultas is None:
        config = get_config()
        _limite_consultas = tokens_agentes.LimiteConsultas(
            config.limite_consultas_minuto, config.limite_consultas_dia
        )
    return _limite_consultas


def _es_local(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in ("127.0.0.1", "::1"):
        raise HTTPException(status_code=403, detail="Solo desde la PC del proxy")


# Auth dependencies
async def verify_proxy_token(
    request: Request,
    x_proxy_token: Annotated[str | None, Header(alias="X-Proxy-Token")] = None,
) -> None:
    """Token compartido (oficina) o token personal de asesor. Desde la VPN solo vale el
    personal: un proxy_token filtrado no sirve fuera de la oficina."""
    config = get_config()
    client_ip = request.client.host if request.client else "unknown"
    agente = get_verificador_tokens().verificar(x_proxy_token)
    compartido = x_proxy_token is not None and secrets.compare_digest(
        x_proxy_token, config.proxy_token
    )
    if agente is None and _ip_en_redes(client_ip, config.redes_vpn):
        raise HTTPException(
            status_code=401,
            detail="Desde fuera de la oficina se necesita tu token personal de asesor",
        )
    if not (compartido or agente):
        raise HTTPException(status_code=401, detail="Token de proxy invalido")

    if not _ip_in_allowed_networks(client_ip, config.allowed_networks):
        raise HTTPException(status_code=403, detail=f"IP no permitida: {client_ip}")
    if agente is not None:
        request.state.agente = agente


async def limitar_consulta_agente(request: Request) -> None:
    """Tope por asesor en las consultas que llegan a WinForce/Equifax (429 al pasarse)."""
    agente = getattr(request.state, "agente", None)
    if agente is not None and not get_limite_consultas().permitir(agente["id"]):
        raise HTTPException(
            status_code=429,
            detail="Demasiadas consultas seguidas. Espera un minuto e intenta de nuevo.",
        )


def _registrar_consulta_remota(agente: dict, ruta: str, estado: int) -> None:
    """Anota quien consulto y cuando. Best-effort; sin DNI, coordenadas ni query string."""
    registro = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "agente": agente["id"],
        "nombre": agente["nombre"],
        "ruta": ruta,
        "estado": estado,
    }
    with contextlib.suppress(Exception):
        CONSULTAS_REMOTAS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with CONSULTAS_REMOTAS_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


async def verify_admin_key(
    request: Request,
    x_admin_key: Annotated[str | None, Header(alias="X-Admin-Key")] = None,
) -> None:
    # El admin key da acceso total (incluye el proxy_token via /admin/config), asi
    # que se restringe a la PC del proxy igual que /local/* - nunca viaja por LAN.
    _es_local(request)
    config = get_config()
    if x_admin_key is None or not secrets.compare_digest(x_admin_key, config.admin_key):
        raise HTTPException(status_code=401, detail="Admin key invalida")


def _ip_en_redes(ip_str: str, networks: list[str]) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        return any(ip in ipaddress.ip_network(net) for net in networks)
    except ValueError:
        return False


def _ip_in_allowed_networks(ip_str: str, networks: list[str]) -> bool:
    """True si la IP de origen es loopback o esta en `allowed_networks`.

    Loopback (127.0.0.0/8, ::1) siempre se permite: es la propia PC del proxy
    usandolo como agente. No abre nada: /api/* sigue exigiendo X-Proxy-Token."""
    try:
        ip = ipaddress.ip_address(ip_str)
        return ip.is_loopback or any(ip in ipaddress.ip_network(net) for net in networks)
    except Exception:
        return False


async def _keepalive_loop(
    proxy_api: ProxyValidatorAPI, interval: float, stop: asyncio.Event
) -> None:
    """Corre _keepalive_tick() cada `interval` segundos hasta que se pida parar.

    Cada tick corre en un hilo (asyncio.to_thread) porque el cliente-core es
    sincrono (requests). Un tick que lanza no mata el loop."""
    log.info("keepalive: loop iniciado (intervalo %ss)", interval)
    # El primer tick va pronto (no tras un intervalo completo): si el arranque
    # no pudo confirmar el estado de la sesion, no queremos 900s de ventana
    # ciega con /health mintiendo.
    espera = min(KEEPALIVE_PRIMER_TICK_SEGUNDOS, interval)
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=espera)
            break  # se pidio parar
        except TimeoutError:
            pass
        try:
            resultado = await asyncio.to_thread(proxy_api._keepalive_tick)
            log.debug("keepalive: %s", resultado)
        except Exception:
            log.exception("keepalive: error inesperado en el tick (el loop sigue)")
        espera = interval
    log.info("keepalive: loop detenido")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    proxy_api = get_proxy_api()  # Inicializa singleton
    config = get_config()
    task: asyncio.Task | None = None
    if config.keepalive_enabled:
        stop = asyncio.Event()
        task = asyncio.create_task(
            _keepalive_loop(proxy_api, config.keepalive_interval_seconds, stop)
        )
        app.state.keepalive_stop = stop
        app.state.keepalive_task = task

    yield

    # Shutdown
    if task is not None:
        app.state.keepalive_stop.set()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    reset_config()


app = FastAPI(
    title="JSConnect Win Coverage Proxy",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _bitacora_asesores(request: Request, call_next):
    response = await call_next(request)
    agente = request.scope.get("state", {}).get("agente")
    if agente is not None:
        _registrar_consulta_remota(agente, request.url.path, response.status_code)
    return response


# ==================== ENDPOINTS PUBLICOS (AGENTES) ====================

@app.post(
    "/api/cobertura",
    response_model=CoberturaResponse,
    dependencies=[Depends(verify_proxy_token), Depends(limitar_consulta_agente)],
)
def api_cobertura(request: CoberturaRequest):
    proxy_api = get_proxy_api()
    result = proxy_api.validar_cobertura(request.lat, request.lon)
    return CoberturaResponse(**result)


@app.post(
    "/api/score",
    response_model=ScoreResponse,
    dependencies=[Depends(verify_proxy_token), Depends(limitar_consulta_agente)],
)
def api_score(request: ScoreRequest):
    proxy_api = get_proxy_api()
    result = proxy_api.validar_score(
        tipo_doc=request.tipo_doc,
        num_doc=request.num_doc,
        lat=request.lat,
        lon=request.lon,
        cobertura=request.cobertura or "SI",
    )
    return ScoreResponse(**result)


@app.get(
    "/api/direccion",
    dependencies=[Depends(verify_proxy_token), Depends(limitar_consulta_agente)],
)
async def api_direccion(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
):
    """Direccion de las coordenadas (Geofinder). Siempre 200: el agente decide el respaldo."""
    try:
        resultado = await asyncio.to_thread(get_geofinder().consultar, lat, lon)
    except direccion.DireccionNoDisponible as exc:
        return {"disponible": False, "motivo": str(exc), "direccion": None}
    return {"disponible": True, "motivo": "", "direccion": resultado}


@app.get("/api/capas", dependencies=[Depends(verify_proxy_token)])
async def api_capas(version: str | None = None):
    try:
        disponibles = await asyncio.to_thread(get_capas_cache().obtener)
    except CapasNoDisponiblesError:
        raise HTTPException(status_code=503, detail="Capas de venta no disponibles") from None
    if version == disponibles.version:
        return {"version": disponibles.version, "actualizado": False, "capas": None}
    return {
        "version": disponibles.version,
        "actualizado": True,
        "capas": geo.capas_a_json(disponibles.capas),
    }


@app.get("/api/version", dependencies=[Depends(verify_proxy_token)])
async def api_version():
    """Ultimo Release del agente (cacheado): evita que cada agente consulte GitHub."""
    try:
        release = await asyncio.to_thread(get_version_cache().obtener)
    except Exception:
        raise HTTPException(status_code=503, detail="Version no disponible") from None
    return {"release": release}


@app.get("/health", response_model=HealthResponse)
async def health():
    proxy_api = get_proxy_api()
    status = proxy_api.get_status()
    return HealthResponse(
        status="ok",
        version="dev",
        session_age=status["session_age"],
        logged_in=status["logged_in"],
        session_alive=status["session_alive"],
        geofinder=bool((get_config().geofinder_basic or "").strip()),
        login_configurado=status.get("login_configurado", False),
        autologin=status.get("autologin"),
    )


# ==================== ENDPOINTS ADMIN (OWNER) ====================

@app.get(
    "/admin/config",
    response_model=AdminConfigResponse,
    dependencies=[Depends(verify_admin_key)],
)
async def admin_config():
    config = get_config()
    return AdminConfigResponse(
        proxy_url=config.proxy_url,
        token=config.proxy_token,
        timeouts={
            "connect": 5,
            "read": config.request_timeout,
            "winforce_login": config.winforce_login_timeout,
            "winforce_cobertura": config.winforce_cobertura_timeout,
            "winforce_score": config.winforce_score_timeout,
        },
        version="dev",
    )


@app.post("/admin/login", dependencies=[Depends(verify_admin_key)])
async def admin_login(request: AdminCookieRequest):
    proxy_api = get_proxy_api()
    proxy_api.set_session_cookie(request.php_sessid, origen="admin_login")
    return {"ok": True, "message": "Cookie WinForce validada y guardada"}


@app.post("/admin/rotar", dependencies=[Depends(verify_admin_key)])
async def admin_rotar(request: AdminCookieRequest):
    proxy_api = get_proxy_api()
    proxy_api.set_session_cookie(request.php_sessid, origen="admin_rotar")
    return {"ok": True, "message": "Cookie rotada y guardada en keyring"}


@app.get(
    "/admin/status",
    response_model=AdminStatusResponse,
    dependencies=[Depends(verify_admin_key)],
)
async def admin_status():
    proxy_api = get_proxy_api()
    status = proxy_api.get_status()
    return AdminStatusResponse(
        logged_in=status["logged_in"],
        session_age=status["session_age"],
        creds_updated=status["creds_updated"],
        proxy_version=status["proxy_version"],
        session_alive=status["session_alive"],
        keepalive=KeepaliveStatus(**status["keepalive"]),
        sesion_eventos=_leer_eventos_sesion(),
        login_configurado=status.get("login_configurado", False),
        autologin=status.get("autologin"),
    )


# ==================== ENDPOINTS LOCALES (EXTENSION DE CHROME) ====================
# La extension corre en el navegador del owner, en la misma PC del proxy, y renueva
# la sesion con la PHPSESSID de su login normal de WinForce. Una peticion desde
# 127.0.0.1 ya es de confianza (no hace falta admin key); ademas el proxy valida
# la cookie contra WinForce antes de guardarla.

@app.post("/local/renovar", dependencies=[Depends(_es_local)])
async def local_renovar(request: AdminCookieRequest):
    proxy_api = get_proxy_api()
    proxy_api.set_session_cookie(request.php_sessid, origen="extension")
    return {"ok": True, "message": "Sesion renovada desde la extension"}


@app.post("/local/credenciales", dependencies=[Depends(verify_admin_key)])
async def local_credenciales(request: LoginCredRequest):
    """Credencial del autologin. Exige admin key (ademas de loopback): quien la
    cambia decide con que cuenta entra el proxy. Nunca devuelve lo recibido."""
    try:
        await asyncio.to_thread(
            get_proxy_api().guardar_credencial_login, request.usuario, request.password
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"ok": True, "message": "Credencial del autologin guardada en el keyring del proxy"}


@app.post("/local/freno", dependencies=[Depends(verify_admin_key)])
async def local_freno(request: FrenoRequest):
    """Frenado del autologin (perfil o personalizado). Se aplica sin reiniciar."""
    try:
        get_proxy_api().configurar_freno(request.perfil, request.minutos)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"ok": True, "message": "Frenado del autologin actualizado"}


@app.get("/local/estado", dependencies=[Depends(_es_local)])
async def local_estado():
    status = get_proxy_api().get_status()
    return {
        "session_alive": status["session_alive"],
        "session_dead_since": status["keepalive"]["session_dead_since"],
    }


# ==================== ERROR HANDLERS ====================

@app.exception_handler(SesionCaducadaError)
async def sesion_caducada_handler(request: Request, exc: SesionCaducadaError):
    # 503, no 502: es "servicio temporalmente no disponible", y se resuelve solo
    # cuando el owner renueva la cookie. Retry-After orienta al cliente.
    return JSONResponse(
        status_code=503,
        headers={"Retry-After": "120"},
        content={
            "detail": str(exc),
            "codigo": exc.code,
            "owner_avisado": True,
        },
    )


@app.exception_handler(core_api.LoginError)
async def login_error_handler(request: Request, exc: core_api.LoginError):
    return JSONResponse(
        status_code=401, content={"detail": f"Error de login WinForce: {exc}"}
    )


@app.exception_handler(core_api.ScoreError)
async def score_error_handler(request: Request, exc: core_api.ScoreError):
    log.warning("502 en %s: %s", request.url.path, exc)
    return JSONResponse(status_code=502, content={"detail": f"Error de score: {exc}"})


@app.exception_handler(core_api.APIError)
async def api_error_handler(request: Request, exc: core_api.APIError):
    log.warning("502 en %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=502, content={"detail": f"Error API WinForce: {exc}"}
    )


if __name__ == "__main__":
    import uvicorn

    # Sin esto el nivel raiz es WARNING y los log.info de sesion/relogin no se
    # verian; los warning saldrian por el handler de ultimo recurso, sin hora.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    config = get_config()
    uvicorn.run(app, host=config.proxy_host, port=config.proxy_port)
