# Parity Examples

**The cloud for computational and physical science.**

Compute and physical lab execution for modern science. Run models, order real experiments, get structured data back. Starting with proteins.

Starter scripts, MCP client configurations, and end-to-end workflows for **[Parity](https://www.paritysci.com)**:

- **[Parity Compute](https://compute.paritysci.com)** — Pay-as-you-go REST API & Workbench for **55 verified scientific AI models** (Boltz-2, Chai-1, Protenix, AlphaFold2, RFdiffusion, ProteinMPNN, DiffDock, AutoDock Vina, Evo 2, MatterGen, and more) with Managed MSA and free reference databases (UniProt, RCSB PDB, AlphaFold DB).
- **[Parity Lab](https://lab.paritysci.com)** — Managed wet-lab protein assays (`binding`, `protein-production`, `developability`, `enzyme-performance`) with standardized PDF reports, 4-table CSV exports, and BLI sensorgrams / nanoDSF curves.
- **[Parity MCP](https://mcp.paritysci.com)** — Single-URL Streamable HTTP MCP gateway (`https://mcp.paritysci.com`) exposing **36 namespaced tools** across Reference Data, Compute (including homogeneous batch tools), and Lab under one OAuth 2.1 + PKCE connection.

---

## Quick Start

### 1. Connect Claude, Cursor, or VS Code via MCP (Zero Code)

Point any MCP client to **`https://mcp.paritysci.com`** (no `/mcp` suffix). Nine public reference data, model catalog, and cost estimation tools work without sign-in; OAuth unlocks Compute execution and Lab order/results tools.

- [MCP setup configs & sample closed-loop prompts →](mcp/README.md)

### 2. Free Reference Data Lookup (No API Key Required)

```bash
python3 python/01_biodata_lookup.py
```

Fetches EGFR (`P00533`) from UniProt, experimental structure `1M17` (with auto-computed 3D ligand docking boxes) from RCSB PDB, and AlphaFold DB confidence bands via `https://compute.paritysci.com/api/compute/v1/data/*`.

### 3. Run Boltz-2 Co-Folding via REST API (Python)

Create an API key at [compute.paritysci.com/app/keys](https://compute.paritysci.com/app/keys), then:

```bash
export PARITY_COMPUTE_API_KEY="pc_live_..."
python3 python/02_boltz2_structure_prediction.py
```

### 4. End-to-End Closed Loop: Binder Design → Wet-Lab Assay CSV

```bash
export PARITY_COMPUTE_API_KEY="pc_live_..."
python3 python/03_binder_design_to_wetlab.py
```

Demonstrates a complete workflow: fetch target structure → design backbones (`rfdiffusion`) → inverse-fold sequences (`proteinmpnn`) → co-fold & score (`boltz-2`) → export a Parity Lab sample CSV ready for [Protein Production](https://lab.paritysci.com/services/protein-production) and [Binding & Kinetics](https://lab.paritysci.com/services/binding).

### 5. Closed-Loop Agent Starter Kit (`protein-design-starter/`)

```bash
cd protein-design-starter
export PARITY_API_KEY="lgc_..."
uv run python scripts/run_loop.py --config configs/tfr1_smoke.yaml --out-dir runs/tfr1_smoke
```

Drop-in `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, and 5-stage TfR1 binder campaign (`rfdiffusion` → `ligandmpnn` batch → `boltz-2` batch with shared target chain & `msa: "empty"` on synthetic binders → `foldseek`/`propka3`/`pkai` batches with server-side `chains: ["B"]` slicing → validated submission CSV) powered by `parity-cli`.

### 6. TypeScript / Node 22+ Quickstart

```bash
cd typescript
npx tsx biodata-and-compute.ts
```

---

## Repository Layout

| Path | Description |
| :--- | :--- |
| [`mcp/`](mcp/) | Copy-paste MCP configs for Claude Desktop, Claude Code, Cursor, and VS Code + closed-loop agent prompts |
| [`python/01_biodata_lookup.py`](python/01_biodata_lookup.py) | Free UniProt, RCSB PDB (3D docking boxes), and AlphaFold DB lookups (zero API key) |
| [`python/02_boltz2_structure_prediction.py`](python/02_boltz2_structure_prediction.py) | Cost estimation, job submission, polling, and artifact download for Boltz-2 |
| [`python/03_binder_design_to_wetlab.py`](python/03_binder_design_to_wetlab.py) | Computational binder design pipeline outputting a Parity Lab wet-lab import CSV |
| [`protein-design-starter/`](protein-design-starter/) | Clean-room Layer 1 starter kit (`AGENTS.md`, `CLAUDE.md`, `SKILL.md`) and 5-stage closed-loop TfR1 binder pipeline using `parity://` chaining, server-side slicing, and per-chain Managed MSA dedup |
| [`typescript/biodata-and-compute.ts`](typescript/biodata-and-compute.ts) | Zero-dependency `fetch` example for Reference Data + Compute REST API |

---

## Documentation & Links

- **Website:** [https://www.paritysci.com](https://www.paritysci.com)
- **Model Catalog (55 Models):** [https://compute.paritysci.com/models](https://compute.paritysci.com/models)
- **Technical Guides:** [https://compute.paritysci.com/docs/guides](https://compute.paritysci.com/docs/guides)
- **Wet-Lab Assays & Deliverables:** [https://lab.paritysci.com/pricing](https://lab.paritysci.com/pricing) · [https://lab.paritysci.com/deliverables](https://lab.paritysci.com/deliverables)
- **Solutions:** [Antibody Discovery](https://www.paritysci.com/solutions/antibody-discovery) · [Enzyme Engineering](https://www.paritysci.com/solutions/enzyme-engineering) · [AI Agents for Science](https://www.paritysci.com/solutions/ai-agents-for-science)
- **Trust & Security:** [https://www.paritysci.com/security](https://www.paritysci.com/security)

## License

MIT — see [LICENSE](LICENSE).
