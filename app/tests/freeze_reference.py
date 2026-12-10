"""Archives the outputs of the frozen model as its reference cases, ONCE (step 5.6, user 5 December 2026).

    python tests/freeze_reference.py

Writes tests/reference/<version>/<case>.json for every case of the test bench (testbench.case_names()) and
MANIFEST.json (model version, stamp of the parameter values, commit, date). Refuses to run when:
  - the archive of this version already exists (a reference is never refrozen: a new model version gets its own folder);
  - the version is not that of the model (testbench.REFERENCE_VERSION against radar_model.MODEL_VERSION);
  - a snapshot is missing.
The archived outputs are the SNAPSHOTS of the frozen model: run it only after an N3 that found no gap between the
snapshots and the current code (tests/.impact_last.md, 0 value differs; V6.53.2: N3 of 5 December 2026); the next N3
confirms the archive through tests/test_reference.py. Test values, not radar performance.
"""
import json
import os
import subprocess
import sys
import time

import testbench as tb
from core.infra import params as pm  # noqa: E402  (path set by testbench)
from core.rf import radar_model as rm  # noqa: E402


def main() -> int:
    version = tb.REFERENCE_VERSION
    if version != f"V{rm.MODEL_VERSION}":
        print(f"testbench.REFERENCE_VERSION {version} is not the model version V{rm.MODEL_VERSION}")
        return 1
    out = os.path.join(tb.REFERENCE_DIR, version)
    if os.path.exists(out):
        print(f"{out} exists: a reference is never refrozen")
        return 1
    cases = tb.case_names()
    data = {}
    for case in cases:
        if not os.path.exists(tb.snapshot_path(case)):
            print(f"{case}: no snapshot")
            return 1
        data[case] = tb.load_snapshot(case)
    os.makedirs(out)
    for case, d in data.items():
        with open(tb.reference_path(case), "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=1, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
        print(f"archived {tb.reference_path(case)}")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=tb.ROOT, capture_output=True,
                            text=True).stdout.strip()
    manifest = dict(model_version=version, values_stamp=pm.values_stamp(), commit=commit,
                    date=time.strftime("%Y-%m-%d"), cases=cases, rel_tol=tb.REL_TOL, source="tests/snapshots (N3 of the date: 0 value differs)",
                    note="Outputs of the frozen model on the test missions; test values, not radar performance. "
                         "Never refrozen (step 5.6, user 5 December 2026).")
    with open(os.path.join(out, "MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"manifest {os.path.join(out, 'MANIFEST.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
