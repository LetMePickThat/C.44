"""STAGES -- explicit names of the computation stages, shown in the window and the documentation (user, 1 December
2026); the short ids S0..S3 stay the internal keys (folders out/<model>/S1, file names, --stage, --until)."""
from __future__ import annotations

NAMES = {"S0": "Mesh check", "S1": "Single bounce (PO)", "S2": "Multiple bounces (SBR)",
         "S3": "Bounces + edges"}


def name(stage: str) -> str:
    return NAMES.get(stage, stage)


def take_bands(P, argv):
    """--bands S,Ku at the head of argv -> (bands, remaining argv); every band (frequencies.bands) when absent (user,
    1 Dec 2026: compute some bands or all)."""
    if argv[:1] != ["--bands"]:
        return list(P.bands()), argv
    if len(argv) < 2:
        raise SystemExit("--bands needs a comma list of bands, e.g. --bands S")
    bands = [b for b in argv[1].split(",") if b]
    unknown = [b for b in bands if b not in P.bands()]
    if unknown:
        raise SystemExit(f"unknown band(s) {', '.join(unknown)}; bands: {', '.join(P.bands())}")
    return [b for b in P.bands() if b in bands], argv[2:]
