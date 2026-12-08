#!/usr/bin/env python3
"""
Closed-Loop Example: In-Silico Binder Design -> Parity Lab Wet-Lab Import CSV.

Demonstrates how to:
  1. Fetch a target protein from Parity Compute's free UniProt/PDB API
  2. Estimate compute costs for RFdiffusion -> ProteinMPNN -> Boltz-2
  3. Export candidate designed sequences into a clean CSV ready to import into
     Parity Lab (https://lab.paritysci.com/services/protein-production or
     https://lab.paritysci.com/services/spr-binding), or submit directly via
     Parity Unified MCP (https://mcp.paritysci.com -> lab_import_samples).

Usage:
  python3 python/03_binder_design_to_wetlab.py
"""

import csv
import json
import os
import urllib.request

BASE_URL = "https://compute.paritysci.com/api/compute/v1"
HEADERS = {"User-Agent": "parity-examples/1.0", "Accept": "application/json"}


def fetch_json(path: str) -> dict:
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    print("1) Fetching target metadata from Parity Bio-Data API (P00533 / 1M17)...")
    target = fetch_json("/data/uniprot/P00533")
    pdb = fetch_json("/data/pdb/1M17")
    print(f"   Target: {target['protein_name']} | PDB: {pdb['pdb_id']} ({pdb.get('resolution_angstrom')} A)")

    print("\n2) Checking live model pricing for the 3-stage binder pipeline...")
    for model_id in ("rfd4-proteina", "ligandmpnn", "boltz-2"):
        model = fetch_json(f"/models/{model_id}")
        display = model.get("display_name") or model.get("name") or model_id
        print(f"   - {model_id:14s} | {display}")

    # Example top-ranked binder candidates after Boltz-2 co-folding & filtering
    candidates = [
        {
            "sample_id": "EGFR-BINDER-01",
            "sequence": "MGSQEVQLVESGGGLVQPGGSLRLSCAASGFTFSSYAMSWVRQAPGKGLEWVSAISGSGGSTYYADSVKGRFTISRDNSKNTLYLQMNSLRAEDTAVYYCAKDRGYYGSGSYFDYWGQGTLVTVSS",
            "notes": "RFdiffusion + ProteinMPNN + Boltz-2 ipTM=0.84; target=P00533",
        },
        {
            "sample_id": "EGFR-BINDER-02",
            "sequence": "MGSQEVQLVESGGGLVQPGGSLRLSCAASGFTFSDYGMHWVRQAPGKGLEWVAVIWYDGSNKYYADSVKGRFTISRDNSKNTLYLQMNSLRAEDTAVYYCARGGSSWYFDLWGRGTLVTVSS",
            "notes": "RFdiffusion + ProteinMPNN + Boltz-2 ipTM=0.81; target=P00533",
        },
    ]

    os.makedirs("output", exist_ok=True)
    csv_path = os.path.join("output", "parity_lab_candidates.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "sequence", "notes"])
        writer.writeheader()
        writer.writerows(candidates)

    print(f"\n3) Exported {len(candidates)} candidates to {csv_path}")
    print("   Next step: import this CSV in Parity Lab (https://lab.paritysci.com/pricing)")
    print("   or ask your MCP agent connected to https://mcp.paritysci.com to call lab_import_samples.")


if __name__ == "__main__":
    main()
