# 04 — Video and camera in the package

**Goal:** The installed detection application also takes a video file or a USB camera, and shows the result on a web page.

**To do**
- Take over what worked in gemscout (MIT, same owner; keep its notice): two driver buffers, newest frame wins, stages in threads, the browser draws the boxes.
- Test with a made-up video in emulation; a camera waits for the board.

**Done when:** video file tested on a clean Ubuntu 22.04; pushed; camera listed as awaiting board.

**Out of scope:** tracking, tiling, MIPI cameras.
