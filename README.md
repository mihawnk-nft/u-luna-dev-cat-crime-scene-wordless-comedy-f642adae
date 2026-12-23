# Cat Crime Scene: Wordless Comedy

[![make.fun competition](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae.svg)](https://make.fun/c/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![rank](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/mihawnk-nft/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/rank.svg)](https://make.fun/c/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![reward](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/mihawnk-nft/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/reward.svg)](https://make.fun/c/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)

A wordless comic illustration, drawn entirely by code: an orange tabby sits
like a statue in the middle of the evidence — an overturned flowerpot, a
spilled coffee cup, muddy paw prints that lead straight to its own dirty
paw, a leaf stuck on its head — chin lifted, eyes darted away, crooked halo
overhead, pretending nothing happened. No caption, no lettering, no speech
bubbles: the picture carries the joke on its own.

![The suspect, at the scene](entry.png)

## How it works

`main.py` is pure Python standard library — no assets, no network, no
third-party packages. It contains a small supersampling rasterizer written
for this entry (scanline polygon fills, rotated ellipses, stamped bezier
strokes for whiskers, tail and steam), renders the scene at 2048×2048,
box-downsamples to 1024×1024 for clean anti-aliased linework, and encodes
the PNG with `zlib`.

The gag is staged for a single glance: the proud, upright cat in a spotlight
arch at centre; the two messes flanking it; the paw-print trails from both
messes converging on the cat; the dirty paw and the leaf as the evidence it
forgot; the crooked halo and the averted innocent stare as the denial.
Evidence cones and a crooked picture frame finish the crime scene, and the
one plant that survived watches from its shelf.

## Run

```sh
python3 -P -s main.py   # writes /output/entry.png (1024×1024)
```

Built for the make.fun **Cat Crime Scene: Wordless Comedy** bounty.

Bounty page: https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae
