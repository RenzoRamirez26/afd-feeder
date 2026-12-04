"""The four modules, their drawings and the exploded view must stay in step with one another.

The models need the CAD kernel, which CI does not have, so these tests read what the kernel wrote: they parse
cad/layout/modules.py without importing it and check the files committed from it.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULES_PY = ROOT / "cad" / "layout" / "modules.py"
SVG = ROOT / "docs" / "drawings" / "AFD_exploded_view.svg"
PDF = ROOT / "docs" / "drawings" / "AFD_module_drawings.pdf"
MODULES = ("hopper", "metering", "spreader", "base", "rod")


def constant(name):
    for node in ast.parse(MODULES_PY.read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} is not set in modules.py")


def test_every_module_has_levels_and_no_part_is_in_two():
    levels = constant("LEVELS")
    assert tuple(levels) == MODULES
    parts = [label for module in levels.values() for _, labels in module for label in labels]
    assert len(parts) == len(set(parts)), "a part is listed in two levels"
    assert {"hopper", "feed_wheel", "weigh_tray", "shutter", "spreader", "flywheel_ring", "disc_motor", "rod_upper"} <= set(parts)


def test_the_columns_hold_each_module_once():
    columns = constant("COLUMNS")
    assert sorted(m for column in columns for m in column) == sorted(MODULES)


LAYERS = (
    "paper", "fill", "feed-path", "lines-hairline", "lines-medium", "lines-projection", "lines-profile", "annotation",
    "key-assembled", "title-block",
)  # fmt: skip


def exploded():
    return SVG.read_text(encoding="utf-8")


def layer(svg, name):
    """One top-level layer of the sheet: from its opening tag to the next layer's."""
    start = svg.index(f'<g id="{name}">')
    later = [svg.find(f'<g id="{other}">', start + 1) for other in LAYERS if other != name]
    return svg[start : min([i for i in later if i > start] or [len(svg)])]


def test_the_exploded_view_has_the_house_layers_and_a_group_for_each_module():
    svg = exploded()
    top = [g for g in re.findall(r'<g id="([\w-]+)">', svg) if g in LAYERS]
    assert top == list(LAYERS), "the layers Illustrator shows, in drawing order"
    for name in ("fill", "lines-hairline", "lines-medium", "lines-profile"):
        for module in MODULES:
            assert f'<g id="{name}-{module}">' in layer(svg, name)
    assert svg.count("<path") > 5000, "the fills and the line work are vector paths"


def test_the_exploded_view_labels_every_level_in_lowercase_with_one_line_of_facts():
    levels = constant("LEVELS")
    firsts = [labels[0] for module in levels.values() for _, labels in module]
    source = ast.parse((ROOT / "cad" / "scripts" / "exploded_sheet.py").read_text())
    table = next(n.value for n in source.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LABELS")
    assert [k.value for k in table.keys] == firsts, "one label for each level of modules.py, in the same order"
    notes = layer(exploded(), "annotation")
    labels = re.findall(r'<g id="label-(\d\d)">(.*?)</g>', notes)
    assert [n for n, _ in labels] == [f"{i + 1:02d}" for i in range(len(firsts))]
    for number, body in labels:
        texts = re.findall(r'font-size="(\d+)" font-weight="(\d+)"[^>]*>([^<]*)</text>', body)
        names = [t for size, weight, t in texts if (size, weight) == ("26", "500")]
        facts = [t for size, weight, t in texts if (size, weight) == ("18", "400")]
        assert len(names) == 1 and len(facts) == 1, f"label {number} is a name and one line of facts"
        assert names[0] == names[0].lower() and len(names[0]) <= 28, f"label {number}: a short lowercase name"
        assert body.count("<circle") == 1 and body.count("<path") == 1, f"label {number} has one leader ending in a dot"
    headings = re.findall(r'font-size="26" font-weight="600"[^>]*>([^<]*)</text>', notes)
    assert headings == list(MODULES), "each module is named once, above its first label"


def hue_and_saturation(colour):
    r, g, b = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hi, lo = max(r, g, b), min(r, g, b)
    if hi == lo:
        return 0.0, 0.0
    hue = 60 * (((g - b) / (hi - lo)) % 6 if hi == r else (b - r) / (hi - lo) + 2 if hi == g else (r - g) / (hi - lo) + 4)
    return hue, (hi - lo) / hi


def luminance(colour):
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_the_exploded_view_keeps_the_house_style():
    svg = exploded()
    for tag in ("<image", "<pattern", "<filter", "Gradient", "<mask"):
        assert tag not in svg, f"{tag} found: flat tints only, with no texture, gradient or shadow"
    for name in LAYERS:
        if name not in ("feed-path", "title-block"):
            assert "opacity" not in layer(svg, name), f"only the feed's band (and its key) is see-through, not {name}"
    colours = set(re.findall(r"#[0-9a-f]{6}", svg))
    assert len(colours) <= 18
    for colour in colours:  # one colour family (navy and its tints on warm paper) and one accent (orange)
        hue, saturation = hue_and_saturation(colour)
        assert saturation < 0.1 or abs(hue - 216) < 12 or 22 < hue < 42, f"{colour} is outside the two families"
    assert set(re.findall(r'font-size="(\d+)"', svg)) == {"72", "26", "18"}, "three type sizes"
    assert 'font-family="Inter,' in svg
    for name, weights in (("lines-hairline", {"0.5"}), ("lines-medium", {"1.0"}), ("lines-profile", {"2.4", "1.4"})):
        assert set(re.findall(r'stroke-width="([\d.]+)"', layer(svg, name))) == weights, f"{name}: one weight per role"
    paper = re.search(r'<g id="paper">\s*<rect[^>]*fill="(#[0-9a-f]{6})"', svg).group(1)
    for colour in set(re.findall(r'<text[^>]*fill="(#[0-9a-f]{6})"', svg)):
        hi, lo = sorted((luminance(colour), luminance(paper)), reverse=True)
        assert (hi + 0.05) / (lo + 0.05) >= 4.5, f"text in {colour} is too faint on the paper"


def test_the_feed_is_the_only_warm_colour_and_it_has_one_meaning():
    svg = exploded()
    feed = re.search(r'stroke="(#[0-9a-f]{6})" stroke-linecap="round" stroke-linejoin="round" stroke-width="13', svg)
    assert feed, "the feed's band is drawn"
    colour = feed.group(1)
    for name in LAYERS:
        if name not in ("feed-path", "title-block"):
            assert colour not in layer(svg, name), f"the feed's colour is used for something else in {name}"
    band = layer(svg, "feed-path")
    assert band.count("<path") >= 6, "the band, the throw off the disc, the arrows and the arc to the disc"
    assert "onto the disc" in band


def test_each_variant_of_the_exploded_view_is_there_and_keeps_its_promise():
    def variant(name):
        return SVG.with_name(f"AFD_exploded_view_{name}.svg").read_text(encoding="utf-8")

    for name in ("electronics", "names", "housings", "volume", "parts"):
        assert SVG.with_name(f"AFD_exploded_view_{name}.png").stat().st_size > 100_000
        assert "<image" not in variant(name) and "<pattern" not in variant(name)
    assert variant("volume").count('<g id="label-') == 0, "the volume variant has no names or numbers"
    assert variant("names").count('<g id="label-') == 6, "the names variant names the six main parts only"
    assert variant("parts").count('<g id="label-') == 27 and variant("parts").count("<rect") >= 27, "a chip per level"
    fills = set(re.findall(r'<path fill="(#[0-9a-f]{6})"', layer(variant("names"), "fill")))
    greens = {c for c in fills if hue_and_saturation(c)[1] >= 0.05}
    assert len(greens) == 5 and all(90 < hue_and_saturation(c)[0] < 130 for c in greens), "the main parts are light green"
    assert len(fills - greens) >= 3, "everything else is in shades of grey"
    for name in ("electronics", "names", "housings", "volume", "parts"):
        assert ">Automated Food</text>" in variant(name) and ">Dispenser (AFD)</text>" in variant(name)
    assert "AFD feeder" not in exploded()
    fills = set(re.findall(r'<path fill="(#[0-9a-f]{6})"', layer(variant("volume"), "fill")))
    assert fills == {"#ffffff", "#141414"}, "the volume variant is white, with black for the faces in shade"


def test_the_earlier_exploded_views_are_kept_beside_the_latest():
    for version in ("v1", "v2"):
        for suffix in ("svg", "png"):
            assert SVG.with_name(f"AFD_exploded_view_{version}.{suffix}").stat().st_size > 100_000
    for suffix in ("pdf", "png"):
        assert SVG.with_suffix(f".{suffix}").stat().st_size > 100_000


def test_the_drawing_set_has_a_sheet_for_each_view_and_section():
    data = PDF.read_bytes()
    assert data.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", data)) == 12, "outside sheets and sections for four modules, and the rod"


def test_each_module_has_a_model_file_to_look_at():
    for module in MODULES:
        assert (ROOT / "cad" / "exports" / "modules" / f"afd_{module}.glb").stat().st_size > 50_000


def test_every_picture_the_readme_shows_is_in_the_repo():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    shown = re.findall(r'<img src="([^"]+)"', readme)
    assert len(shown) >= 12
    for src in shown:
        if not src.startswith("http"):
            assert (ROOT / src).is_file(), f"the README shows {src}, which is not in the repo"
    for name in ("AFD_exploded_view.png", "sheet_04_metering_section_a.png", "afd_controller_placement.svg"):
        assert name in readme
