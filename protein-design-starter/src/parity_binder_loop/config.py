"""Typed YAML campaign config loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

NATURAL_AAS = frozenset("ACDEFGHIKLMNPQRSTVWY")


@dataclass(frozen=True)
class CampaignConfig:
    name: str
    target_name: str
    target_uniprot_id: str
    target_chain_id: str
    target_sequence: str

    binder_chain_id: str = "B"
    molecule_class: str = "protein"
    contig: str = "70-70"
    num_backbones: int = 2
    diffuser_T: int = 25
    seqs_per_backbone: int = 2
    mpnn_model_type: str = "soluble_mpnn"
    mpnn_temperature: float = 0.1
    seed: int = 42

    cofold_model: str = "boltz-2"
    cofold_preset: str = "standard"
    cofold_msa_mode: str = "managed"
    cofold_output_format: str = "mmcif"
    top_k_cofold: int = 2
    cofold_max_budget_usd: float = 1.50

    top_k_triage: int = 2
    foldseek_database: str = "pdb"
    foldseek_alignment_type: str = "tmalign"
    forbidden_pdb_ids: tuple[str, ...] = field(default_factory=tuple)
    ph: float = 7.4
    reference_ph: float = 6.0
    pkai_variant: str = "pKAI+"
    triage_max_budget_usd: float = 0.50

    max_rows: int = 20
    min_length: int = 10
    max_length: int = 250


def _validate_seq(seq: str, label: str) -> str:
    cleaned = "".join(seq.split()).upper()
    if not cleaned:
        raise ValueError(f"{label} sequence must not be empty.")
    invalid = sorted(set(cleaned) - NATURAL_AAS)
    if invalid:
        raise ValueError(f"{label} sequence has non-natural residues: {''.join(invalid)}")
    return cleaned


def load_config(path: Path) -> CampaignConfig:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Campaign config {path} must be a YAML mapping.")

    target = raw["target"]
    binder = raw.get("binder", {})
    cofold = raw.get("cofold", {})
    triage = raw.get("triage", {})
    sub = raw.get("submission", {})

    cfg = CampaignConfig(
        name=str(raw.get("name", path.stem)),
        target_name=str(target.get("name", "")),
        target_uniprot_id=str(target.get("uniprot_id", "")),
        target_chain_id=str(target.get("chain_id", "A")),
        target_sequence=_validate_seq(str(target["sequence"]), "target"),
        binder_chain_id=str(binder.get("chain_id", "B")),
        molecule_class=str(binder.get("molecule_class", "protein")).lower(),
        contig=str(binder.get("contig", "70-70")),
        num_backbones=int(binder.get("num_backbones", 2)),
        diffuser_T=int(binder.get("diffuser_T", 25)),
        seqs_per_backbone=int(binder.get("seqs_per_backbone", 2)),
        mpnn_model_type=str(binder.get("mpnn_model_type", "soluble_mpnn")),
        mpnn_temperature=float(binder.get("mpnn_temperature", 0.1)),
        seed=int(binder.get("seed", 42)),
        cofold_model=str(cofold.get("model", "boltz-2")),
        cofold_preset=str(cofold.get("preset", "standard")),
        cofold_msa_mode=str(cofold.get("msa_mode", "managed")),
        cofold_output_format=str(cofold.get("output_format", "mmcif")),
        top_k_cofold=int(cofold.get("top_k", 2)),
        cofold_max_budget_usd=float(cofold.get("max_budget_usd", 1.50)),
        top_k_triage=int(triage.get("top_k", 2)),
        foldseek_database=str(triage.get("foldseek_database", "pdb")),
        foldseek_alignment_type=str(triage.get("foldseek_alignment_type", "tmalign")),
        forbidden_pdb_ids=tuple(str(p).upper() for p in triage.get("forbidden_pdb_ids", [])),
        ph=float(triage.get("ph", 7.4)),
        reference_ph=float(triage.get("reference_ph", 6.0)),
        pkai_variant=str(triage.get("pkai_variant", "pKAI+")),
        triage_max_budget_usd=float(triage.get("max_batch_budget_usd", 0.50)),
        max_rows=int(sub.get("max_rows", 20)),
        min_length=int(sub.get("min_length", 10)),
        max_length=int(sub.get("max_length", 250)),
    )
    if cfg.num_backbones < 1 or cfg.seqs_per_backbone < 1:
        raise ValueError("num_backbones and seqs_per_backbone must be >= 1.")
    if cfg.cofold_max_budget_usd < 0 or cfg.triage_max_budget_usd < 0:
        raise ValueError("Budget caps must be non-negative.")
    if cfg.target_chain_id == cfg.binder_chain_id:
        raise ValueError("target_chain_id and binder_chain_id must differ.")
    return cfg
