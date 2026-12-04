# Third-party notices

## Included in this repository

**Alpine.js v3.14.1** (https://alpinejs.dev), copied into `software/dashboard/index.html`, `docs/demo/index.html`
and the firmware's `dashboard_html.h`.

```
MIT License

Copyright © 2019-2021 Caleb Porzio and contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

**Reference documents** in `docs/references/`: course handouts from Delaware State University and D. M. Gatlin III,
"Principles of Fish Nutrition," SRAC Publication No. 5003 (2010). Copyright stays with their authors.

## Used but not included

These are installed separately when you build or run the project; their licenses apply to them.

| Component | Used by | License |
|---|---|---|
| Arduino core for the ESP32 (Espressif) | Firmware | LGPL-2.1 |
| ArduinoJson (Benoît Blanchon) | Firmware, PC test harness | MIT |
| HX711 (Bogdan Necula) | Firmware | MIT |
| RTClib (Adafruit) | Firmware | MIT |
| build123d, CadQuery | CAD | Apache-2.0 |
| NumPy, Matplotlib, ReportLab, segno | Models, drawings, documents | BSD-3-Clause, Matplotlib (PSF-based), BSD, BSD-3-Clause |
| InfluxDB, Grafana | Optional telemetry stack | MIT, AGPL-3.0 |
