# ResumenDelDia.md — Historial del día

Fecha: 2026-12-09

## Rotación del resumen anterior

El detalle íntegro del 2026-11-20 quedó en `resumenes/2026-11-20.md` y su entrada
condensada en `HistorialResumenes.md`.

## Qué se hizo hoy

- **VPN para los remotos — verificación en el router (Chrome)**:
  - el router es el Huawei EG8145X6-10 de Win;
  - su IP WAN es `10.124.x.x` (privada) y la pública es otra: la oficina está detrás de **CGNAT**;
  - no hay IPv6 pública.
  - WireGuard en el router o con reenvío de puertos **no es posible**. Web/PWA tampoco lo resuelve: el
    navegador también tendría que llegar al proxy.
  - El owner eligió **NetBird propio en Oracle Cloud Always Free** (panel web oficial, para su sucesor).
- **Tokens del proxy por asesor (AGENTS 7i), con TDD, 754 → 795 tests, `ruff` limpio, sin commit**:
  - `validator_app/proxy/tokens_agentes.py`: guarda solo el SHA-256, con ACL, relectura por mtime y límite por
    asesor.
  - `server.verify_proxy_token`: desde `redes_vpn` (`100.64.0.0/10`) solo vale el token personal; el compartido da
    401.
  - Límite de 30 por minuto y 1500 por día en cobertura, score y dirección (429). Registro en
    `logs/consultas_remotas.jsonl`, sin DNI.
  - Cliente: `ProxyLimiteError`, el 401 muestra el motivo, y `zonas.linea_estado` ya no culpa a WinForce.
  - Consola owner: botón "Asesores remotos..." en el pie (la consola sigue en 836 px), con un UAC por operación.
  - Sin endpoints `/admin/agentes`: la consola escribe el archivo, igual que con `config.yaml`.
  - Docs: arquitectura, README (es/en), `config.yaml.example`, PlanesAprobados, TestingLog y AGENTS 7i.
- Una sesión aparte escribió el runbook `docs/vpn-netbird.md` y la decisión en `vpn.md`.

## Pendiente al iniciar

### Prototipo web (retomar aquí; rama `worktree-prototipo-web`)

- La rama `worktree-prototipo-web` y `main` ya están subidas a origin (comprobado 2026-12-09).
- **Faltan 3 archivos** en `validator_app/web/prototipos/`: `index.html` (galería con enlaces a `bento/index.html`, `panel/index.html`, `pasos/index.html`, `compacta/index.html` y `protagonista/index.html`, una miniatura hecha solo con CSS y una línea por variante), `galeria.css` y `README.md` (con la política "Browser Support: solo Chromium/WebView2 reciente; se permiten funciones Newly available sin polyfills" y cómo abrir la galería). Sin URLs `http(s)://` ni `onclick` en línea.
- **Tests**: hoy 869 pasan y 9 fallan. Siete por los 3 archivos de arriba; dos reales: `base.css` no contiene `dialog::backdrop` literal (usa `dialog.dialogo::backdrop`) y `panel.css` no declara `::view-transition-group`. `ruff check tests/test_web_nucleo_js.py` da 17 errores (líneas de más de 100 caracteres y orden de imports).
- **Revisar en un Chromium real** (la venv ya tiene Playwright y Chromium): capturas a 1000×700 y a pantalla completa, en claro y oscuro, con los 7 casos de prueba y la consola sin errores. Lo más probable que falle: el layout de `bento`, las transiciones de vista de `pasos` y `protagonista`, y el `<details>` animado de `compacta`.
- **Probar a mano**: copiar al portapapeles abriendo el archivo con `file://`, cierre con clic fuera (`closedby="any"`) en los diálogos, foco al cambiar de paso en `pasos` y los esqueletos de carga.
- **Documentar**: README raíz (es/en), y la política de navegadores en AGENTS.md (la sugiere la skill).
- **El owner elige** una variante o una mezcla; entonces la Fase B (conectar con Python), no empezada.

### Otros pendientes

- **Actualizar el proxy** para que exista `/api/version` (ver docs/proxy-deploy.md) y **probar la actualización al abrir** con un `.exe` real: uno más viejo con un Release más nuevo; repetir sin red (avisa y entra) y con el proxy apagado (cae a GitHub). Los agentes en `v2026.11.03` se actualizan una vez a mano desde ⚙ → "Buscar actualizaciones".
- VPN (AGENTS 7i):
  - commit de los tokens por asesor y un Release (proxy + agente);
  - montar NetBird siguiendo `docs/vpn-netbird.md`;
  - crear los tokens en la consola;
  - piloto con 2 asesores.
- "Reiniciar servicio" (confirmación de 1 s) y, en la próxima muerte, ver en `consulta_reintentada` que la detección baja a ~1.5 s. Probar a más de 10 min de la anterior.
- Owner: identificar a quien usa la cuenta del proxy en el día (o darle otra) y medir un día laboral.
- Confirmar que los asesores se actualizan a `v2026.11.03` y recoger su opinión sobre las tarjetas (AGENTS 7h).
- Apagar el conector "Claude Docs" en claude.ai → Configuración → Conectores (opcional).
- Después: mini PC (7d), alto de la consola owner (7g), cobertura observada (7e); reactivar agentes (**NO borrar `huellas_legacy()`**).
