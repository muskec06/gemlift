# Continue in a new session

This repo explains itself: rules in CLAUDE.md, state in docs/STATUS.md,
decisions in docs/DECISIONS.md. Chat history is not needed.

1. Open a new Claude Code session on this repo (branch: main).
2. Paste the prompt below.

```
CLAUDE.md'deki çalışma düzenine uy. docs/STATUS.md'deki sıradaki adımı uygula,
kotan dolana kadar adım adım devam et. Her adımda check, commit ve main'e push.
Kararları kendin ver, DECISIONS.md'ye yaz. Kart testi gereken adımda kartta
çalıştıracağım komutu yaz ve karta bağlı olmayan adımla devam et. Ürün,
maliyet, dış hizmet, lisans veya repo dışı yayın kararı gerekirse dur ve sor.
```

Board runs (on the T3 Gemstone O1, in a clone of this repo):

```
git pull && bash scripts/board-test.sh --push
```
