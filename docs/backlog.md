# What could be added

Weighed on 2026-12-24, with no board at hand. Not a plan: docs/STATUS.md is.

| Idea | Use | Needs |
| --- | --- | --- |
| `package` for classification models | The .deb application knows only detection | Nothing; the best next step without a board |
| More labels and classes in results (`run --top 5`) | Outputs of `run` are .npy files only | Nothing |
| One HTML page per model: offload, accuracy, latency | Easier to show and compare | Nothing for the PC part, a board for latency |
| Detection models with other output formats | Only "boxes, labels" are scored and packaged | Nothing; which formats is a product choice |
| Accuracy of classification with labels | `agreement` says only "as good as the CPU" | Owner: a data set and its license |
| Camera or video in the application | The most likely real use | Owner: product choice; a board and a camera |
| Upload to PyPI | `pip install gemlift` instead of a clone | Owner: publishing outside the repo |
| Upstream patches to T3's docs | Helps every O1 user | Owner said not for now (docs/upstream.md) |
| Second board | Proves the board interface | Owner: choice of the board |

Weighed and dropped:

- Latency estimate on the PC: the vendor's emulation reports 0 cycles for every
  layer, and its simulator prints no times. Only a board can tell.
- Models whose license is AGPL as examples: gemlift itself is Apache-2.0. Users can
  still bring their own.
