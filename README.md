# gemlift

Edge AI workflow for the **T3 Gemstone O1** board: compile a model on your PC,
deploy it, measure it on the board and package it — one command per stage.

> Status: early development. Compiling works on a PC. Nothing here is board verified yet.
> Progress: [docs/STATUS.md](docs/STATUS.md)

## What it does

| Stage | Command | What you get |
| --- | --- | --- |
| Train (optional) | `training/classify.py`, `training/detect.py` on Kaggle, Colab or a PC | a model of your own classes or objects, ready for `gemlift model init` |
| Check | `gemlift model check`, `fetch`, `support` | manifest validated, model verified, operators that may stay on the CPU listed before compile |
| Compile | `gemlift vendor fetch`, `compile` | accelerator artifacts built in a pinned vendor container |
| Look | `gemlift try`, `page` | the model's answers on your images in words, in emulation; one HTML page per model |
| Deploy | `gemlift deploy`, `run` (not yet tried on the board) | model and runner on the board over SSH, outputs back, with the place it ran |
| Measure | `gemlift measure`, `accuracy`, `compare` (not yet tried on the board) | latency, accuracy and comparison with a baseline, with proof the accelerator was used |
| Package | `gemlift package` (not yet tried on the board) | a .deb with the model and an application: finds objects, names what is on images, colors regions, shows near and far, says what looks different and where, or learns classes from a few photos; can start with the board |

gemlift wraps the Texas Instruments tools; it does not replace them and does
not redistribute them. OS images are the job of the official
[T3 Gemstone SDK](https://github.com/t3gemstone/sdk).

## Guides

- Quick start: [English](docs/en/quick-start.md), [Türkçe](docs/tr/quick-start.md)
- Your own model: [English](docs/en/own-model.md), [Türkçe](docs/tr/own-model.md)
- Board setup: [English](docs/board-setup.md), [Türkçe](docs/tr/board-setup.md)

## Development

```
bash scripts/setup.sh
bash scripts/check.sh
uv run gemlift --help
```

How sessions work: [CLAUDE.md](CLAUDE.md), [docs/CONTINUE.md](docs/CONTINUE.md).
Plan: [docs/PROJECT.md](docs/PROJECT.md).

## Authors

Mustafa Keceli, Serra Keceli, Talha Keceli.

## License

Apache-2.0. Independent community project, not affiliated with or endorsed by
the T3 Foundation or Texas Instruments. See [NOTICE](NOTICE).
