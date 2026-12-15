# Offline demo (UI / UX testing)

`Kumbh-Twin-Demo.html` is the whole portal in one file. Send it to a tester: they double-click it and it opens in
Chrome / Edge / Firefox (Safari 16.4+). No installation, no server, no sign-in.

- All screens work with data recorded from a running twin (SIM). The live view plays a short recorded loop.
- M1: the destination of each ghat can be chosen and the plan approved; M1 / M2 can be ended and started again.
- Other actions (send a task, save a zone, upload …) answer but are not saved – a note at the bottom says so.
- Base maps load from the internet; without internet the map shows the twin layers only. This edition has no video
  analytics; the VA Alerts page shows the fixed sample file.

Rebuild it after UI changes (portal running): `tools/make_demo.sh`.

## POC walkthrough deck

`Kumbh-Twin-POC-Deck.html` – a slide deck (single file, opens in any browser, no internet needed) that explains the portal
step by step with screenshots: the six stages, M0 Baseline Snan Day, M1 Ghat Flood & Evacuation, M2 Shuttle Incident,
the model behind each answer (flood, density, timing, traffic), the VA alerts sample and registers. Keys: ← → to move, O for the slide list, F for full screen; click a screenshot to enlarge it.

Rebuild (server running): `node tools/deck_shots.js` (writes `./deck`), then `python tools/make_deck.py deck demo/Kumbh-Twin-POC-Deck.html`.
