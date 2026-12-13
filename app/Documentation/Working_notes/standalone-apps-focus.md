---
name: standalone-apps-focus
description: "work on the standalone apps (Radar Mission Preparation, Radar Mission Player), not on the Radar Suite, which will be rebuilt entirely later"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 978b5cc0-822f-4748-8c12-2086e4a46358
  modified: 2026-12-12T11:35:05.515Z
---

Focus on the standalone applications (Radar Mission Preparation = ui/suite/main_window.MainWindow, Radar Mission Player); do not spend effort on the Radar Suite (ui/suite/window.SuiteWindow), it will be rebuilt entirely later (user, 12 December 2026).

**Why:** the suite's integration will be redone from scratch; work there is wasted.

**How to apply:** check and screenshot changes in the standalone windows; do not adapt ui/suite/window.py or test_suite for new features unless asked. Related: [[feedback-reuse-finished-tools]].

**Update 13 December 2026 (user):** Radar Suite removed; ui/suite/ renamed ui/common/ (Radar Mission Preparation = ui/common/main_window.MainWindow). Decision_journal.md, last entry.
