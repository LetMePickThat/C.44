---
name: realtime-truth-and-kv-launch
description: "User 14 Dec 2026: truth must be propagated in real time (game architecture); KV launched from the Player on radar tracks, PN on the radar track; TRUTH view is a debug view"
metadata:
  node_type: memory
  type: project
  originSessionId: d14ff9fe-d3f6-4b20-869b-a2ce0f2b0421
  modified: 2026-12-14T22:13:21.037Z
---

User, 14 December 2026, when asking for KV launches on command from the Player:
- Everything is played in real time: no pause to recompute the truth. The software architecture must change toward the game: the TRUTH situation is propagated in real time (no precomputed whole-scenario truth).
- TRUTH view = a debugging view. The operator acts only on tracks, in TAC DISP and RADAR DATA (same right-click menu in both).
- KV guidance (model c): PN on the *radar* track; ownship never knows other units' truth state, so it cannot pass it to its RVs.
- Accepted decisions: ownship launches only, 1 or 2 KV per command, at the played instant; cells consumed (menu greyed without cells); radar engine keeps running with the new truth; operator action "launch" journalled (v9), replayed headless, dropped by a seek before it; scenario file on disk unchanged.
- Work split into small lots, committed and pushed often (see [[unstable-network]]).

**Why:** the tool is heading to the game; precomputed truth and truth-fed guidance do not fit it.
**How to apply:** design real-time truth (stepper + history) before the KV launch; never use truth ids in operator-side guidance ([[radar-no-identity]]).
