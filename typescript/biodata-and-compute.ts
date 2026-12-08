/**
 * Zero-dependency TypeScript / Node 22+ quickstart for Parity Compute:
 *   1. Free UniProt + RCSB PDB lookups (no API key required)
 *   2. Optional live Boltz-2 cost estimate when PARITY_COMPUTE_API_KEY is set
 *
 * Usage:
 *   npx tsx biodata-and-compute.ts
 */

const BASE_URL = "https://compute.paritysci.com/api/compute/v1";

async function main() {
  const uniprotRes = await fetch(`${BASE_URL}/data/uniprot/P00533`, {
    headers: { Accept: "application/json", "User-Agent": "parity-examples/1.0" },
  });
  if (!uniprotRes.ok) throw new Error(`UniProt lookup failed: ${uniprotRes.status}`);
  const uniprot = (await uniprotRes.json()) as {
    accession: string;
    protein_name: string;
    organism: string;
    length: number;
  };
  console.log(`UniProt ${uniprot.accession}: ${uniprot.protein_name} (${uniprot.organism}, ${uniprot.length} aa)`);

  const pdbRes = await fetch(`${BASE_URL}/data/pdb/1M17`, {
    headers: { Accept: "application/json", "User-Agent": "parity-examples/1.0" },
  });
  if (!pdbRes.ok) throw new Error(`PDB lookup failed: ${pdbRes.status}`);
  const pdb = (await pdbRes.json()) as {
    pdb_id: string;
    title: string;
    resolution_angstrom?: number;
    docking_boxes?: Array<{
      ligand_id?: string;
      chain_id?: string;
      center_x?: number;
      center_y?: number;
      center_z?: number;
      size_x?: number;
      size_y?: number;
      size_z?: number;
    }>;
  };
  console.log(`PDB ${pdb.pdb_id}: ${pdb.title} (${pdb.resolution_angstrom ?? "?"} A)`);
  if (pdb.docking_boxes?.[0]) {
    console.log("Auto-computed docking box:", pdb.docking_boxes[0]);
  }

  const apiKey = process.env.PARITY_COMPUTE_API_KEY?.trim();
  if (!apiKey) {
    console.log("\nTip: set PARITY_COMPUTE_API_KEY to also run a live Boltz-2 cost estimate.");
    return;
  }

  const estRes = await fetch(`${BASE_URL}/jobs/estimate`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({
      model_id: "boltz-2",
      inputs: {
        entities: [
          {
            type: "protein",
            id: "A",
            sequence: "MQIFVKTLTGKTITLEVEPSDTIENVKAKIQDKEGIPPDQQRLIFAGKQLEDGRTLSDYNIQKESTLHLVLRLRGG",
          },
          { type: "ligand", id: "B", smiles: "CC(=O)Oc1ccccc1C(=O)O" },
        ],
        use_msa: true,
      },
    }),
  });
  console.log("\nBoltz-2 estimate:", await estRes.json());
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
