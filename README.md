# gemlift

Edge AI workflow for the **T3 Gemstone O1** board: compile a model on your PC,
deploy it, measure it on the board and package it — one command per stage.

> Status: early development (phases 0 and 1). Nothing here is board verified yet.
> Progress: [docs/STATUS.md](docs/STATUS.md)

## What it will do

| Stage | Command (planned) | What you get |
| --- | --- | --- |
| Check | `gemlift model check`, `fetch`, `support` (available) | manifest validated, model verified, operators that may stay on the CPU listed before compile |
| Compile | `gemlift vendor fetch`, `compile` (available) | accelerator artifacts built in a pinned vendor container |
| Deploy | `gemlift deploy`, `run` (available, not yet tried on the board) | model and runner on the board over SSH, outputs back, with the place it ran |
| Measure | `gemlift measure`, `accuracy`, `compare` (available, not yet tried on the board) | latency, accuracy and comparison with a baseline, with proof the accelerator was used |
| Package | `gemlift package` (available, not yet tried on the board) | a .deb with the model and an application that finds objects in images |

gemlift wraps the Texas Instruments tools; it does not replace them and does
not redistribute them. OS images are the job of the official
[T3 Gemstone SDK](https://github.com/t3gemstone/sdk).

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
