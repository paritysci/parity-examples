# CLAUDE.md

**Read `AGENTS.md` first** for campaign invariants, scoring priorities, and the submission CSV contract.

## MCP vs CLI split

Use **both** Parity interfaces for what each does best:

- **Parity MCP (`https://mcp.paritysci.com`, OAuth 2.1)** — interactive recon and small decisions:
  - Target/structure discovery: `data_lookup_uniprot`, `data_fetch_pdb`, `data_fetch_alphafold`
  - Model & schema inspection: `compute_list_models`, `compute_get_model`
  - Zero-spend validation & cost checks: `compute_estimate_job`
  - Exploratory single jobs & balance checks: `compute_submit_job`, `compute_get_job`, `compute_get_usage`
  - Small/medium batches: `compute_submit_batch`, `compute_get_batch`, `compute_cancel_batch`
- **`parity-cli` / `scripts/run_loop.py` (`PARITY_API_KEY`)** — reproducible scripts & sweeps:
  - Local file uploads: `parity upload target.pdb` → `parity://uploads/...`
  - Large homogeneous batches (10–1,000 items) with `--defaults`, `--max-budget`, `--wait`, and 8-way async R2 downloads (`--out-dir`)
  - Deterministic ranking, CSV export, and validation

## Working rules

- Never download model weights, create CUDA conda envs, or run local GPU jobs.
- Always pass `--max-budget` (or `max_budget_micro_usd`) on batch submissions.
- Put shared target chains in `defaults.input.chains` so Managed MSA is computed once per target.
- Chain Stage 1 → 2 → 3 → 4 using `{ "uri": "parity://jobs/<job_id>/<name>", "chains": [...] }` — never copy large PDB/mmCIF text into prompts or JSON inputs.
- Keep raw sequences and structure files in `runs/`, not pasted inline in chat.
- Record every campaign's job/batch IDs, timings, spend, and friction notes in `runs/<run>/campaign_summary.json`.
