---
name: parity-protein-design-loop
description: Run a closed-loop de-novo protein binder design campaign on Parity Compute using canonical Layer 2 parity:// artifact chaining, per-chain Managed MSA deduplication, homogeneous batches, Foldseek novelty gating, and dual-pH pKa scoring.
---

# Parity Protein Design Loop Skill

Use this skill to design, fold, triage, and rank de-novo protein binders via **Parity Compute** (`https://mcp.paritysci.com` and `parity-cli`) with zero local GPUs.

## Prerequisites

- `PARITY_API_KEY` set (from `compute.paritysci.com/app/keys`) or connected `parity` MCP OAuth session.
- `uv` installed.
- A campaign YAML config (template: `configs/tfr1_smoke.yaml`).

## 5-Stage Canonical Layer 2 Loop

### Stage 1 — Backbone Generation (`rfdiffusion`)
Generate de-novo backbones (full `N,CA,C,O` atoms). Save the returned `parity://jobs/<job_id>/<name>.pdb` URIs from `artifacts[]`.

```json
{
  "model": "rfdiffusion",
  "input": { "contig": "70-70" },
  "model_options": { "num_designs": 2, "diffuser_T": 25, "ckpt": "auto", "seed": 42 }
}
```

### Stage 2 — Inverse Folding Batch (`ligandmpnn`)
Chain Stage 1 backbones via `{ "uri": "parity://jobs/..." }` — never inline PDB text.

```json
{
  "model": "ligandmpnn",
  "defaults": {
    "input": { "mode": "design", "chains_to_design": ["A"], "num_designs": 2 },
    "model_options": { "model_type": "soluble_mpnn", "temperature": 0.1, "pack_side_chains": false, "seed": 42 }
  },
  "items": [
    { "id": "bb_0", "input": { "structure": { "uri": "parity://jobs/<rfd_job_id>/rfd_design_0.pdb" } } }
  ]
}
```

### Stage 3 — Complex Co-Folding Batch (`boltz-2`)
Put the **shared target chain `A`** in `defaults.input.chains` with `"msa": "managed"`, and **set `"msa": "empty"` on every synthetic de-novo binder chain `B`**. Without `"msa": "empty"`, synthetic sequences inherit `managed`, trigger a ~65s ColabFold `envdb` fallback, and generate unique MSA cache keys that defeat batch-wide MSA reuse!

```json
{
  "model": "boltz-2",
  "max_budget_micro_usd": 1500000,
  "defaults": {
    "input": {
      "chains": [{ "id": "A", "type": "protein", "sequence": "<TARGET_SEQ>", "msa": "managed" }]
    },
    "model_options": { "preset": "standard", "msa_mode": "managed", "output_format": "mmcif" }
  },
  "items": [
    { "id": "cand_0", "input": { "chains": [{ "id": "B", "type": "protein", "sequence": "<BINDER_SEQ>", "msa": "empty" }] } }
  ]
}
```

### Stage 4 — Server-Side Slicing + Novelty & pH-Switch Batches
Pass Stage 3 complex `.cif` URIs with `{ "uri": "parity://jobs/...", "chains": ["B"] }` so Parity extracts the binder chain server-side (zero local PDB slicing):

- **`foldseek`**: `database: "pdb"`, `alignment_type: "tmalign"` — reject any hit in `forbidden_pdb_ids`.
- **`propka3`**: `ph: 7.4`, `reference_ph: 6.0` — record `isoelectric_point`, `folded_charge_at_ph`, `wyman_delta_q`.
- **`pkai`**: `model_variant: "pKAI+"`, `ph: 7.4`, `reference_ph: 6.0` — inspect `his_shifts` and per-residue `delta_fraction_protonated`.

### Stage 5 — Rank & Validate Submission CSV
Run `uv run python scripts/validate_submission.py runs/<run>/ranked_candidates.csv` and confirm exit code `0`.

## Running the Automated Loop

```bash
export PARITY_API_KEY="lgc_..."
uv run python scripts/run_loop.py --config configs/tfr1_smoke.yaml --out-dir runs/tfr1_smoke
```

## Troubleshooting

- **Bare URI strings rejected:** Always wrap URIs as `{ "uri": "parity://..." }`, not bare strings.
- **CA-only backbones in `ligandmpnn`:** Models like `genie3` emit CA-only PDBs; use `rfdiffusion` for full `N,CA,C,O` backbones feeding `ligandmpnn`.
- **Budget clamping on batches:** If a batch exits with `partial_failure` due to `batch_budget_exceeded`, inspect `parity batch status <id> --items` and re-run only pending candidates or raise `max_budget_usd`.
- **Large outputs in `results.jsonl`:** Outputs >64 KB set `output: null` and provide `output_uri` + `artifacts[]`; download full files with `parity batch download`.
