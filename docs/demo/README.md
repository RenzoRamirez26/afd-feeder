# Dashboard demo (GitHub Pages)

**<https://renzoramirez26.github.io/afd-feeder/demo/>**

This is the AFD dashboard running in **demo mode, with no feeder behind it**. The page asks for
`/api/status`, gets no answer from GitHub Pages, and falls back to its built-in stand-in: made-up
hopper readings, a made-up day of history, and buttons that act on that local data only. Nothing
here talks to real hardware.

The live version is the same page served by a feeder:

- `make sim` runs `software/sim/sim_server.py`, the simulated feeder, at <http://localhost:8080>.
- The ESP32 serves it at <http://afd.local> on the same Wi-Fi.

## Keeping it current

`index.html` here is a copy of `software/dashboard/index.html`. Do not edit it. After changing the
dashboard, run this and commit the result:

```bash
make demo-sync
```

QR code for the demo URL: [`../images/demo_pages_qr.svg`](../images/demo_pages_qr.svg).
