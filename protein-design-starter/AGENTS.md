# Agent Guide (`AGENTS.md`)

Run closed-loop **de-novo protein binder** campaigns on **Parity Compute** using MCP for target recon/estimates/exploration and `parity-cli` (or the bundled `scripts/run_loop.py`) for batch funnels and `parity://` artifact chaining. Keep this file short and authoritative.

## Objective priority

1. **Functional epitope & binding confidence** — co-fold with at least one predictor (`boltz-2`, `protenix-v1`, `chai-1`, `openfold-3`, or `af2-initial-guess`) and gate on interface metrics (`ipsae`, `iptm`, `complex_plddt`).
2. **Conditional / pH-switch physics (when required)** — prove selectivity via dual-pH scoring on the exact submitted sequence (`propka3` Wyman `ΔQ`, `pkai` residue shifts, and histidine count/position). Static folder scores do not detect pH switches.
3. **De-novo structural novelty** — screen every candidate against wwPDB with `foldseek` and reject hits matching target-family or known-binder PDB IDs configured in `configs/*.yaml` (`forbidden_pdb_ids`, e.g., `6WRV`, `3DS18` for TfR1).
4. **Submission hygiene** — export ranked CSV passing `scripts/validate_submission.py`.

## Startup workflow

1. Read your campaign config (e.g., `configs/tfr1_smoke.yaml`).
2. Set `PARITY_API_KEY` (and optional `PARITY_COMPUTE_URL`, defaults to `https://compute.paritysci.com`).
3. Run unit tests: `uv run --extra dev pytest -q`.
4. Run a small smoke campaign first (`max_budget_usd <= 1.50`) before scaling to 100–1,000 item sweeps.

## Invariants (do not violate)

- **Zero local GPUs or model weights.** Execute all folding, backbone design, inverse folding, Foldseek, and pKa scoring via Parity Compute MCP or REST/`parity-cli`. Only lightweight parsing, ranking, and validation run locally.
- **Canonical Layer 2 payloads only.**
  - Structure fields (`structure`, `reference`, `mobile`, `target`, `receptor`, `x0`) take `{ "uri": "parity://..." }` (with optional `"chains"` or `"crop"`). Never inline large PDB/mmCIF strings when chaining jobs.
  - Use server-side chain slicing (`"chains": ["B"]`) to pass just the designed binder chain from a complex `.cif` artifact into `foldseek`, `propka3`, or `pkai`.
  - Never use retired keys (`structure_pdb`, `reference_pdb`, `mobile_pdb`, `structure_inline`).
- **Deduplicate Managed MSA across batches.** Put shared target chains in `defaults.input.chains` with `"msa": "managed"`, and set `"msa": "empty"` on synthetic de-novo binder chains so they skip MMseqs2/`envdb` (~65s saved per candidate) and share one cached target MSA across the entire batch.
- **Budget discipline.** Always estimate cost first (`compute_estimate_job` in MCP) on new configs and pass `max_budget_micro_usd` / `--max-budget` on batches.
- **De-novo novelty gate.** Do not seed from known binders; verify `foldseek` output excludes `forbidden_pdb_ids`.
- **Re-validate exact final sequences.** `submitted == folded == scored`.

## Verification commands

- `uv run --extra dev pytest -q` — offline unit tests (config, payloads, parsers, CSV validator)
- `uv run python scripts/run_loop.py --config configs/tfr1_smoke.yaml --out-dir runs/tfr1_smoke` — full 5-stage loop
- `uv run python scripts/validate_submission.py runs/tfr1_smoke/ranked_candidates.csv` — submission CSV gate

## Submission contract

- CSV with header including at minimum: `name,sequence,molecule_class`
- `molecule_class` ∈ `{protein, nanobody, scfv, fab_kappa, fab_lambda}` (lowercase; de-novo single-chain binders use `protein`)
- Single-chain sequences: 10–250 aa, natural amino acids (`ACDEFGHIKLMNPQRSTVWY`) only
- Unique `name` and unique `sequence`, max 20 rows by default (`--max-rows` configurable)
- No prompt-like text in names or metadata
