# Board setup for test runs

One-time setup on the T3 Gemstone O1, then one command per test run. Type
everything on the board (SSH or serial console), as the normal `gemstone`
user, not as root. Edge AI steps follow the
[T3 documentation](https://docs.t3gemstone.org/en/boards/o1/ai/installation).
[Türkçe](tr/board-setup.md)

## Once

1. Packages (the board needs internet access):

   ```bash
   sudo apt update && sudo apt install -y t3-gem-o1-edgeai git
   ```

2. Accelerator overlay. The package normally enables it. The line printed must contain
   `k3-am67a-t3-gem-o1-edgeai-apps.dtbo`:

   ```bash
   grep '^overlays=' /boot/uEnv.txt
   ```

   If it does not, add that name to the end of the `overlays=` line, after a
   space, with `sudo nano /boot/uEnv.txt`. Reboot in both cases: `sudo reboot`.

3. A key that lets this board push to this repository only. Press Enter at
   the questions:

   ```bash
   ssh-keygen -t ed25519 -C gemlift-board
   cat ~/.ssh/id_ed25519.pub
   ```

   On GitHub: repository → Settings → Deploy keys → Add deploy key. Paste the
   printed line, tick **Allow write access**, save. Never share the other
   file (`id_ed25519`, without `.pub`).

4. Clone, and tell git who you are (use your own name and e-mail):

   ```bash
   git clone git@github.com:muskec06/gemlift.git
   cd gemlift
   git config user.name "Your Name"
   git config user.email "you@example.com"
   ```

## Put a compiled model on the board

Not needed for the first run: the test also runs a compiled model that comes with
the board's packages. Needed to test a model compiled with gemlift. On the PC, in
the `gemlift` folder there, with Docker running (`compile` takes about 4 minutes):

```bash
bash scripts/setup.sh
```

```bash
uv run gemlift vendor fetch && uv run gemlift model fetch examples/yolox-nano-lite/gemlift.yaml
```

```bash
uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml
```

The first line printed names the folder. Send it to the board (address over the
USB cable: 192.168.7.2; otherwise the board's own):

```bash
uv run gemlift deploy artifacts/yolox-nano-lite/<key> --host 192.168.7.2
```

## Every test run

In the `gemlift` folder:

```bash
git pull && bash scripts/board-test.sh --push --sudo
```

`--sudo` runs the models a second time as root and asks for your
password; the test itself stays with your normal user.

The last line is `board-test: OK` or `board-test: FAIL`. Both are useful: with
`push: OK` above it, the result is in the repository and you are done.

| Message | Meaning |
| --- | --- |
| `push: FAIL` | The result is saved on the board. Fix the reason shown, then run the printed command |
| `commit failed; is git user.name ...` | Step 4 was skipped |
| `board not recognised` | Add `--board t3-gem-o1` to the command |
| `no remote core uses it` | Step 2: the overlay is missing or the board was not rebooted |
| `model ... did not run` as your user | May be expected: T3 documents that only root reaches the accelerator |
| `model ... did not run` as root | A real failure; the reason follows on the same line |
| `model yolox-nano-lite-from-image/vendor ...` | The model from the board's packages. If it runs and yours does not, the compile is at fault; if neither runs, the setup |
| `IPC init failed` in the log | Shut the board down and take its power off, then start again; a reboot may not be enough |
| `none deployed` | No model of yours on the board yet, see the section above |
| `this user cannot reach the accelerator` | Expected for a normal user; only a warning |

What is recorded: system and package versions, accelerator state, your board
user name, the models run, the log of a model that failed, and the time. No network details, no files.
