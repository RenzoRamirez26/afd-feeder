"""PNG previews of chosen sheets of the drawing set and of the board, for the README and for slides.

    python3 docs/drawings/make_previews.py      # needs pdftoppm (poppler) and rsvg-convert (librsvg)

GitHub shows a PNG inline but not a page of a PDF, so the README's pictures of the drawings are made here from
AFD_module_drawings.pdf. Change SHEETS to show other pages.
"""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "docs" / "drawings" / "AFD_module_drawings.pdf"
OUT = ROOT / "docs" / "images" / "drawings"
SHEETS = {1: "hopper_outside", 4: "metering_section_a", 8: "spreader_outside", 11: "base_section_a"}  # page: name
DPI = 80  # an A2 sheet comes out 1871 px wide


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for page, name in SHEETS.items():
        stem = OUT / f"sheet_{page:02d}_{name}"
        subprocess.run(
            ["pdftoppm", "-png", "-gray", "-r", str(DPI), "-f", str(page), "-l", str(page), "-singlefile", str(PDF), str(stem)],
            check=True,
        )
        print(f"wrote {stem.relative_to(ROOT)}.png")
    board = ROOT / "hardware" / "pcb" / "afd_controller_placement.svg"
    target = ROOT / "docs" / "images" / "pcb_routed.png"
    subprocess.run(["rsvg-convert", "-w", "1600", "-o", str(target), str(board)], check=True)
    print(f"wrote {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
