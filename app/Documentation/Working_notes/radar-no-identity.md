---
name: radar-no-identity
description: the radar never classifies identity (friend / hostile ...); it only attempts radar characterisation; CMS adds behavioural characterisation
metadata:
  type: project
---

User, 6 Dec 2026 (6.4 framing): the radar does NO classification (identity); it only makes attempts at radar
characterisation (class from its own measurements). The CMS (combat management system) completes it with a
behavioural characterisation, outside the radar. Truth identities never reach the radar (oracle returns measurable
echoes only; echo -> object association goes to a separate scoring file for 6.6).

**Why:** separation of responsibilities radar / CMS, and the radar must never read the truth.
**How to apply:** in 6.4+ never pass object ids, classes or identities to radar code (radar/loop/); characterisation features
come only from measured quantities. See [[global-scenario-simulator]], [[radar-roadmap]].
