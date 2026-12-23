# Proposals for the T3 Gemstone documentation

Written from the public pages on 2026-12-23. **Nothing here has been sent.**
Each one needs the owner's approval, and the check on the board named in it.

Ready as patches for [t3gemstone/docs](https://github.com/t3gemstone/docs) at
commit 986321e, English and Turkish pages:

- [1-usage-python-examples.patch](upstream/1-usage-python-examples.patch):
  proposals 1, 2, 3 and 5. Both programs run on the board's packages in an arm64
  emulation with the accelerated part taken out; with it they need a board.
- [2-installation-check.patch](upstream/2-installation-check.patch): proposal 4.
  The expected output is put together from the firmware's file names and the
  state names of Linux, not seen on a board: **do not send before a board run confirms it.**

| # | Page | Proposal | Before sending |
| --- | --- | --- | --- |
| 1 | [Model usage](https://docs.t3gemstone.org/en/boards/o1/ai/usage), "Integrating into Your Existing Python Code" | Pass the compiled model's folder to the delegate | Run old and new example on the board |
| 2 | Same example | Do not go on silently on the CPU; say "TIDL" instead of "Edge TPU"; English comments on the English page | None |
| 3 | Same page | Add the same example for ONNX Runtime | Run it on the board |
| 4 | [Installation](https://docs.t3gemstone.org/en/boards/o1/ai/installation) | Say how to check that it worked | Record the output on the board |
| 5 | Model compiling pages | Say that compiled files fit one SDK version only, and which one the image has | Confirm the version on the board |

## 1. The delegate gets no model folder

The example calls `load_delegate('/usr/lib/libtidl_tfl_delegate.so')` without
options. TI's own example for this SDK passes the folder with the compiled
files (`artifacts_folder`) as a delegate option
([tflrt_delegate.py](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_00_06_00/examples/osrt_python/tfl/tflrt_delegate.py)).
Without it the example cannot run. Tried on 2026-12-23 with the board's own
packages (`t3-gem-o1-edgeai` 11.0-3) in an arm64 emulation: the library prints
`ERROR : Please provide artifacts folders path ... exiting` and ends the whole
program, so the example's `except` never gets to run on the CPU either. With the
folder the delegate loads; it then crashes there, where no accelerator exists. Suggested:

```python
delegate = load_delegate(
    "/usr/lib/libtidl_tfl_delegate.so",
    {"tidl_tools_path": "", "artifacts_folder": "/path/to/compiled/model"},
)
```

## 2. A silent fall back to the CPU

If the library cannot be loaded, the example prints one line and runs on the
CPU. The program then works, only slowly, and a beginner does not learn that the
accelerator is unused. Suggested: let the error end the program, and mention
root and `/opt/t3-edgeai-env` in the message. "Edge TPU" is the name of a Google
product; the accelerator here is TI's C7x with TIDL.

## 3. ONNX Runtime

The board package also installs ONNX Runtime with TIDL, but the page shows
TensorFlow Lite only. Suggested, same shape as above:

```python
import onnxruntime

options = {"tidl_tools_path": "", "artifacts_folder": "/path/to/compiled/model"}
session = onnxruntime.InferenceSession(
    "model.onnx",
    providers=["TIDLExecutionProvider", "CPUExecutionProvider"],
    provider_options=[options, {}],
)
assert session.get_providers()[0] == "TIDLExecutionProvider"
```

## 4. A check after the installation

The page ends with loading the environment. A reader cannot tell a missing
overlay from a working setup. Suggested: a command that shows the state of the
two C7x cores under `/sys/class/remoteproc`, with the expected output.

## 5. One SDK version

TI's compatibility table pairs each SDK with its own tools version, and T3's
first challenge names files tied to one SDK version as a pain point
(docs/PROJECT.md section 1). The environment file of package 11.0-3 says `11_00_00`. Suggested: one
sentence with that version, and the matching tag of edgeai-tidl-tools from TI's compatibility table.
