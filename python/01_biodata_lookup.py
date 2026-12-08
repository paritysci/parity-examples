#!/usr/bin/env python3
"""
Free Reference Bio-Data Lookups on Parity Compute (No API Key Required).

Fetches:
  1. UniProt metadata & canonical FASTA sequence for human EGFR (P00533)
  2. RCSB PDB structure 1M17 with ligands & auto-computed 3D docking boxes
  3. AlphaFold DB predicted structure & pLDDT confidence bands for P00533

Usage:
  python3 python/01_biodata_lookup.py
"""

import json
import urllib.request

BASE_URL = "https://compute.paritysci.com/api/compute/v1"
HEADERS = {"User-Agent": "parity-examples/1.0", "Accept": "application/json"}


def fetch_json(path: str) -> dict:
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    print("1) UniProt lookup: P00533 (Human EGFR)")
    uniprot = fetch_json("/data/uniprot/P00533")
    print(f"   Protein : {uniprot['protein_name']} ({uniprot['entry_name']})")
    print(f"   Organism: {uniprot['organism']} | Length: {uniprot['length']} aa")
    print(f"   Sequence: {uniprot['canonical_sequence'][:60]}...")
    print(f"   PDB IDs : {len(uniprot.get('pdb_ids', []))} structures linked\n")

    print("2) RCSB PDB lookup: 1M17 (EGFR kinase domain + erlotinib)")
    pdb = fetch_json("/data/pdb/1M17")
    print(f"   Title      : {pdb['title']}")
    print(f"   Method     : {pdb['method']} ({pdb.get('resolution_angstrom')} A)")
    print(f"   Ligands    : {len(pdb.get('ligands', []))}")
    boxes = pdb.get("docking_boxes", [])
    if boxes:
        box = boxes[0]
        print(
            f"   Docking Box: ligand={box['ligand_id']} (chain {box['chain_id']}) "
            f"center=({box['center_x']}, {box['center_y']}, {box['center_z']}) "
            f"size=({box['size_x']}, {box['size_y']}, {box['size_z']})"
        )
    print(f"   mmCIF URL  : {pdb.get('structure_cif_url', '')[:72]}...\n")

    print("3) AlphaFold DB lookup: P00533")
    af = fetch_json("/data/alphafold/P00533")
    print(f"   Entry      : {af['entry_id']} (v{af.get('model_version')})")
    print(f"   Mean pLDDT : {af.get('mean_plddt')}")
    print(f"   pLDDT Bands: {json.dumps(af.get('plddt_bands', {}))}")


if __name__ == "__main__":
    main()
