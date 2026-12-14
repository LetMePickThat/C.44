---
name: unstable-network
description: "the user's network often drops; work in small tasks, commit and push after each one"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 34b5e1cb-a596-4b6f-b4a1-968aacae865b
  modified: 2026-12-14T07:06:06.874Z
---

The user's network is unstable: internet drops often interrupt a session (user, 14 December 2026). An interrupted
turn is usually a network loss, not a hung command.

**Why:** work not committed and pushed can be lost, and a long single step may be cut halfway.

**How to apply:** split work into small tasks, commit and push after each (keep the remote never broken: a local
commit can wait for the next step before the push); after an interruption, check `git status` and resume from the
last commit. See [[session-workflow]].
