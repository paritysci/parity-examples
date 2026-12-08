#!/usr/bin/env python3
"""
Estimate, submit, and poll a Boltz-2 protein-ligand complex prediction job
on Parity Compute (https://compute.paritysci.com).

Usage:
  export PARITY_COMPUTE_API_KEY="pc_live_..."
  python3 python/02_boltz2_structure_prediction.py
"""

import json
import os
import sys
import time
import urllib.request

BASE_URL = "https://compute.paritysci.com/api/compute/v1"


def api_request(method: str, path: str, api_key: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "parity-examples/1.0",
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    api_key = os.environ.get("PARITY_COMPUTE_API_KEY", "").strip()
    if not api_key:
        print(
            "Set PARITY_COMPUTE_API_KEY first (create one at https://compute.paritysci.com/app/keys).",
            file=sys.stderr,
        )
        sys.exit(1)

    job_payload = {
        "model_id": "boltz-2",
        "inputs": {
            "entities": [
                {
                    "type": "protein",
                    "id": "A",
                    "sequence": "MQIFVKTLTGKTITLEVEPSDTIENVKAKIQDKEGIPPDQQRLIFAGKQLEDGRTLSDYNIQKESTLHLVLRLRGG",
                },
                {
                    "type": "ligand",
                    "id": "B",
                    "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                },
            ],
            "use_msa": True,
        },
    }

    print("1) Estimating cost for boltz-2...")
    estimate = api_request("POST", "/jobs/estimate", api_key, job_payload)
    print(f"   Estimate: {json.dumps(estimate, indent=2)}\n")

    print("2) Submitting boltz-2 job...")
    job = api_request("POST", "/jobs", api_key, job_payload)
    job_id = job["id"]
    print(f"   Submitted job_id={job_id} status={job['status']}")

    while True:
        time.sleep(5)
        current = api_request("GET", f"/jobs/{job_id}", api_key)
        status = current["status"]
        print(f"   Polling {job_id}: status={status}")
        if status in ("succeeded", "failed", "canceled"):
            print("\nFinal job record:")
            print(json.dumps(current, indent=2))
            break


if __name__ == "__main__":
    main()
