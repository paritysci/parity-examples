# Parity Protein Design Starter

Drop-in starter repo and agent skill (`CLAUDE.md`, `AGENTS.md`, `SKILL.md`) for running closed-loop **de-novo protein binder campaigns** on **[Parity Compute](https://compute.paritysci.com)** using canonical Layer 2 features:

- **`parity://` artifact chaining** (zero inline PDB/mmCIF shuffling between stages)
- **Server-side chain slicing** (`{ "uri": "parity://jobs/...", "chains": ["B"] }`)
- **Per-chain Managed MSA deduplication** (`defaults.input.chains` shared across batch items)
- **Homogeneous batch funnels** (`rfdiffusion` → `ligandmpnn` → `boltz-2` → `foldseek` / `propka3` / `pkai`)
- **Strict budget guardrails & deterministic submission validation**

> Install [`parity-cli`](https://pypi.org/project/parity-cli/) automatically via `uv run` — no monorepo dependencies or local GPUs required.

## Quickstart

```bash
cp .env.example .env
export PARITY_API_KEY="lgc_..."
# Optional (defaults to https://compute.paritysci.com):
# export PARITY_COMPUTE_URL="https://compute.paritysci.com"

# 1. Offline unit tests
uv run --extra dev pytest -q

# 2. Run the miniature TfR1 5-stage closed loop
uv run python scripts/run_loop.py \
  --config configs/tfr1_smoke.yaml \
  --out-dir runs/tfr1_smoke

# 3. Validate exported submission CSV
uv run python scripts/validate_submission.py runs/tfr1_smoke/ranked_candidates.csv
```

## Layout

| Path | Purpose |
| :--- | :--- |
| `AGENTS.md` | Agent working contract, invariants, and submission rules |
| `CLAUDE.md` | When to use Parity MCP vs `parity-compute-cli` |
| `SKILL.md` | Reusable `parity-protein-design-loop` agent skill |
| `configs/tfr1_smoke.yaml` | Human TfR1 apical-domain smoke campaign config |
| `src/parity_binder_loop/` | 5-stage campaign runner, YAML loader, and CSV validator |
| `scripts/run_loop.py` | End-to-end runner CLI |
| `scripts/validate_submission.py` | Standalone submission CSV validator |
| `tests/test_loop.py` | Offline unit tests |
