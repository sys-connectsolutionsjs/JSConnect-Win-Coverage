# ResumenDelDia.md — Historial del día

Fecha: (se fija al abrir la proxima sesion)

## Rotación del resumen anterior

El detalle íntegro del 2026-12-09 quedó en `resumenes/2026-12-09.md` y su entrada
condensada en `HistorialResumenes.md`.

## Qué se hizo hoy

- (nada todavía)

## Pendiente al iniciar

- **Actualizar el proxy de la oficina** con el código de `v2026.12.09` (`tools/empaquetar_actualizacion_proxy.ps1` + `robocopy`, ver docs/proxy-deploy.md). Activa los tokens por asesor y `/api/version`; luego probar la actualización al abrir con un `.exe` real (AGENTS 12).
- **VPN (AGENTS 7i)**, siguiendo `docs/vpn-netbird.md`:
  - cuenta de Oracle: cambiar la contraseña que quedó a la vista en el chat, doble factor, Pay As You Go y alerta de US$1;
  - VM A1 en Santiago (si sale "Out of capacity", reintentar), puertos en la VCN **y** en `iptables`, DuckDNS, NetBird y el panel (sin "Default", grupo `pendientes`);
  - NetBird como servicio en la PC del proxy;
  - tokens desde la consola owner, piloto con 2 asesores, copias semanales con simulacro y despliegue por tandas.
- Opcional: cambiar en `tests/test_proxy.py:899` las IP públicas reales de la oficina por IP de ejemplo.
- Prototipo web en la rama `worktree-prototipo-web` (AGENTS 13): faltan `index.html`, `galeria.css` y `README.md` de la galería, 9 tests en rojo y 17 errores de `ruff`; revisarlo en Chromium y que el owner elija una variante.
- "Reiniciar servicio" (confirmación de 1 s) y medir la detección en `consulta_reintentada`; identificar a quien usa la cuenta del proxy en el día.
- Confirmar que los asesores pasan a `v2026.12.09` y recoger su opinión sobre las tarjetas (AGENTS 7h).
- Después: mini PC (7d), alto de la consola owner (7g), cobertura observada (7e); reactivar agentes (**NO borrar `huellas_legacy()`**).
