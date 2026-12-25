# What could be added

Weighed on 2026-12-24, with no board at hand. Not a plan: docs/STATUS.md is.
What needs neither board nor owner became phases 7 to 9.

| Idea | Use | Needs |
| --- | --- | --- |
| A public labelled set for classification | `accuracy` works with the user's own folders; a public set would let everyone compare | Owner: a data set and its license |
| Upload to PyPI | `pip install gemlift` instead of a clone | Owner: publishing outside the repo |
| Upstream patches to T3's docs | Helps every O1 user | Owner said not for now (docs/upstream.md) |
| Second board | Proves the board interface | Owner: choice of the board |
| Odd ones in a camera's picture, and where the fault is | A check that runs by itself beside a belt; today photos only | A user with such a camera; the board's speed |
| Own labels for joints and regions | `accuracy` for them takes only COCO labels today | A user who has such labels |

Weighed and dropped:

- Latency estimate on the PC: the vendor's emulation reports 0 cycles for every
  layer, and its simulator prints no times. Only a board can tell.
- Models whose license is AGPL as examples: gemlift itself is Apache-2.0. Users can
  still bring their own.
- `model init` guessing `format: yolox` from the output's shape: other YOLO
  versions, and YOLOX exported with decoding, have the same shape with other
  contents. The boxes would be wrong without an error.
