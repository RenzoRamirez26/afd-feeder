#!/usr/bin/env python3
"""
Make a QR code for the dashboard URL, so a phone can open the feeder by scanning it.

    python3 software/tools/make_qr.py                      # http://<this laptop's LAN IP>:8080 (the simulator)
    python3 software/tools/make_qr.py http://afd.local     # the real feeder's mDNS name
    python3 software/tools/make_qr.py URL --out path/to/file.svg --scale 8

The default output, docs/images/demo_qr.*, is git-ignored. The committed code for the
real feeder is regenerated only with an explicit --out docs/images/dashboard_qr.svg.

Writes an SVG with the URL as a caption under the code, a plain PNG beside it, and a
.txt sidecar holding the URL (the PNG writer has no text rendering without Pillow).
The code is also printed to the terminal so it can be scanned straight off the screen.

Needs the `segno` package (pure Python, in requirements.txt).
"""
import argparse
import html
import re
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "docs" / "images" / "demo_qr.svg"   # git-ignored; the committed afd.local code is dashboard_qr.svg
SIM_PORT = 8080


def lan_ip() -> str:
    """The address this machine uses to reach the LAN. Connecting a UDP socket sends nothing."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 53))
            return s.getsockname()[0]
    except OSError:
        return "localhost"


def captioned_svg(qr, url: str, scale: int, border: int) -> str:
    """segno's inline SVG wrapped in a document with a text caption below the code."""
    inner = qr.svg_inline(scale=scale, border=border, dark="#000", light="#fff")
    m = re.fullmatch(r"<svg[^>]*>(.*)</svg>\s*", inner, re.S)
    if not m:
        raise SystemExit("unexpected SVG from segno; upgrade segno")
    w, h = qr.symbol_size(scale=scale, border=border)
    font = max(11, round(scale * 1.6))
    band = font * 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h + band}" viewBox="0 0 {w} {h + band}">\n'
        f'<rect width="{w}" height="{h + band}" fill="#fff"/>\n'
        f"{m.group(1)}\n"
        f'<text x="{w / 2}" y="{h + font * 1.25}" text-anchor="middle" '
        f'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" font-size="{font}" fill="#000">'
        f"{html.escape(url)}</text>\n"
        "</svg>\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="QR code for the dashboard URL")
    ap.add_argument("url", nargs="?", help=f"default: http://<LAN IP>:{SIM_PORT}")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="SVG path; PNG and .txt go beside it (default: %(default)s)")
    ap.add_argument("--scale", type=int, default=8, help="pixels per module (default: %(default)s)")
    args = ap.parse_args()

    try:
        import segno
    except ImportError:
        print("make_qr.py needs the segno package:  python3 -m pip install segno", file=sys.stderr)
        return 1

    url = args.url or f"http://{lan_ip()}:{SIM_PORT}"
    out_svg = args.out.with_suffix(".svg")
    out_png = out_svg.with_suffix(".png")
    out_txt = out_svg.with_suffix(".txt")
    out_svg.parent.mkdir(parents=True, exist_ok=True)

    qr = segno.make(url, error="m")
    out_svg.write_text(captioned_svg(qr, url, args.scale, border=4), encoding="utf-8")
    qr.save(out_png, kind="png", scale=args.scale, border=4)
    out_txt.write_text(url + "\n", encoding="utf-8")

    print(url)
    qr.terminal(compact=True)
    for p in (out_svg, out_png, out_txt):
        try:
            print(f"wrote {p.relative_to(Path.cwd())}")
        except ValueError:
            print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
