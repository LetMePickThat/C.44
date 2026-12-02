---
name: no-overfit-one-model
description: SER calculator speed / method work must hold for every model (FR, US, cylinders, F-117A...), never tuned on the F-117A alone
metadata:
  type: feedback
---

When working on the RCS calculator's computation time or methods, do not overfit on the F-117A (user, 2 Dec 2026, "Attention a ne pas overfitter sur F-117A pendant le developpement").

**Why:** the F-117A is a faceted aircraft with flat facets and a forced mirror; the satellites (FR, US, _B variants) and the cylinders have curved, refined surfaces, open sheets, transparent materials. A speed-up or a shortcut that only pays on flat facets can be useless or wrong on them.

**How to apply:** profile and compare on several models (at least one satellite, one cylinder, the F-117A) and both bands; per-model options (like models.refine_off) rather than global changes justified by one model. Same decision that day: run_all skips S1 systematically (S2 contains the first bounce, S3 uses S2 only; --with-s1 for diagnosis). See [[ser-calculator]], [[performance-risks]].
