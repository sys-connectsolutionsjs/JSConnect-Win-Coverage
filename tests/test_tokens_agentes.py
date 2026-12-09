"""Tokens del proxy por asesor (remotos por VPN): alta, baja, verificacion y limite."""

import json
import os

import pytest

from validator_app.proxy import tokens_agentes as ta


class _Runner:
    def __init__(self):
        self.llamadas = []

    def __call__(self, args, **kwargs):
        self.llamadas.append(args)


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / ta.ARCHIVO


def test_crear_devuelve_token_y_no_lo_guarda_en_claro(ruta):
    nuevo = ta.crear(ruta, "Ana Perez", runner=_Runner())
    assert len(nuevo["token"]) == 64
    assert nuevo["nombre"] == "Ana Perez"
    texto = ruta.read_text(encoding="utf-8")
    assert nuevo["token"] not in texto
    datos = json.loads(texto)
    assert datos["agentes"][0]["id"] == nuevo["id"]


def test_crear_aplica_acl_restringida(ruta):
    runner = _Runner()
    ta.crear(ruta, "Ana", runner=runner)
    assert any(args[0] == "icacls" and "*S-1-5-18:F" in args for args in runner.llamadas)


def test_verificar_token_valido_y_malo(ruta):
    nuevo = ta.crear(ruta, "Ana", runner=_Runner())
    verificador = ta.VerificadorTokens(ruta)
    agente = verificador.verificar(nuevo["token"])
    assert agente == {"id": nuevo["id"], "nombre": "Ana"}
    assert verificador.verificar("f" * 64) is None
    assert verificador.verificar("") is None


def test_verificar_sin_archivo_devuelve_none(ruta):
    assert ta.VerificadorTokens(ruta).verificar("a" * 64) is None


def test_revocar_corta_solo_a_ese_asesor(ruta):
    ana = ta.crear(ruta, "Ana", runner=_Runner())
    beto = ta.crear(ruta, "Beto", runner=_Runner())
    verificador = ta.VerificadorTokens(ruta)
    assert verificador.verificar(ana["token"]) is not None

    ta.revocar(ruta, ana["id"], runner=_Runner())
    os.utime(ruta, ns=(1, os.stat(ruta).st_mtime_ns + 10_000_000))

    assert verificador.verificar(ana["token"]) is None
    assert verificador.verificar(beto["token"]) is not None


def test_revocar_id_inexistente_falla(ruta):
    ta.crear(ruta, "Ana", runner=_Runner())
    with pytest.raises(ta.TokensError):
        ta.revocar(ruta, "no-existe", runner=_Runner())


def test_listar_no_expone_hash(ruta):
    ana = ta.crear(ruta, "Ana", runner=_Runner())
    ta.revocar(ruta, ana["id"], runner=_Runner())
    lista = ta.listar(ruta)
    assert lista[0]["nombre"] == "Ana"
    assert lista[0]["activo"] is False
    assert lista[0]["revocado"]
    assert "sha256" not in lista[0]
    assert ta.listar(ruta.with_name("otro.json")) == []


@pytest.mark.parametrize("nombre", ["", "   ", "a" * 41, "Ana'; rm", 'Ana"x', "Ana\nBeto"])
def test_nombre_invalido(ruta, nombre):
    with pytest.raises(ta.TokensError):
        ta.crear(ruta, nombre, runner=_Runner())


def test_nombre_duplicado_activo_falla(ruta):
    ta.crear(ruta, "Ana", runner=_Runner())
    with pytest.raises(ta.TokensError):
        ta.crear(ruta, "ana", runner=_Runner())


def test_limite_por_minuto_y_por_dia():
    reloj = [1000.0]
    limite = ta.LimiteConsultas(por_minuto=2, por_dia=3, reloj=lambda: reloj[0])
    assert limite.permitir("a") is True
    assert limite.permitir("a") is True
    assert limite.permitir("a") is False
    assert limite.permitir("b") is True

    reloj[0] += 61
    assert limite.permitir("a") is True
    assert limite.permitir("a") is False

    reloj[0] += 61
    assert limite.permitir("a") is False

    reloj[0] += 86400
    assert limite.permitir("a") is True
