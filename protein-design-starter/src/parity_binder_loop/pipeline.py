"""5-stage canonical Layer 2 closed-loop binder campaign runner."""

from __future__ import annotations

import asyncio
import csv
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from parity_cli.client import ParityComputeClient
from parity_cli.download import download_batch_async

from .config import NATURAL_AAS, CampaignConfig
from .submission import validate_submission_csv


@dataclass
class CandidateRecord:
    name: str
    sequence: str
    backbone_uri: str
    cofold_job_id: str | None = None
    complex_uri: str | None = None
    ipsae: float | None = None
    iptm: float | None = None
    ptm: float | None = None
    complex_plddt: float | None = None
    max_tm_score: float | None = None
    novelty_hits: list[str] = field(default_factory=list)
    novelty_pass: bool = True
    pi: float | None = None
    folded_charge: float | None = None
    wyman_delta_q: float | None = None
    his_count: int = 0
    his_shift_count: int | None = None


def extract_artifact_uris(
    job_or_item: dict[str, Any],
    *,
    extensions: tuple[str, ...] = (".pdb", ".cif", ".mmcif"),
) -> list[str]:
    """Extract canonical parity://jobs/<id>/<name> URIs matching given extensions."""
    job_id = str(job_or_item.get("job_id") or "")
    uris: list[str] = []
    for art in job_or_item.get("artifacts") or []:
        if not isinstance(art, dict):
            continue
        name = str(art.get("name") or "")
        if extensions and not name.lower().endswith(extensions):
            continue
        uri = art.get("uri")
        if isinstance(uri, str) and uri.startswith("parity://"):
            uris.append(uri)
        elif job_id and name:
            uris.append(f"parity://jobs/{job_id}/{name}")
    return uris


def select_primary_structure_uri(job_or_item: dict[str, Any]) -> str | None:
    uris = extract_artifact_uris(job_or_item, extensions=(".cif", ".mmcif", ".pdb"))
    if not uris:
        return None
    for marker in ("_structure.", "_sample_0.", "_sample_", "_design_0.", "_design_"):
        for uri in uris:
            if marker in uri.lower():
                return uri
    return uris[0]


def build_mpnn_batch_payload(
    cfg: CampaignConfig,
    backbone_uris: list[str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    defaults: dict[str, Any] = {
        "input": {
            "mode": "design",
            "chains_to_design": ["A"],
            "num_designs": cfg.seqs_per_backbone,
        },
        "model_options": {
            "model_type": cfg.mpnn_model_type,
            "temperature": cfg.mpnn_temperature,
            "pack_side_chains": False,
            "seed": cfg.seed,
        },
    }
    items = [
        {
            "id": f"bb_{i}",
            "input": {"structure": {"uri": uri}},
        }
        for i, uri in enumerate(backbone_uris)
    ]
    return defaults, items


def build_cofold_batch_payload(
    cfg: CampaignConfig,
    candidates: list[CandidateRecord],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Place shared target chain in defaults.input.chains and set msa='empty' on de-novo binders."""
    target_msa_mode = "managed" if cfg.cofold_msa_mode == "managed" else "empty"
    defaults: dict[str, Any] = {
        "input": {
            "chains": [
                {
                    "id": cfg.target_chain_id,
                    "type": "protein",
                    "sequence": cfg.target_sequence,
                    "msa": target_msa_mode,
                }
            ]
        },
        "model_options": {
            "preset": cfg.cofold_preset,
            "msa_mode": cfg.cofold_msa_mode,
            "output_format": cfg.cofold_output_format,
        },
    }
    items = [
        {
            "id": cand.name,
            "input": {
                "chains": [
                    {
                        "id": cfg.binder_chain_id,
                        "type": "protein",
                        "sequence": cand.sequence,
                        "msa": "empty",
                    }
                ]
            },
        }
        for cand in candidates
    ]
    return defaults, items


def build_sliced_binder_items(
    candidates: list[CandidateRecord],
    binder_chain_id: str,
) -> list[dict[str, Any]]:
    """Build server-side sliced binder structure references for Stage 4 batches."""
    return [
        {
            "id": cand.name,
            "input": {
                "structure": {
                    "uri": cand.complex_uri,
                    "chains": [binder_chain_id],
                }
            },
        }
        for cand in candidates
        if cand.complex_uri
    ]


def read_results_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def extract_mpnn_candidates(
    rows: list[dict[str, Any]],
    backbone_uris: list[str],
    *,
    min_length: int = 10,
    max_length: int = 250,
    limit: int | None = None,
) -> list[CandidateRecord]:
    seen: set[str] = set()
    candidates: list[CandidateRecord] = []
    for row in rows:
        if row.get("status") != "succeeded":
            continue
        item_id = str(row.get("batch_item_id") or "bb_0")
        bb_idx = int(row.get("batch_item_index") or 0)
        bb_uri = backbone_uris[bb_idx] if bb_idx < len(backbone_uris) else ""
        output = row.get("output") or {}
        designs = output.get("designs") or []
        for j, design in enumerate(designs):
            if not isinstance(design, dict):
                continue
            seq = str(design.get("sequence") or design.get("seq") or "").strip().upper()
            if not seq or seq in seen:
                continue
            if not (min_length <= len(seq) <= max_length):
                continue
            if not set(seq).issubset(NATURAL_AAS):
                continue
            seen.add(seq)
            candidates.append(
                CandidateRecord(
                    name=f"{item_id}_s{j}",
                    sequence=seq,
                    backbone_uri=bb_uri,
                    his_count=seq.count("H"),
                )
            )
            if limit is not None and len(candidates) >= limit:
                return candidates
    return candidates


def parse_cofold_metrics(output: dict[str, Any]) -> dict[str, float | None]:
    samples = output.get("samples")
    src = samples[0] if isinstance(samples, list) and samples and isinstance(samples[0], dict) else output
    conf = src.get("confidence") if isinstance(src.get("confidence"), dict) else {}

    def _pick(*keys: str) -> float | None:
        for container in (src, conf):
            for key in keys:
                val = container.get(key)
                if isinstance(val, (int, float)):
                    return float(val)
        return None

    return {
        "ipsae": _pick("ipsae"),
        "iptm": _pick("iptm"),
        "ptm": _pick("ptm"),
        "complex_plddt": _pick("complex_plddt"),
    }


def evaluate_foldseek_novelty(
    output: dict[str, Any],
    forbidden_pdb_ids: tuple[str, ...],
) -> tuple[float | None, list[str], bool]:
    max_tm = output.get("max_tm_score")
    max_tm_f = float(max_tm) if isinstance(max_tm, (int, float)) else None
    forbidden = {p.upper() for p in forbidden_pdb_ids}
    hits_found: list[str] = []
    for hit in output.get("hits") or []:
        if not isinstance(hit, dict):
            continue
        pdb_id = str(hit.get("pdb_id") or "").upper()
        target = str(hit.get("target") or "").upper()
        if pdb_id in forbidden or any(target.startswith(f) for f in forbidden):
            hits_found.append(pdb_id or target)
    return max_tm_f, sorted(set(hits_found)), len(hits_found) == 0


def _hydrate_output(
    client: ParityComputeClient,
    row: dict[str, Any],
) -> dict[str, Any]:
    out = row.get("output")
    if isinstance(out, dict):
        return out
    job_id = str(row.get("job_id") or "")
    if job_id:
        job = client.get_job(job_id)
        if isinstance(job.get("output"), dict):
            return job["output"]
    return {}


def _run_and_download_batch(
    *,
    client: ParityComputeClient,
    model: str,
    defaults: dict[str, Any],
    items: list[dict[str, Any]],
    max_budget_usd: float,
    out_dir: Path,
    concurrency: int = 4,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    submitted = client.submit_batch(
        model=model,
        defaults=defaults,
        items=items,
        max_budget_usd=max_budget_usd,
        concurrency=concurrency,
    )
    batch_id = str(submitted["batch_id"])
    final = client.wait_for_batch(batch_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = asyncio.run(
        download_batch_async(
            base_url=client.base_url,
            api_key=client.api_key,
            batch_id=batch_id,
            out_dir=out_dir,
            concurrency=8,
        )
    )
    results_path = Path(summary.results_jsonl_path) if summary.results_jsonl_path else out_dir / "results.jsonl"
    rows = read_results_jsonl(results_path) if results_path.exists() else []
    return final, rows


def run_campaign(
    cfg: CampaignConfig,
    *,
    out_dir: Path,
    api_key: str | None = None,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Execute the full 5-stage Layer 2 campaign and return campaign summary."""
    t_start = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    stages: dict[str, Any] = {}
    total_spent_usd = 0.0

    with ParityComputeClient(api_key=api_key, base_url=base_url) as client:
        # Stage 1: RFdiffusion backbones (full N,CA,C,O)
        t0 = time.monotonic()
        print("[stage 1/5] Submitting rfdiffusion backbone job...", flush=True)
        rfd_job = client.submit_job(
            model="rfdiffusion",
            input_data={"contig": cfg.contig},
            model_options={
                "num_designs": cfg.num_backbones,
                "diffuser_T": cfg.diffuser_T,
                "ckpt": "auto",
                "noise_scale": 1,
                "seed": cfg.seed,
            },
            wait=True,
        )
        if str(rfd_job.get("status", "")).lower() in ("queued", "running"):
            rfd_job = client.wait_for_job(str(rfd_job["job_id"]))
        if str(rfd_job.get("status", "")).lower() != "succeeded":
            raise RuntimeError(f"Stage 1 rfdiffusion failed: {rfd_job.get('error') or rfd_job.get('status')}")
        backbone_uris = extract_artifact_uris(rfd_job, extensions=(".pdb",))
        if not backbone_uris:
            raise RuntimeError("Stage 1 rfdiffusion produced no .pdb artifact URIs.")
        rfd_cost = float((rfd_job.get("usage") or {}).get("cost_usd") or 0)
        total_spent_usd += rfd_cost
        print(f"[stage 1/5] OK job={rfd_job['job_id']} backbones={len(backbone_uris)} cost=${rfd_cost:.4f}", flush=True)
        stages["stage1_rfdiffusion"] = {
            "job_id": rfd_job["job_id"],
            "status": rfd_job["status"],
            "backbone_uris": backbone_uris,
            "spent_usd": rfd_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

        # Stage 2: LigandMPNN inverse folding batch (chaining parity://jobs/... backbones)
        t0 = time.monotonic()
        print(f"[stage 2/5] Submitting ligandmpnn batch ({len(backbone_uris)} backbones)...", flush=True)
        mpnn_defaults, mpnn_items = build_mpnn_batch_payload(cfg, backbone_uris)
        mpnn_batch, mpnn_rows = _run_and_download_batch(
            client=client,
            model="ligandmpnn",
            defaults=mpnn_defaults,
            items=mpnn_items,
            max_budget_usd=cfg.triage_max_budget_usd,
            out_dir=out_dir / "stage2_ligandmpnn",
            concurrency=min(4, len(mpnn_items)),
        )
        candidates = extract_mpnn_candidates(
            mpnn_rows,
            backbone_uris,
            min_length=cfg.min_length,
            max_length=cfg.max_length,
            limit=cfg.top_k_cofold,
        )
        if not candidates:
            raise RuntimeError(f"Stage 2 ligandmpnn yielded zero valid candidates (batch {mpnn_batch['batch_id']}).")
        mpnn_cost = float(mpnn_batch.get("spent_usd") or 0)
        total_spent_usd += mpnn_cost
        stages["stage2_ligandmpnn"] = {
            "batch_id": mpnn_batch["batch_id"],
            "status": mpnn_batch["status"],
            "candidate_count": len(candidates),
            "spent_usd": mpnn_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

        print(f"[stage 2/5] OK batch={mpnn_batch['batch_id']} status={mpnn_batch['status']} candidates={len(candidates)} cost=${mpnn_cost:.4f}", flush=True)
        # Stage 3: Boltz-2 co-folding batch (shared target chain A in defaults for MSA dedup)
        t0 = time.monotonic()
        print(f"[stage 3/5] Submitting {cfg.cofold_model} batch ({len(candidates)} candidates, shared target chain {cfg.target_chain_id})...", flush=True)
        cf_defaults, cf_items = build_cofold_batch_payload(cfg, candidates)
        cf_batch, cf_rows = _run_and_download_batch(
            client=client,
            model=cfg.cofold_model,
            defaults=cf_defaults,
            items=cf_items,
            max_budget_usd=cfg.cofold_max_budget_usd,
            out_dir=out_dir / "stage3_cofold",
            concurrency=min(4, len(cf_items)),
        )
        cand_by_name = {c.name: c for c in candidates}
        for row in cf_rows:
            if row.get("status") != "succeeded":
                continue
            cand = cand_by_name.get(str(row.get("batch_item_id") or ""))
            if cand is None:
                continue
            cand.cofold_job_id = str(row.get("job_id") or "")
            cand.complex_uri = select_primary_structure_uri(row)
            metrics = parse_cofold_metrics(_hydrate_output(client, row))
            cand.ipsae = metrics["ipsae"]
            cand.iptm = metrics["iptm"]
            cand.ptm = metrics["ptm"]
            cand.complex_plddt = metrics["complex_plddt"]

        cf_cost = float(cf_batch.get("spent_usd") or 0)
        total_spent_usd += cf_cost
        stages["stage3_cofold"] = {
            "batch_id": cf_batch["batch_id"],
            "status": cf_batch["status"],
            "succeeded_items": cf_batch.get("succeeded_items"),
            "spent_usd": cf_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

        print(f"[stage 3/5] OK batch={cf_batch['batch_id']} status={cf_batch['status']} succeeded={cf_batch.get('succeeded_items')} cost=${cf_cost:.4f}", flush=True)
        # Stage 4: Server-side binder chain slicing (chains: ["B"]) into Foldseek, PROPKA3, pKAI
        folded = [c for c in candidates if c.complex_uri]
        folded.sort(
            key=lambda c: (
                c.ipsae if c.ipsae is not None else -1.0,
                c.iptm if c.iptm is not None else -1.0,
                c.complex_plddt if c.complex_plddt is not None else -1.0,
            ),
            reverse=True,
        )
        top_triage = folded[: cfg.top_k_triage]
        sliced_items = build_sliced_binder_items(top_triage, cfg.binder_chain_id)
        if not sliced_items:
            raise RuntimeError("Stage 3 co-fold produced no structure artifact URIs for triage.")

        # 4A: Foldseek novelty
        t0 = time.monotonic()
        print(f"[stage 4a/5] Submitting foldseek batch ({len(sliced_items)} sliced chain-{cfg.binder_chain_id} refs)...", flush=True)
        fs_batch, fs_rows = _run_and_download_batch(
            client=client,
            model="foldseek",
            defaults={
                "input": {"database": cfg.foldseek_database},
                "model_options": {
                    "alignment_type": cfg.foldseek_alignment_type,
                    "max_seqs": 20,
                    "evalue_threshold": 10,
                    "tmalign_fast": True,
                },
            },
            items=sliced_items,
            max_budget_usd=cfg.triage_max_budget_usd,
            out_dir=out_dir / "stage4a_foldseek",
            concurrency=min(4, len(sliced_items)),
        )
        for row in fs_rows:
            if row.get("status") != "succeeded":
                continue
            cand = cand_by_name.get(str(row.get("batch_item_id") or ""))
            if cand is None:
                continue
            max_tm, hits_found, passed = evaluate_foldseek_novelty(
                _hydrate_output(client, row),
                cfg.forbidden_pdb_ids,
            )
            cand.max_tm_score = max_tm
            cand.novelty_hits = hits_found
            cand.novelty_pass = passed
        fs_cost = float(fs_batch.get("spent_usd") or 0)
        total_spent_usd += fs_cost
        stages["stage4a_foldseek"] = {
            "batch_id": fs_batch["batch_id"],
            "status": fs_batch["status"],
            "spent_usd": fs_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

        print(f"[stage 4a/5] OK batch={fs_batch['batch_id']} status={fs_batch['status']} cost=${fs_cost:.4f}", flush=True)
        # 4B: PROPKA3 dual-pH charge & Wyman delta-Q
        t0 = time.monotonic()
        print(f"[stage 4b/5] Submitting propka3 batch ({len(sliced_items)} sliced refs)...", flush=True)
        pk_batch, pk_rows = _run_and_download_batch(
            client=client,
            model="propka3",
            defaults={
                "model_options": {
                    "ph": cfg.ph,
                    "reference_ph": cfg.reference_ph,
                    "keep_protons": False,
                }
            },
            items=sliced_items,
            max_budget_usd=cfg.triage_max_budget_usd,
            out_dir=out_dir / "stage4b_propka3",
            concurrency=min(4, len(sliced_items)),
        )
        for row in pk_rows:
            if row.get("status") != "succeeded":
                continue
            cand = cand_by_name.get(str(row.get("batch_item_id") or ""))
            if cand is None:
                continue
            out = _hydrate_output(client, row)
            if isinstance(out.get("isoelectric_point"), (int, float)):
                cand.pi = float(out["isoelectric_point"])
            if isinstance(out.get("folded_charge_at_ph"), (int, float)):
                cand.folded_charge = float(out["folded_charge_at_ph"])
            if isinstance(out.get("wyman_delta_q"), (int, float)):
                cand.wyman_delta_q = float(out["wyman_delta_q"])
        pk_cost = float(pk_batch.get("spent_usd") or 0)
        total_spent_usd += pk_cost
        stages["stage4b_propka3"] = {
            "batch_id": pk_batch["batch_id"],
            "status": pk_batch["status"],
            "spent_usd": pk_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

        print(f"[stage 4b/5] OK batch={pk_batch['batch_id']} status={pk_batch['status']} cost=${pk_cost:.4f}", flush=True)
        # 4C: pKAI+ residue shifts
        t0 = time.monotonic()
        print(f"[stage 4c/5] Submitting pkai batch ({len(sliced_items)} sliced refs)...", flush=True)
        pkai_batch, pkai_rows = _run_and_download_batch(
            client=client,
            model="pkai",
            defaults={
                "model_options": {
                    "model_variant": cfg.pkai_variant,
                    "ph": cfg.ph,
                    "reference_ph": cfg.reference_ph,
                }
            },
            items=sliced_items,
            max_budget_usd=cfg.triage_max_budget_usd,
            out_dir=out_dir / "stage4c_pkai",
            concurrency=min(4, len(sliced_items)),
        )
        for row in pkai_rows:
            if row.get("status") != "succeeded":
                continue
            cand = cand_by_name.get(str(row.get("batch_item_id") or ""))
            if cand is None:
                continue
            out = _hydrate_output(client, row)
            his_shifts = out.get("his_shifts")
            if isinstance(his_shifts, list):
                cand.his_shift_count = len(his_shifts)
        pkai_cost = float(pkai_batch.get("spent_usd") or 0)
        total_spent_usd += pkai_cost
        stages["stage4c_pkai"] = {
            "batch_id": pkai_batch["batch_id"],
            "status": pkai_batch["status"],
            "spent_usd": pkai_cost,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }

    # Stage 5: Rank, export CSV, and validate
    ranked = sorted(
        top_triage,
        key=lambda c: (
            1 if c.novelty_pass else 0,
            c.ipsae if c.ipsae is not None else -1.0,
            c.iptm if c.iptm is not None else -1.0,
            c.complex_plddt if c.complex_plddt is not None else -1.0,
        ),
        reverse=True,
    )[: cfg.max_rows]

    csv_path = out_dir / "ranked_candidates.csv"
    fieldnames = [
        "name",
        "sequence",
        "molecule_class",
        "ipsae",
        "iptm",
        "ptm",
        "complex_plddt",
        "max_tm_score",
        "novelty_pass",
        "pi",
        "folded_charge",
        "wyman_delta_q",
        "his_count",
        "his_shift_count",
        "complex_uri",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for cand in ranked:
            writer.writerow(
                {
                    "name": cand.name,
                    "sequence": cand.sequence,
                    "molecule_class": cfg.molecule_class,
                    "ipsae": "" if cand.ipsae is None else round(cand.ipsae, 4),
                    "iptm": "" if cand.iptm is None else round(cand.iptm, 4),
                    "ptm": "" if cand.ptm is None else round(cand.ptm, 4),
                    "complex_plddt": "" if cand.complex_plddt is None else round(cand.complex_plddt, 4),
                    "max_tm_score": "" if cand.max_tm_score is None else round(cand.max_tm_score, 4),
                    "novelty_pass": str(cand.novelty_pass).lower(),
                    "pi": "" if cand.pi is None else round(cand.pi, 4),
                    "folded_charge": "" if cand.folded_charge is None else round(cand.folded_charge, 4),
                    "wyman_delta_q": "" if cand.wyman_delta_q is None else round(cand.wyman_delta_q, 4),
                    "his_count": cand.his_count,
                    "his_shift_count": "" if cand.his_shift_count is None else cand.his_shift_count,
                    "complex_uri": cand.complex_uri or "",
                }
            )

    validation_errors = validate_submission_csv(
        csv_path,
        max_rows=cfg.max_rows,
        min_length=cfg.min_length,
        max_length=cfg.max_length,
    )
    summary_payload = {
        "campaign": cfg.name,
        "target": cfg.target_name,
        "total_spent_usd": round(total_spent_usd, 6),
        "total_elapsed_s": round(time.monotonic() - t_start, 2),
        "stages": stages,
        "ranked_candidates": [asdict(c) for c in ranked],
        "csv_path": str(csv_path),
        "validation_errors": validation_errors,
    }
    summary_path = out_dir / "campaign_summary.json"
    summary_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
    if validation_errors:
        raise RuntimeError(f"Submission CSV validation failed: {validation_errors}")
    return summary_payload
