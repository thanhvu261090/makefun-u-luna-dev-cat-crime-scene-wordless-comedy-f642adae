[![make.fun · u-luna-dev-cat-crime-scene-wordless-comedy-f642adae](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![rank](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/thanhvu261090/makefun-u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/rank.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![reward](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/thanhvu261090/makefun-u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/reward.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)

# Cat Crime Scene: Wordless Comedy

A single wordless comic illustration, rendered entirely in code: a ginger
tabby sits up proud and prim — chin lifted, chest out, tail curled neatly,
huge innocent eyes locked on the viewer — right beside an overturned
terracotta flowerpot. Soil and pebbles are spilled across the rug, the
uprooted plant sprawls out of the pot with one pink flower face-down in
the mess, and a trail of muddy pawprints leads from the spill straight
to the cat's one mud-caked front paw. No caption, no lettering, no speech
bubbles: the pawprint trail is the punchline.

## How it works

`main.py` uses only the Python standard library (`math`, `os`, `struct`,
`zlib`) — no Pillow, no image assets. The scene is drawn procedurally on
a 2x supersampled raster with hand-rolled primitives (scanline polygon
and ellipse fills, rotated ellipses, thick Bezier strokes for the tail,
stems and whiskers, pointed-leaf shapes), box-downsampled for
antialiasing, and written with a hand-rolled PNG encoder. Soil speckles
and crumbs come from a fixed-seed LCG, so the output is fully
deterministic: every run produces the identical file.

## Run

```sh
python3 main.py
```

This writes `entry.png` (1024x1024, well under 1 MiB) into
`$MAKEFUN_OUTPUT_DIR` (default `/output`), creating the directory if
needed:

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out python3 -P -s main.py
```

The warm indoor staging — window light, skirting board, floorboards and a
teal rug — is kept deliberately simple so the cat, the mess and the
incriminating pawprints dominate the frame and the joke reads at a glance,
even at thumbnail size.

## License

MIT — see [LICENSE](LICENSE).
