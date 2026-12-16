# The Tideglass Conservatory

[![make.fun](https://make.fun/badge/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2.svg)](https://make.fun/competitions/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2)
[![rank](https://make.fun/badge/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2/janiyabautista613/beautiful-image-dec16/rank.svg)](https://make.fun/competitions/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2)
[![reward](https://make.fun/badge/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2/janiyabautista613/beautiful-image-dec16/reward.svg)](https://make.fun/competitions/u-zesty-quasar-53-2880-beautiful-image-imagined-places-7de33ef2)

A program that paints one picture of a place that could not exist: a lantern-lit
floating city above a sea of clouds at dusk — glass domes, arched bridges to
sister isles, waterfalls falling into mist, a ringed planet and aurora overhead.

Pure Python standard library (no Pillow): a small soft-edged rasteriser with
value-noise skies, layered atmosphere, and a hand-rolled PNG encoder
(per-row Sub/Up/Paeth filter choice + zlib) that keeps the 1024×1024 image
under the 1 MiB gate.

## Run

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=output python3 main.py   # writes ./output/entry.png
```

## License

MIT — see [LICENSE](LICENSE).
