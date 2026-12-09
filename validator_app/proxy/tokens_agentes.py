"""Tokens del proxy por asesor, revocables (asesores remotos por VPN).

`tokens_agentes.json` vive junto a config.yaml en la PC del proxy (gitignored, ACL de
SYSTEM+Administradores como config.yaml). Guarda solo el SHA-256 de cada token: el
token en claro se muestra una vez, al crearlo, en la consola owner. El proxy relee el
archivo cuando cambia, sin reiniciar el servicio.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

from validator_app.proxy.secretos import _aplicar_acl

ARCHIVO = "tokens_agentes.json"

_NOMBRE_VALIDO = re.compile(r"^[\w .\-]{1,40}$")


class TokensError(Exception):
    """Error legible por el owner (se muestra tal cual en la consola)."""


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _leer(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"agentes": []}
    except (OSError, ValueError) as exc:
        raise TokensError(f"No se pudo leer {ruta}: {exc}") from exc
    if not isinstance(datos, dict) or not isinstance(datos.get("agentes"), list):
        raise TokensError(f"{ruta} no tiene el formato esperado")
    return datos


def _escribir(ruta: Path, datos: dict, runner) -> None:
    temporal = ruta.with_suffix(".tmp")
    try:
        temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporal, ruta)
    except OSError as exc:
        raise TokensError(f"No se pudo escribir {ruta}: {exc}") from exc
    _aplicar_acl(ruta, runner)


def validar_nombre(nombre: str) -> str:
    limpio = (nombre or "").strip()
    if not _NOMBRE_VALIDO.match(limpio):
        raise TokensError(
            "Nombre invalido: de 1 a 40 caracteres, solo letras, numeros, espacios, '.', '-' o '_'."
        )
    return limpio


def crear(ruta: Path, nombre: str, runner=subprocess.run) -> dict:
    """Da de alta a un asesor. Devuelve {"id", "nombre", "token"}; el token no se guarda."""
    nombre = validar_nombre(nombre)
    datos = _leer(ruta)
    if any(a["activo"] and a["nombre"].lower() == nombre.lower() for a in datos["agentes"]):
        raise TokensError(f"Ya hay un asesor activo llamado '{nombre}'.")
    token = secrets.token_hex(32)
    agente = {
        "id": f"ag-{secrets.token_hex(4)}",
        "nombre": nombre,
        "sha256": _hash(token),
        "activo": True,
        "creado": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "revocado": None,
    }
    datos["agentes"].append(agente)
    _escribir(ruta, datos, runner)
    return {"id": agente["id"], "nombre": nombre, "token": token}


def revocar(ruta: Path, id_agente: str, runner=subprocess.run) -> None:
    datos = _leer(ruta)
    for agente in datos["agentes"]:
        if agente["id"] == id_agente:
            agente["activo"] = False
            agente["revocado"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _escribir(ruta, datos, runner)
            return
    raise TokensError(f"No existe el asesor '{id_agente}'.")


def listar(ruta: Path) -> list[dict]:
    return [
        {k: a.get(k) for k in ("id", "nombre", "activo", "creado", "revocado")}
        for a in _leer(ruta)["agentes"]
    ]


class VerificadorTokens:
    """Verifica tokens contra el archivo, releyendolo solo cuando cambia (mtime)."""

    def __init__(self, ruta: Path):
        self._ruta = ruta
        self._firma: tuple[int, int] | None = None
        self._activos: list[dict] = []
        self._lock = threading.Lock()

    def _recargar(self) -> None:
        try:
            st = self._ruta.stat()
        except OSError:
            self._firma, self._activos = None, []
            return
        firma = (st.st_mtime_ns, st.st_size)
        if firma == self._firma:
            return
        with contextlib.suppress(TokensError):
            self._activos = [a for a in _leer(self._ruta)["agentes"] if a.get("activo")]
            self._firma = firma

    def verificar(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self._lock:
            self._recargar()
            buscado = _hash(token)
            for agente in self._activos:
                if secrets.compare_digest(buscado, agente.get("sha256", "")):
                    return {"id": agente["id"], "nombre": agente["nombre"]}
        return None


class LimiteConsultas:
    """Ventana deslizante en memoria por asesor: N por minuto y M por 24 h."""

    def __init__(self, por_minuto: int, por_dia: int, reloj=time.monotonic):
        self._por_minuto = por_minuto
        self._por_dia = por_dia
        self._reloj = reloj
        self._marcas: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def permitir(self, id_agente: str) -> bool:
        with self._lock:
            ahora = self._reloj()
            marcas = self._marcas.setdefault(id_agente, deque())
            while marcas and ahora - marcas[0] >= 86400:
                marcas.popleft()
            ultimo_minuto = sum(1 for t in marcas if ahora - t < 60)
            if len(marcas) >= self._por_dia or ultimo_minuto >= self._por_minuto:
                return False
            marcas.append(ahora)
            return True
