---
name: ser-probable-values
description: "for the SER_CALCULATOR, propose PROBABLE (mid-range) values, not the optimistic end used for the radar"
metadata:
  node_type: memory
  type: feedback
  originSessionId: be4bebf3-5f11-404a-bb16-675f3c84b2fa
  modified: 2026-11-30T21:52:27.667Z
---

For the RCS calculator (SER_CALCULATOR), the user wants probable values, "type milieu-de-bande" (middle of the
plausible range), NOT the optimistic end of the range (user, 30 Nov 2026, at the start of S3).

**Why:** the radar project rule "take the optimistic end" ([[session-workflow]], 2026-10-21) concerns 2050-2060
technology of the radar; the RCS of the targets must be realistic, an optimistic RCS would flatter detection.
**How to apply:** at every SER step, when proposing a value from a range, take its middle and say so; earlier choices
made under the optimistic rule (PEC everywhere, perfectly flat panels) were kept by the user, flag them if relevant
([[ser-calculator]]).
