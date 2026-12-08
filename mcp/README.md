# Parity Unified MCP Setup (`https://mcp.paritysci.com`)

Parity exposes **31 namespaced tools** at a single Streamable HTTP MCP gateway:

```text
https://mcp.paritysci.com
```

- **9 Public Tools (no sign-in required):** `data_lookup_uniprot`, `data_fetch_pdb`, `data_fetch_alphafold`, `compute_list_models`, `compute_get_model`, `compute_estimate_job`, `lab_list_services`, `lab_estimate_experiment`, `lab_get_sample_package`
- **22 OAuth-Scoped Tools (`compute:read`, `compute:run`, `lab:read`, `lab:write`, plus explicit opt-in `lab:approve` and `lab:billing`):** submit GPU jobs, check separate Compute & Lab balances via `get_connection`, prepare wet-lab drafts, review quotes, and query released assay curves & PDFs.

---

## Claude Code (CLI)

```bash
claude mcp add --transport http parity https://mcp.paritysci.com
```

## Cursor

Copy [`cursor-mcp.json`](cursor-mcp.json) into `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "parity": {
      "url": "https://mcp.paritysci.com"
    }
  }
}
```

## VS Code

Copy [`vscode-mcp.json`](vscode-mcp.json) into `.vscode/mcp.json`:

```json
{
  "servers": {
    "parity": {
      "type": "http",
      "url": "https://mcp.paritysci.com"
    }
  }
}
```

## Claude Desktop

In **Settings → Connectors → Add custom connector**, enter:
- **Name:** `Parity`
- **Remote MCP server URL:** `https://mcp.paritysci.com`

Or see [`claude-desktop-config.json`](claude-desktop-config.json) for `mcp-remote` bridge setups.

---

## Example Agent Prompts

### 1. Free Bio-Data + Cost Estimate (No Auth Required)
> Look up human EGFR (`P00533`) using `data_lookup_uniprot` and PDB `1M17` using `data_fetch_pdb`, then estimate the cost of running a Boltz-2 protein-ligand complex prediction with `compute_estimate_job`.

### 2. Full In-Silico → Wet-Lab Closed Loop
> 1. Fetch PDB `1M17` and inspect its chains and ligand docking box.
> 2. Estimate and run a Boltz-2 complex prediction (`compute_submit_job`) and poll until complete (`compute_get_job`).
> 3. Compare wet-lab expression and SPR binding pricing using `lab_list_services` and `lab_estimate_experiment`, then save a validated draft (`lab_save_draft`) for my top candidate sequences.
