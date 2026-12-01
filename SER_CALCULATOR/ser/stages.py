"""STAGES -- explicit names of the computation stages, shown in the window and the documentation (user, 1 December
2026); the short ids S0..S3 stay the internal keys (folders out/S1, file names, --stage, --until)."""
from __future__ import annotations

NAMES = {"S0": "Mesh check", "S1": "Single bounce (PO)", "S2": "Multiple bounces (SBR)",
         "S3": "Bounces + edges"}


def name(stage: str) -> str:
    return NAMES.get(stage, stage)
