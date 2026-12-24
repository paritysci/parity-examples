"""Deterministic submission CSV validator."""

from __future__ import annotations

import csv
from pathlib import Path

from .config import NATURAL_AAS

ALLOWED_MOLECULE_CLASSES = frozenset(
    {"protein", "nanobody", "scfv", "fab_kappa", "fab_lambda"}
)
REQUIRED_COLUMNS = ("name", "sequence", "molecule_class")


def validate_submission_csv(
    csv_path: Path,
    *,
    max_rows: int = 20,
    min_length: int = 10,
    max_length: int = 250,
) -> list[str]:
    """Return a list of validation error strings (empty list means valid)."""
    errors: list[str] = []
    if not csv_path.exists():
        return [f"Submission file not found: {csv_path}"]

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames or []
        for col in REQUIRED_COLUMNS:
            if col not in fieldnames:
                errors.append(f"Missing required column: {col}")
        if errors:
            return errors
        rows = list(reader)

    if not rows:
        return ["Submission CSV contains zero candidate rows."]
    if len(rows) > max_rows:
        errors.append(f"Too many rows: {len(rows)} > max_rows ({max_rows}).")

    seen_names: set[str] = set()
    seen_seqs: set[str] = set()
    for idx, row in enumerate(rows, start=1):
        name = (row.get("name") or "").strip()
        seq = (row.get("sequence") or "").strip().upper()
        mclass = (row.get("molecule_class") or "").strip()

        if not name:
            errors.append(f"Row {idx}: empty name.")
        elif name in seen_names:
            errors.append(f"Row {idx}: duplicate name '{name}'.")
        seen_names.add(name)

        if mclass not in ALLOWED_MOLECULE_CLASSES:
            errors.append(
                f"Row {idx} ({name}): invalid molecule_class '{mclass}' (expected one of {sorted(ALLOWED_MOLECULE_CLASSES)})."
            )

        if not seq:
            errors.append(f"Row {idx} ({name}): empty sequence.")
            continue
        if seq in seen_seqs:
            errors.append(f"Row {idx} ({name}): duplicate sequence.")
        seen_seqs.add(seq)

        bad_aa = sorted(set(seq) - NATURAL_AAS)
        if bad_aa:
            errors.append(
                f"Row {idx} ({name}): non-natural amino acid(s): {''.join(bad_aa)}."
            )
        if not (min_length <= len(seq) <= max_length):
            errors.append(
                f"Row {idx} ({name}): length {len(seq)} outside [{min_length}, {max_length}]."
            )

    return errors
