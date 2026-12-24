from __future__ import annotations

from pathlib import Path

from parity_binder_loop.config import load_config
from parity_binder_loop.pipeline import (
    CandidateRecord,
    build_cofold_batch_payload,
    build_mpnn_batch_payload,
    build_sliced_binder_items,
    evaluate_foldseek_novelty,
    extract_artifact_uris,
    extract_mpnn_candidates,
    parse_cofold_metrics,
    select_primary_structure_uri,
)
from parity_binder_loop.submission import validate_submission_csv

STARTER_ROOT = Path(__file__).resolve().parent.parent


def test_load_tfr1_smoke_config() -> None:
    cfg = load_config(STARTER_ROOT / "configs" / "tfr1_smoke.yaml")
    assert cfg.target_uniprot_id == "P02786"
    assert len(cfg.target_sequence) == 195
    assert cfg.target_chain_id == "A"
    assert cfg.binder_chain_id == "B"
    assert "6WRV" in cfg.forbidden_pdb_ids


def test_extract_artifact_uris_and_primary_selection() -> None:
    job = {
        "job_id": "job-123",
        "artifacts": [
            {"name": "boltz2_pae_0.npz", "uri": "parity://jobs/job-123/boltz2_pae_0.npz"},
            {"name": "boltz2_sample_1.cif", "uri": "parity://jobs/job-123/boltz2_sample_1.cif"},
            {"name": "boltz2_sample_0.cif"},
        ],
    }
    assert extract_artifact_uris(job, extensions=(".cif",)) == [
        "parity://jobs/job-123/boltz2_sample_1.cif",
        "parity://jobs/job-123/boltz2_sample_0.cif",
    ]
    assert select_primary_structure_uri(job) == "parity://jobs/job-123/boltz2_sample_0.cif"


def test_batch_payload_builders_use_canonical_layer2_refs_and_msa_dedup() -> None:
    cfg = load_config(STARTER_ROOT / "configs" / "tfr1_smoke.yaml")

    mpnn_defaults, mpnn_items = build_mpnn_batch_payload(
        cfg,
        ["parity://jobs/rfd-1/rfd_design_0.pdb", "parity://jobs/rfd-1/rfd_design_1.pdb"],
    )
    assert mpnn_defaults["model_options"]["model_type"] == "soluble_mpnn"
    assert mpnn_items[0]["input"]["structure"] == {"uri": "parity://jobs/rfd-1/rfd_design_0.pdb"}

    cands = [
        CandidateRecord(
            name="bb_0_s0",
            sequence="ACDEFGHIKLMNPQRSTVWY",
            backbone_uri="parity://jobs/rfd-1/rfd_design_0.pdb",
            complex_uri="parity://jobs/cf-1/boltz2_sample_0.cif",
        )
    ]
    cf_defaults, cf_items = build_cofold_batch_payload(cfg, cands)
    assert cf_defaults["input"]["chains"][0]["id"] == "A"
    assert cf_defaults["input"]["chains"][0]["sequence"] == cfg.target_sequence
    assert cf_defaults["input"]["chains"][0]["msa"] == "managed"
    assert cf_items[0]["input"]["chains"] == [
        {"id": "B", "type": "protein", "sequence": "ACDEFGHIKLMNPQRSTVWY", "msa": "empty"}
    ]

    sliced = build_sliced_binder_items(cands, "B")
    assert sliced == [
        {
            "id": "bb_0_s0",
            "input": {
                "structure": {
                    "uri": "parity://jobs/cf-1/boltz2_sample_0.cif",
                    "chains": ["B"],
                }
            },
        }
    ]


def test_parsers_and_novelty_gate() -> None:
    mpnn_rows = [
        {
            "status": "succeeded",
            "batch_item_id": "bb_0",
            "batch_item_index": 0,
            "output": {
                "designs": [
                    {"sequence": "ACDEFGHIKLMNPQRSTVWY"},
                    {"sequence": "ACDEFGHIKLMNPQRSTVWY"},  # duplicate
                    {"sequence": "SHORT"},  # too short
                    {"sequence": "ACDEFGHIKLMNPQRSTVWX"},  # non-natural X
                    {"sequence": "MHHHHHHACDEFGHIKLMNP"},
                ]
            },
        }
    ]
    cands = extract_mpnn_candidates(mpnn_rows, ["parity://jobs/rfd/d0.pdb"])
    assert len(cands) == 2
    assert cands[0].his_count == 1
    assert cands[1].his_count == 7

    metrics = parse_cofold_metrics(
        {"samples": [{"ipsae": 0.42, "iptm": 0.71, "ptm": 0.88, "complex_plddt": 0.91}]}
    )
    assert metrics == {"ipsae": 0.42, "iptm": 0.71, "ptm": 0.88, "complex_plddt": 0.91}

    canonical_metrics = parse_cofold_metrics(
        {"format": "mmcif", "confidence": {"ipsae": 0.0, "iptm": 0.3268, "ptm": 0.7378, "complex_plddt": 0.842}}
    )
    assert canonical_metrics == {"ipsae": 0.0, "iptm": 0.3268, "ptm": 0.7378, "complex_plddt": 0.842}

    max_tm, hits, passed = evaluate_foldseek_novelty(
        {"max_tm_score": 0.89, "hits": [{"pdb_id": "3Q4H", "target": "3q4h-assembly1_A"}]},
        ("6WRV", "3DS18"),
    )
    assert max_tm == 0.89 and hits == [] and passed is True

    _, hits_bad, passed_bad = evaluate_foldseek_novelty(
        {"max_tm_score": 0.95, "hits": [{"pdb_id": "6WRV", "target": "6wrv-assembly1_B"}]},
        ("6WRV", "3DS18"),
    )
    assert hits_bad == ["6WRV"] and passed_bad is False


def test_validate_submission_csv(tmp_path: Path) -> None:
    good = tmp_path / "good.csv"
    good.write_text(
        "name,sequence,molecule_class\n"
        "cand_0,ACDEFGHIKLMNPQRSTVWY,protein\n"
        "cand_1,MHHHHHHACDEFGHIKLMNP,protein\n",
        encoding="utf-8",
    )
    assert validate_submission_csv(good) == []

    bad = tmp_path / "bad.csv"
    bad.write_text(
        "name,sequence,molecule_class\n"
        "cand_0,ACDEFGHIKLMNPQRSTVWY,single_chain\n"
        "cand_0,ACDEFGHIKLMNPQRSTVWX,protein\n",
        encoding="utf-8",
    )
    errs = validate_submission_csv(bad)
    assert any("molecule_class" in e for e in errs)
    assert any("duplicate name" in e for e in errs)
    assert any("non-natural" in e for e in errs)
