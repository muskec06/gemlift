# 01 — Ecosystem survey

**Goal:** Know what already exists so gemlift does not duplicate it, and pin the facts the plan rests on.

**To do**
- List all repositories of the `t3gemstone` GitHub organization (name, one-line purpose, last push). Use the API or `gh`, print a table, do not clone.
- Mark every repo that touches model compile, Edge AI examples, apt packaging or deployment. Read only their README (targeted).
- Check TI sources for the current tools for AM67A: edgeai-tidl-tools release tags, TIDLRunner, which SDK version matches the board image.
- Write `docs/ecosystem.md` (at most 60 lines): overlap table (existing tool → what it does → what gemlift adds or "use it as is"), versions with source links and access date.
- If something already covers a planned phase, write the proposed plan change in the handoff note and in PROJECT.md section 6; if it removes the reason for the project, stop and ask.

**Done when:** docs/ecosystem.md committed; PROJECT.md section 4 facts marked confirmed or corrected; pushed.

**Out of scope:** any code, cloning vendor repos, contacting anyone.
