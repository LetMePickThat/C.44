---
name: user-runs-computations
description: SER_CALCULATOR - never launch run_all / stage computations; the user starts them himself from the GUI
metadata:
  node_type: memory
  type: feedback
  originSessionId: 863aff8f-3a29-4618-bda9-662036e604ee
  modified: 2026-12-02T14:39:43.692Z
---

Never launch the RCS computations (run_all.py, s0..s3 scripts on real models) myself: prepare the models / parameters, then tell the user what to compute; he starts it from the GUI (user, 2 Dec 2026: "je relancerai les calculs à la main", then refused a run_all of F117_RHINE: "je vais le faire via le gui").

**Why:** he wants to control what runs on his machine and see it in the GUI table (stage times, progress).
**How to apply:** quick diagnostics on existing data (reading npz, a function call, S0 in a scratch folder) are fine; anything that writes results in SER_CALCULATOR/out or takes minutes: hand over. Related: [[ask-before-tests]].
