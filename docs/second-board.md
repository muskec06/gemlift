# A second board

Review of the interfaces on 2026-12-23, from the code; no second board was tried.
The word "default" in a profile names the board assumed where none is recognised.

## What already works for any board

- A board is one file, `boards/<id>/profile.yaml`. The PC side, the doctor, the
  board test, deploy and package read everything from it. No other code names a
  board; the word "Gemstone" is only in the help text of the CLI.
- An artifact names its board and SDK. The board refuses others, and the
  package depends on the board's own SDK package.

## Gaps

| # | Gap | When it matters |
| --- | --- | --- |
| 1 | The TIDL backend knows one vendor release (`vendor.yaml`). `compile` refuses an SDK that is not listed there; a second SDK needs a second list | Second TI board, or a new SDK on the O1 |
| 2 | `accelerator.backend` accepts only `tidl`, in the profile schema | Second backend |
| 3 | The doctor's checks assume Debian packages, `remoteproc` cores and an environment file | A board without them: those checks must become optional |
| 4 | The packaged application needs python3 3.10 or later and `python3-pil` from the board's system | Other distributions |
| 5 | Two boards with one chip could share artifacts; today each needs its own | Convenience only |

Gap 1 comes first.

## BeagleY-AI

Known from public sources:

- Same chip, AM67A, 4 GB of memory. Device tree model `BeagleBoard.org BeagleY-AI`
  ([kernel source](https://android-kvm.googlesource.com/linux/+/0104dcdaad3a7afd141e79a5fb817a92ada910ac/arch/arm64/boot/dts/ti/k3-am67a-beagley-ai.dts)).
- According to a TI engineer, TI's SDK image does not fit this board, and its
  Debian image does not use the accelerators
  ([TI forum](https://e2e.ti.com/support/processors-group/processors/f/processors-forum/1443065/beagley-ai-processor-sdk-linux-am67a-and-ti-yocto-project-compatibility-with-beagle-board-y-ai);
  date not checked, may be outdated).

- T3 publishes its own image for this board
  ([sdk](https://github.com/t3gemstone/sdk), machine `beagley-ai`) and a package
  repository, `https://packages.t3gemstone.org/apt/beagley-ai`. The kernel package
  there has `k3-am67a-beagley-ai-edgeai-apps.dtbo`, the same overlay content as
  the O1's (compared byte for byte after decompiling, 2026-12-23).

`boards/beagley-ai/profile.yaml` is therefore for T3's image, not for Debian.
**Nobody has tried it.** Software, checks and the reference model are listed under `confirm`. One
trap is known: the package `t3-edgeai-firmware` switches on the O1's overlay by
name. On this board the line in `/boot/uEnv.txt` must be written by hand, with
the name above.

## What a backend that is not TI's must provide

The interface is `Backend` in `gemlift/backends/base.py`:

| Part | What it does |
| --- | --- |
| `support_report` | Per operator: accelerator, doubtful or CPU, from the vendor's documents |
| `vendor` | List of the vendor's files with URL and SHA256, never the files themselves |
| `check_tools` | Start the tools once |
| `compile_key`, `compile` | A deterministic key over all inputs; compiled files and node counts |
| `predict` | Run the compiled model on the PC: emulation and plain CPU |
| `board_runtime` | One Python file for the board: run a model, and say from the vendor's own records which nodes ran where |

The last one decides whether a vendor fits gemlift. Without records of its own
the accelerator's use cannot be proven, and gemlift would have to report such
runs as unproven. Licenses come next: the tools must be downloadable by the
user, and their use in a container must be allowed.
