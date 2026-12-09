"""Configuracion del proxy local (Pydantic Settings).

Lee de config.yaml + variables de entorno (precedencia: env > yaml > defaults).
config.yaml es GITIGNORED - solo existe en la PC del proxy.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

# config.yaml vive JUNTO a este modulo, no en el cwd. El servicio de Windows
# arranca con cwd = raiz del repo, asi que una ruta relativa no lo encontraria.
log = logging.getLogger(__name__)

_CONFIG_YAML = Path(__file__).resolve().parent / "config.yaml"


def _expand_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


class ProxyConfig(BaseSettings):
    # Servidor
    proxy_host: str = "0.0.0.0"
    proxy_port: int = 8080

    # Autenticacion (requeridos - se generan en install_service.bat)
    proxy_token: Annotated[str, Field(min_length=64, max_length=64)]
    admin_key: Annotated[str, Field(min_length=64, max_length=64)]

    # Keyring para credenciales WinForce
    win_keyring_service: str = "JSWinProxy"
    win_keyring_user: str = "credentials"

    # Timeouts
    session_max_idle_seconds: int = 120
    request_timeout: int = 30
    winforce_login_timeout: int = 30
    winforce_cobertura_timeout: int = 30
    winforce_score_timeout: int = 90

    # Keepalive ("latido perezoso"): pinga WinForce solo si no hubo trafico real
    # de los agentes dentro del intervalo. 900s validado en la corrida v3.
    keepalive_enabled: bool = True
    keepalive_interval_seconds: int = 900

    # Aviso al owner cuando la sesion WinForce muere/revive (Etapa R). Opcional:
    # vacio = capa desactivada. Si se pone, el proxy hace POST {"text": ...} a
    # esta URL (forma que aceptan Teams, Slack y Discord). Para owner remoto o
    # varias oficinas; el Evento de Windows + la extension cubren el caso local.
    alert_webhook_url: str = ""

    # Autologin desatendido (plan Proxy 24/7): al morir la sesion, el proxy vuelve a
    # entrar solo con la credencial guardada en su keyring (consola owner o
    # rotate_creds --guardar-login). El frenado entre intentos fallidos se elige en la
    # consola owner (autologin_freno.json, no aqui); la pausa salta si la sesion muere dos
    # veces seguidas a menos de `autologin_muerte_rapida_s` de un autologin (otra persona
    # entrando con la misma cuenta).
    autologin_enabled: bool = True
    autologin_muerte_rapida_s: int = 600
    # Cuanto espera la consulta de un agente a que el autologin renueve la sesion antes de
    # responder 503. Holgura frente a los 30 s de lectura del agente (client.py).
    autologin_espera_consulta_s: float = 15

    # Reglas de venta por zona (mapa de Google My Maps exportado como KML). La URL es
    # informacion del negocio: va SOLO en config.yaml (gitignored), nunca en el repo publico.
    # Vacia = no se descarga y los agentes usan las reglas embebidas en su .exe.
    capas_kml_url: str = ""
    capas_ttl_seconds: int = 86400

    # Geofinder (direccion de unas coordenadas, API de Equifax que usa WinForce).
    # Credencial `Authorization: Basic ...` del OAuth de la app; SOLO en config.yaml
    # (gitignored). Vacia = el agente usa el respaldo de OpenStreetMap con aviso.
    geofinder_basic: str = ""

    # Redes permitidas (LAN + Tailscale CGNAT)
    allowed_networks: list[str] = [
        "192.168.0.0/16",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "100.64.0.0/10",
    ]

    # Asesores remotos (VPN NetBird/WireGuard, tarea 7i): desde estas redes solo vale un token
    # personal de asesor (tokens_agentes.json), nunca el proxy_token compartido de la oficina.
    # El limite cuenta solo las consultas que llegan a WinForce/Equifax, por asesor.
    redes_vpn: list[str] = ["100.64.0.0/10"]
    limite_consultas_minuto: int = 30
    limite_consultas_dia: int = 1500

    # Base URL WinForce
    winforce_base_url: str = "https://appwinforce.win.pe"
    winforce_controllers: str = "https://appwinforce.win.pe/controllers"

    model_config = SettingsConfigDict(
        yaml_file=_CONFIG_YAML,
        yaml_file_encoding="utf-8",
        env_prefix="PROXY_",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Precedencia: kwargs de init > variables PROXY_* > config.yaml > defaults.
        # (docstring del modulo: "env > yaml > defaults")
        return (
            init_settings,
            env_settings,
            YamlConfigSettingsSource(settings_cls),
            file_secret_settings,
        )

    @model_validator(mode="before")
    @classmethod
    def _claves_vacias_usan_default(cls, datos):
        """Una clave sin valor en config.yaml (YAML la lee como nulo) usa el valor por
        defecto: antes tumbaba el servicio al arrancar (2026-10-30)."""
        if not isinstance(datos, dict):
            return datos
        vacias = sorted(k for k, v in datos.items() if v is None)
        if vacias:
            log.warning(
                "config.yaml: claves sin valor, se usa el valor por defecto: %s",
                ", ".join(vacias),
            )
        return {k: v for k, v in datos.items() if v is not None}

    @field_validator("allowed_networks", "redes_vpn", mode="before")
    @classmethod
    def _parse_networks(cls, v):
        if isinstance(v, str):
            return [net.strip() for net in v.split(",")]
        return v

    @property
    def proxy_url(self) -> str:
        return f"http://{self.proxy_host}:{self.proxy_port}"

    @property
    def proxy_local_url(self) -> str:
        """URL para llamadas que se originan en la MISMA PC que el proxy.

        `proxy_url` usa `proxy_host`, que en produccion es `0.0.0.0` (bind de
        escucha, no un destino valido para un cliente). `rotate_creds.py`
        siempre corre en la PC del proxy, asi que sus llamadas van a
        `127.0.0.1`, nunca a `proxy_host`.
        """
        return f"http://127.0.0.1:{self.proxy_port}"

    @property
    def winforce_controllers_url(self) -> str:
        return self.winforce_controllers


_config: ProxyConfig | None = None


def get_config() -> ProxyConfig:
    global _config
    if _config is None:
        _config = ProxyConfig()
    return _config


PROXY_LOCAL_URL_POR_DEFECTO = "http://127.0.0.1:8080"

# La extension que arma install_service.bat (_instalar_extension.py) lleva el
# puerto REAL de config.yaml y, a diferencia de config.yaml, es legible sin elevar.
_EXTENSION_BACKGROUND = Path(__file__).resolve().parent / ".extension_build" / "background.js"
_RE_PROXY_EXTENSION = re.compile(r'const PROXY = "(http://127\.0\.0\.1:\d+)"')


def proxy_local_url_seguro() -> str:
    """URL local del proxy sin exigir que config.yaml sea legible.

    config.yaml tiene ACL de SYSTEM+Administradores: un proceso NO elevado del
    owner (icono "Renovar sesion WinForce", consola owner) recibe PermissionError
    al leerlo. Para /local/* solo hace falta el puerto: se toma de la extension
    generada por el instalador y, si no esta, del puerto por defecto."""
    try:
        return get_config().proxy_local_url
    except Exception:
        pass
    try:
        m = _RE_PROXY_EXTENSION.search(_EXTENSION_BACKGROUND.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    except OSError:
        pass
    return PROXY_LOCAL_URL_POR_DEFECTO


def reset_config() -> None:
    global _config
    _config = None
