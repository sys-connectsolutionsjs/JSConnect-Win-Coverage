"""Aislamiento global de la suite.

Sin esto, cualquier test que ejerza codigo con `keyring.set_password` escribe en
el almacen de credenciales real del sistema. En concreto
`test_set_session_cookie_limpia_session_dead_since` guardaba
`{"PHPSESSID": "cookie-nueva"}` en `JSWinProxy/credentials_cookies` -- la misma
clave que el proxy lee al arrancar (`server._load_session_cookies`) -- y dejaba
la sesion del proxy envenenada: al reiniciar restauraba esa cookie de pega,
reportaba `logged_in: true` y todo `/api/*` fallaba con el HTML de login.

El fixture es autouse: cada test corre contra un keyring en memoria y el estado
no cruza de un test a otro ni sale al sistema.
"""

import keyring
import pytest


@pytest.fixture(autouse=True)
def keyring_en_memoria(monkeypatch):
    """Reemplaza las funciones de modulo de `keyring` por un dict por test."""
    store: dict[tuple[str, str], str] = {}

    monkeypatch.setattr(keyring, "get_password", lambda s, u: store.get((s, u)))
    monkeypatch.setattr(
        keyring, "set_password", lambda s, u, p: store.__setitem__((s, u), p)
    )
    monkeypatch.setattr(
        keyring, "delete_password", lambda s, u: store.pop((s, u), None)
    )

    return store


@pytest.fixture(autouse=True)
def avisos_capturados(monkeypatch):
    """El aviso al owner (Etapa R) escribe en el Registro de Eventos de Windows
    (`eventcreate`) y hace POST a un webhook. En los tests eso es un efecto de
    sistema real -- el mismo tipo de fuga que motivó `keyring_en_memoria`.

    Este fixture autouse sustituye `_disparar_aviso` por un registrador
    síncrono: cada `(evento, detalle)` va a la lista que devuelve el fixture, sin
    hilos, sin subprocess, sin red. Los tests que quieran verificar el aviso
    piden `avisos_capturados` y assertan sobre la lista.
    """
    from validator_app.proxy import server

    eventos: list[tuple[str, str]] = []
    monkeypatch.setattr(
        server.ProxyValidatorAPI,
        "_disparar_aviso",
        lambda self, evento, detalle="": eventos.append((evento, detalle)),
    )
    return eventos


@pytest.fixture(autouse=True)
def sin_config_yaml_real(monkeypatch, tmp_path):
    """`ProxyConfig` lee `validator_app/proxy/config.yaml` de la PC donde corren los
    tests. En una PC con el proxy instalado ese archivo existe (con ACL SYSTEM y
    Administradores, ilegible sin elevar) y hacia fallar `test_proxy.py` con
    PermissionError. Cada test apunta `yaml_file` a un archivo inexistente."""
    from validator_app.proxy import config as proxy_config

    monkeypatch.setitem(
        proxy_config.ProxyConfig.model_config, "yaml_file", tmp_path / "sin-config.yaml"
    )


@pytest.fixture(autouse=True)
def bitacora_sesion_aislada(monkeypatch, tmp_path):
    """La bitacora de eventos de sesion (`EVENTOS_LOG_PATH`) vive junto a
    `logs/` en la raiz del repo. Sin aislar, la suite escribiria ahi -- mismo
    tipo de fuga que motivo `keyring_en_memoria`. Cada test usa su propio
    archivo en `tmp_path`."""
    from validator_app.proxy import server

    monkeypatch.setattr(server, "EVENTOS_LOG_PATH", tmp_path / "sesion_eventos.jsonl")


@pytest.fixture(autouse=True)
def sin_espera_de_confirmacion(monkeypatch):
    """`_confirmar_muerte` espera `SESSION_CONFIRM_DELAY_SECONDS` antes de
    reintentar; en los tests esa espera se pone a 0 para no volverlos lentos."""
    from validator_app.proxy import server

    monkeypatch.setattr(server, "SESSION_CONFIRM_DELAY_SECONDS", 0.0)


@pytest.fixture(autouse=True)
def autologin_capturado(monkeypatch):
    """El autologin (plan Proxy 24/7) lanza un hilo que abre Chromium contra
    Microsoft. En los tests eso seria red real y un navegador: este fixture
    sustituye `_lanzar_hilo` por un registrador. Los tests que quieran correr el
    autologin llaman a `_ejecutar_autologin()` directamente, con
    `autologin.login_automatico` monkeypatcheado."""
    from validator_app.proxy import server

    lanzados: list = []
    monkeypatch.setattr(
        server.ProxyValidatorAPI, "_lanzar_hilo", lambda self, target: lanzados.append(target)
    )
    return lanzados


@pytest.fixture(autouse=True)
def autologin_freno_path(monkeypatch, tmp_path):
    """El frenado elegido en la consola owner se guarda en
    `validator_app/proxy/autologin_freno.json` (junto al proxy). Sin aislar, un test
    dejaria ahi un frenado de pega que el servicio real leeria al arrancar."""
    from validator_app.proxy import server

    ruta = tmp_path / "autologin_freno.json"
    monkeypatch.setattr(server, "FRENO_PATH", ruta)
    return ruta


@pytest.fixture(autouse=True)
def asesores_remotos_aislados(monkeypatch, tmp_path):
    """Los tokens por asesor y su bitacora viven junto al proxy real: en la PC del proxy
    un test leeria tokens verdaderos o ensuciaria `logs/consultas_remotas.jsonl`."""
    from validator_app.proxy import server

    monkeypatch.setattr(server, "TOKENS_AGENTES_PATH", tmp_path / "tokens_agentes.json")
    monkeypatch.setattr(server, "CONSULTAS_REMOTAS_LOG_PATH", tmp_path / "consultas.jsonl")
    monkeypatch.setattr(server, "_verificador_tokens", None)
    monkeypatch.setattr(server, "_limite_consultas", None)
