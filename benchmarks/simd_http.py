"""Run from the repo root with .venv/bin/python benchmarks/simd_http.py.

End-to-end SIMD comparison over real HTTP: one batched request against one request per item.
"""

import json
import statistics
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from frontend.client import ClientService, KeyManager, load_id_mapping
from simd_comparison import nearest_rank
from store_performance import local_store


ROOT = Path(__file__).resolve().parents[1]
WARMUPS = 5
RUNS = 30
USER = "simd-benchmark"
ITEMS = [
    {"product_id": "beras-pandan-wangi", "discount_code": "percent-20", "quantity": 1},
    {"product_id": "tempe", "discount_code": "fixed-250", "quantity": 3},
    {"product_id": "kopi-gayo", "discount_code": "both-10-500", "quantity": 2},
    {"product_id": "product-2", "discount_code": None, "quantity": 1.5},
    {"product_id": "telur-ayam", "discount_code": "percent-20", "quantity": 2},
    {"product_id": "bayam-hijau", "discount_code": None, "quantity": 4},
    {"product_id": "botol-minum", "discount_code": "both-10-500", "quantity": 1},
    {"product_id": "kertas-a4", "discount_code": "fixed-250", "quantity": 0.5},
]


def reference_bill(catalog, item):
    subtotal = catalog["products"][item["product_id"]] * Decimal(str(item["quantity"]))
    if item["discount_code"] is None:
        return subtotal
    rule = catalog["discounts"][item["discount_code"]]
    return subtotal * (1 - rule["percent_discount"]) - rule["fixed_discount"]


def measure(operation):
    samples = []
    for index in range(WARMUPS + RUNS):
        start = perf_counter_ns()
        operation()
        if index >= WARMUPS:
            samples.append((perf_counter_ns() - start) / 1_000_000)
    return {"median_ms": statistics.median(samples), "p95_ms": nearest_rank(samples, 0.95),
            "samples_ms": samples}


def run_profile(name, directory, catalog):
    results = {}
    with local_store(directory / "server") as api:
        device = ClientService(KeyManager(directory / "client"), api,
                               load_id_mapping(ROOT / "data/id_mapping.json"))
        device.generate_keys(USER, name)
        device.activate(USER)
        for count in (2, 8):
            items = ITEMS[:count]
            batch = device.simd_bills(USER, items)
            singles = [device.simd_bills(USER, [item]) for item in items]
            references = [float(reference_bill(catalog, item)) for item in items]
            results[str(count)] = {
                "batch": {
                    "end_to_end": measure(lambda: device.simd_bills(USER, items)),
                    "requests": 1,
                    "ciphertext_base64_bytes": batch["quantities_ciphertext"]["base64_chars"]
                    + batch["bills_ciphertext"]["base64_chars"],
                },
                "sequential": {
                    "end_to_end": measure(lambda: [device.simd_bills(USER, [item]) for item in items]),
                    "requests": count,
                    "ciphertext_base64_bytes": sum(
                        single["quantities_ciphertext"]["base64_chars"]
                        + single["bills_ciphertext"]["base64_chars"] for single in singles),
                },
                "accuracy": {
                    "reference": references,
                    "batch": batch["bills"],
                    "sequential": [single["bills"][0] for single in singles],
                    "max_batch_error": max(abs(b - r) for b, r in zip(batch["bills"], references)),
                },
            }
            print(f"{name} x{count}: batch {results[str(count)]['batch']['end_to_end']['median_ms']:.1f} ms, "
                  f"sequential {results[str(count)]['sequential']['end_to_end']['median_ms']:.1f} ms",
                  flush=True)
    return results


def main():
    catalog = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"),
                         parse_float=Decimal, parse_int=Decimal)
    summary = {
        "method": {
            "clock": "perf_counter_ns", "warmups": WARMUPS, "runs": RUNS,
            "p95": "nearest rank, ceil(0.95 * n), one-based",
            "end_to_end": "ClientService over loopback HTTP to a separate Flask process: "
                          "encrypt, request, server evaluation, response, decrypt",
            "sequential": "the same endpoint called once per item with item_count 1",
            "items": ITEMS,
        },
        "profiles": {},
    }
    for name in ("balanced", "deeper"):
        with TemporaryDirectory() as directory:
            summary["profiles"][name] = run_profile(name, Path(directory), catalog)
    (ROOT / "results/raw/simd_http.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
