"""Family 1 bis -- reference cases of the frozen model (step 5.6, user 5 December 2026).

The current outputs of every case against the archive tests/reference/<REFERENCE_VERSION>/ (tests/freeze_reference.py),
at the snapshot tolerance. A gap is REPORTED, never failed (the model may evolve after V6.53.2; the trace remains):
a pytest warning per case and tests/.reference_diff_last.md (local), with the number of values that differ and the key
figures that changed. Test values, not radar performance.
"""
import os
import warnings

import pytest

import testbench as tb

REPORT = os.path.join(tb.TESTS_DIR, ".reference_diff_last.md")
_rows = {}


class ReferenceGap(UserWarning):
    """The current outputs differ from the reference cases of the frozen model."""


@pytest.fixture(scope="module", autouse=True)
def _report():
    yield
    if not _rows:
        return
    lines = [f"# Gap to the reference cases {tb.REFERENCE_VERSION} (test values only)", ""]
    for case, (n, kf) in _rows.items():
        lines.append(f"## {case}: {n} value(s) differ")
        lines.append("")
        if kf:
            lines += ["| Key figure | Reference | Current |", "|---|---|---|"]
            lines += [f"| {k} | {a} | {b} |" for k, a, b in kf]
        else:
            lines.append("_no key figure changed_")
        lines.append("")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def test_reference_archive_is_complete():
    """The reference archive of the frozen version exists; a case added since has no reference and is reported, not
    failed."""
    missing = [c for c in tb.case_names() if not os.path.exists(tb.reference_path(c))]
    assert os.path.exists(os.path.join(tb.REFERENCE_DIR, tb.REFERENCE_VERSION, "MANIFEST.json")), \
        "no reference archive: python tests/freeze_reference.py"
    # a case added after the archive has no reference: reported, not failed
    if missing:
        warnings.warn(ReferenceGap(f"cases without a {tb.REFERENCE_VERSION} reference: {missing}"))


@pytest.mark.parametrize("case", tb.case_names())
def test_gap_to_reference(case):
    """The outputs of a case against its archived reference (relative 1e-9); a gap is reported with the key figures
    that changed, never failed."""
    if not os.path.exists(tb.reference_path(case)):
        pytest.skip(f"'{case}' has no {tb.REFERENCE_VERSION} reference")
    ref, cur = tb.load_reference(case), tb.compute_case(case)
    diffs = tb.differences(ref, cur)
    kr, kc = tb.key_figures(case, ref), tb.key_figures(case, cur)
    kf = [(k, kr.get(k), kc.get(k)) for k in list(kr) + [k for k in kc if k not in kr]
          if tb.differences(kr.get(k), kc.get(k))]
    _rows[case] = (len(diffs), kf)
    if diffs:
        warnings.warn(ReferenceGap(f"'{case}': {len(diffs)} value(s) differ from the {tb.REFERENCE_VERSION} "
                                   f"reference ({len(kf)} key figure(s)); see {REPORT}"))
