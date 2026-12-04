# Exploded view: design record

The sheet is `docs/drawings/AFD_exploded_view.svg` (also PDF and PNG). It is made in two steps:
`cad run cad/scripts/exploded_view.py` reads the model, then `python3 cad/scripts/exploded_sheet.py` draws the sheet.
Everything about how it looks is in the second file.

## Versions

| Version | File | What it is |
|---|---|---|
| v1 | `AFD_exploded_view_v1.svg`, `.png` | Thin lines of one weight on white, sentence-long callouts. Correct, with none of the house style. Kept for comparison; the script that made it is in git history (commit before this one) |
| v2 | `AFD_exploded_view_v2.svg`, `.png` | The house style below: navy tints, three line weights, orange for the two gear trains. Evenly loud: every part had the same weight, so nothing led |
| v3 | `AFD_exploded_view.svg`, `.pdf`, `.png` | About one thing: the path a portion of feed takes. The parts it touches in navy, everything else grey, the feed as the only warm colour. Built after studying 44 reference drawings (below) |

A new version gets a new file name. The one before it stays.

## Variants

The same drawing with a different subject, from one script (`python3 cad/scripts/exploded_sheet.py NAME`). Each is
`AFD_exploded_view_NAME.svg`, `.pdf` and `.png`; `feed` is v3 and has no suffix.

| Name | Subject | Colour |
|---|---|---|
| `feed` | The path a portion of feed takes | Navy for the parts it touches, grey for the rest, an amber band |
| `electronics` | Battery, board, switches, sensors and their magnets, servo, motors | Light pink for those, light grey for the rest, navy lines. Labels name the electronics in a level |
| `names` | The six main parts | Light green for the six, shades of grey with grey lines for everything else; only the six are named, in dark green |
| `housings` | Hopper, top plate, metering housing, base housing | Light blue for the four, light red for everything else |
| `volume` | The form alone | White, with black for faces in shade. No names or numbers |
| `parts` | Every level | 27 hues, one per numbered level, with the number on a chip of that colour |

Limits: in `electronics` the power switch and the servo are hidden in this view, so their leaders end on their level.
In `parts` the colour is per level, not per single part: a level's screws, and the several parts of level 05, share one
colour. In `volume` the black is each face's own shade; parts do not cast shadows on each other.

## What the references taught (v3)

44 drawings Lorenzo chose, read for colour, hierarchy, line, space, shadow and labelling. The rules they share:

1. Decide what the drawing is about, then give that one thing the only strong value or colour. Everything else
   recedes to pale line or flat grey ("grey out, don't delete").
2. One hue for the object across its full value range; one warm colour for meaning (flow, activity, change), on the
   smallest area.
3. Line weight by role: silhouette heavy, creases hairline; where two fills already differ, the line can go.
4. Relationships are dashed: a few outline lines per module, the ghost of where a part lands, connectors.
5. Labels are their own layer: aligned columns, leaders ending in a dot, colour by meaning.
6. Generous empty space. Shadows and texture are graphic choices, used on purpose only (texture stays off unless
   asked).

## The house style

It comes from the exploded axonometrics made on 1 Dec 2026 (the planetary gearhead and the compliant lid).

- **Colour.** Navy `#1e3558` on warm paper `#f3f0e8`. The parts the feed touches have flat tints of that navy: top
  faces white, side faces 7, 14, 24 and 36 % from lit (left) to shaded (right). Every other part has the same steps in
  a warm grey, with grey lines and a lighter profile. One warm colour, amber `#e8952f`, means one thing: the feed. It
  is a see-through band (55 %) from the fill cap, down the hopper, through an inlet, a quarter of a pocket's turn on
  the wheel, down a funnel, past the shutter, across to the disc and off the vanes. In v2 orange marked the gears; it
  is gone from them. No hatch, texture, gradient or shadow.
- **Lines.** Three weights. Hairline 0.5 for a crease inside a part. Medium 1.0 where one part ends in front of
  another. One heavy profile, 2.4, round each level. A slot that looks down onto the next level is medium, not heavy.
- **Projection.** Each module's outline as two dashed lines at its widest radius. The ghost of where a part sits on the
  one below (hopper on the top plate, wheel on its floor, shutter in the housing), dotted, only where that part shows.
  A grey dashed line from each off-axis part to its seat. A dash-dot line for the rod's axis. All show only over bare
  paper, except the ghosts.
- **Labels.** Lowercase. A number, a short name, and one line of facts under it. Levels on the feed's path have an
  amber number and navy name; the rest are grey. The facts quote the
  model's own numbers (`cad/layout/rod_feeder.py`), so they change when the model does. One leader per label, level,
  ending in a dot on its own level.
- **Type.** Inter, three sizes: 72, 26 and 18 px.
- **Sheet.** Titled "Automated Food Dispenser (AFD)" (v1 and v2 say "AFD feeder"). 1:2 at full size. A title block with what the view is, what it leaves out, a key to the three marks, a
  scale bar, and a small assembled view at half the size.
- **Layers** (for Illustrator): `paper`, `fill`, `feed-path`, `lines-hairline`, `lines-medium`, `lines-projection`,
  `lines-profile`, `annotation`, `key-assembled`, `title-block`. Fills and lines have a sub-layer for each module.

## Decisions

| Decision | Chosen | Rejected, and why |
|---|---|---|
| Shading | Flat tint by the direction a face looks | Smooth shading or gradients: not the house style, and they read as rendering, not drawing |
| Heavy profile | Round each level (a part with its screws) | Round every part: each screw head gets a heavy ring. Round each module: the levels inside it run together |
| Slots and holes onto the next level | Medium | Heavy, as the rule would have it: small slots turned into dark blobs |
| Accent | v3: the feed's path, as a band | v2's gear trains: the accent marked things, not a meaning. The parts the feed touches in amber: too much area, and the warm colour stops being the smallest thing |
| What recedes | v3: every part off the feed's path, in grey, still labelled | Leaving them out: the reader loses where the path sits in the feeder |
| Projection lines | v3: two per module at its widest radius, plus ghosts of where three parts land | v2's line per off-axis part in navy: many short lines, all equal |
| The feed's jump between columns | A dashed amber arc from under the metering housing up to the disc | Stacking all four modules in one column: a sheet over 2 m tall |
| A step strip (fill, meter, weigh, release, spread) | Not drawn | In the assembled view the wheel, tray and shutter are hidden inside the housing; a strip needs cutaways, a separate piece of work |
| Labels | One per level, name and one line of facts | v1's sentence-long names. Numbered balloons with a separate parts list: two places to look |
| Ground shadow | None | A shadow under each level: nothing in an exploded view stands on anything, and it adds a tone |
| Where the fills come from | A depth buffer drawn from the model's triangles, 6 points per sheet mm | Exact face-by-face hidden surfaces from the CAD kernel: ran out of memory on the metering module |
| Where the lines come from | The CAD kernel's exact hidden-line edges; the buffer only picks each one's weight | Outlines traced from the buffer: slightly soft at 1:2 |
| Leaders | Level, to a fixed column on the outer side of each column of parts | Leaders at any angle: they cross and the labels lose their edge |

## Checklist

Scored after drawing, in a separate pass. "Test" means `tests/test_cad_modules.py` fails if the rule is broken.

| # | Rule | v1 | v2 | v3 | Test |
|---|---|---|---|---|---|
| 1 | One colour family and one accent | fail (black, with a green axis) | pass | pass | yes |
| 2 | No hatch, texture, gradient, shadow or picture | pass | pass | pass | yes |
| 3 | Faces read as solid: flat tints, white top faces | fail | pass | pass | no |
| 4 | Three line weights, one heavy profile round each level | fail | pass | pass | yes |
| 5 | Three type sizes, in Inter | fail | pass | pass | yes |
| 6 | Every text colour reaches 4.5:1 on the paper | pass | pass | pass | yes |
| 7 | Every level has a label; names are short and lowercase; one line of facts | fail | pass | pass | yes |
| 8 | Each leader ends on its own level | pass | pass | pass | the script stops |
| 9 | Off-axis parts are tied to their seats; the rod's axis is drawn | fail (axis only) | pass | pass | no |
| 10 | Title block, scale bar and an assembled view | fail | pass | pass | no |
| 11 | Named layers, every line editable | pass | pass | pass | yes |
| 12 | Says what it leaves out: gaps not to scale, cables, nothing built | pass | pass | pass | no |
| 13 | The drawing is about one thing, and only that thing has the warm colour | fail | fail | pass | yes |
| 14 | Parts that are not the subject recede (grey) but stay labelled | fail | fail | pass | no |

## The spreader's drive, animated

`docs/drawings/AFD_spreader_drive.gif` and `.mp4` (and one frame as `.svg` and `.png`) show the one part of the feeder
that turns fast: the disc motor's pinion, the sleeve gear, and the disc with its vanes and flywheel ring. They are made
by `cad/scripts/spreader_drive_view.py` and `spreader_drive_film.py` from the same model, with the same hidden-line
edges and flat tints as the sheet.

| Decision | Chosen | Rejected, and why |
|---|---|---|
| Where the frames come from | The CAD model, turned 2° a frame by a script | Fusion 360: the model is code, so it would be imported and its joints set by hand, and the film could then differ from the drawings |
| How the gears are shown | The cover and the disc lifted along the rod, as in the exploded view | A cutaway of the assembled spreader: the cut faces of a turning disc change in every frame and read as flicker |
| Colours | The `housings` variant: light blue for the base housing, light red for everything else | Lorenzo's choice, to match the slides |
| Length of the loop | Half a turn of the disc, 90 frames | A sixth of a turn (six vanes): four ribs show through the cone, so the picture repeats only every half turn. The script's check caught it |
| Speed | 25 frames a second, the disc at 8.3 RPM, and the film says it is about 20 times slower than the real 165 RPM | Real speed: at 165 RPM the vanes and teeth are a blur at any frame rate |
| Round faces | Cut into flat faces 2° wide for the turning parts, the same as one frame's turn | The still drawing's coarser faces: the edge between two tints would creep with the disc and jump back |
| Arrows | Two, navy with a paper edge: the disc's turn and the pinion's | An accent colour: the blue and red variant has none, and motion already marks what turns |

What it does not show: the disc motor is inside the housing, and only its pinion and plate are seen. The rod is drawn
up to the end of its lower length; the upper rod, the hopper and the metering module are left out. The magnets under
the sleeve gear and the Hall switch that reads them are hidden. The gaps are not to scale. No feed is drawn. Nothing
has been built.

## What it does not show

- The gaps between levels are chosen for the sheet. They are not to scale.
- Cables are left out. Screws, pins and magnets stay with the part they belong to.
- Curved faces are shaded in bands. The band edges are not edges of the part.
- The assembled view has outlines of parts only, no creases.
- The feed's band is a diagram: one of the four inlets, one pocket, one funnel. Its path through the hopper is drawn
  straight; real feed slides down the hopper's sloped floor to all four inlets.
- Not released for manufacture: nothing has been built from it.
