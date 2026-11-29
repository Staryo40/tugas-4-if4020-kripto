"""Compare SIMD bill evaluation with equivalent one-by-one CKKS evaluation.

This benchmark intentionally excludes a real network. The local crypto round-trip metric
includes client encryption/serialization, server deserialization/evaluation/serialization,
and client deserialization/decryption. Re-run the final end-to-end benchmark through the
integrated HTTP client and server when Person A/C components are available.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import platform
import statistics
import sys
from pathlib import Path
from time import perf_counter_ns
from typing import Callable

import numpy as np
import Pyfhel as pyfhel_package

from backend.evaluator import evaluate_bill, evaluate_bill_batch
from shared.crypto import CkksEngine
from shared.profiles import load_profile


def nearest_rank(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def measure(
    operation: Callable[[], object], *, warmups: int, runs: int
) -> list[float]:
    for _ in range(warmups):
        operation()
    samples_ms = []
    for _ in range(runs):
        started = perf_counter_ns()
        operation()
        samples_ms.append((perf_counter_ns() - started) / 1_000_000)
    return samples_ms


def summarize(samples_ms: list[float]) -> dict[str, object]:
    return {
        "median_ms": statistics.median(samples_ms),
        "p95_nearest_rank_ms": nearest_rank(samples_ms, 0.95),
        "samples_ms": samples_ms,
    }


def make_inputs(item_count: int) -> tuple[list[float], ...]:
    price_pattern = [12_500.0, 7_000.0, 9_500.0, 15_000.0]
    quantity_pattern = [1.0, 2.0, 3.0, 1.5]
    percent_pattern = [0.0, 0.2, 0.1, 0.05, 0.15, 0.25, 0.3, 0.12]
    fixed_pattern = [0.0, 250.0, 500.0, 100.0, 0.0, 750.0, 300.0, 50.0]
    prices = [price_pattern[index % len(price_pattern)] for index in range(item_count)]
    quantities = [
        quantity_pattern[index % len(quantity_pattern)] for index in range(item_count)
    ]
    percents = [
        percent_pattern[index % len(percent_pattern)] for index in range(item_count)
    ]
    fixed = [fixed_pattern[index % len(fixed_pattern)] for index in range(item_count)]
    return prices, quantities, percents, fixed


def run_benchmark(
    profile_name: str, item_count: int, warmups: int, runs: int
) -> dict[str, object]:
    client = CkksEngine.generate_client(load_profile(profile_name))
    server = CkksEngine.from_public_artifacts(client.export_public_artifacts())
    if item_count > server.slot_count:
        raise ValueError(
            f"batch size {item_count} exceeds {profile_name} capacity {server.slot_count}"
        )
    prices, quantities, percents, fixed = make_inputs(item_count)

    batch_quantity_b64 = client.serialize_ciphertext(client.encrypt(quantities))
    batch_quantity = server.deserialize_ciphertext(batch_quantity_b64)
    sequential_quantity_b64 = [
        client.serialize_ciphertext(client.encrypt(quantity)) for quantity in quantities
    ]
    sequential_quantities = [
        server.deserialize_ciphertext(ciphertext_b64)
        for ciphertext_b64 in sequential_quantity_b64
    ]

    def batch_evaluation():
        return evaluate_bill_batch(
            server,
            batch_quantity,
            unit_prices=prices,
            percent_discounts=percents,
            fixed_discounts=fixed,
        )

    def sequential_evaluation():
        return [
            evaluate_bill(
                server,
                quantity,
                unit_price=price,
                percent_discount=percent,
                fixed_discount=fixed_discount,
            )
            for quantity, price, percent, fixed_discount in zip(
                sequential_quantities, prices, percents, fixed, strict=True
            )
        ]

    def batch_round_trip():
        request_b64 = client.serialize_ciphertext(client.encrypt(quantities))
        request = server.deserialize_ciphertext(request_b64)
        result = evaluate_bill_batch(
            server,
            request,
            unit_prices=prices,
            percent_discounts=percents,
            fixed_discounts=fixed,
        )
        response_b64 = server.serialize_ciphertext(result.bills)
        response = client.deserialize_ciphertext(response_b64)
        return client.decrypt(response)[:item_count]

    def sequential_round_trip():
        outputs = []
        for quantity, price, percent, fixed_discount in zip(
            quantities, prices, percents, fixed, strict=True
        ):
            request_b64 = client.serialize_ciphertext(client.encrypt(quantity))
            request = server.deserialize_ciphertext(request_b64)
            result = evaluate_bill(
                server,
                request,
                unit_price=price,
                percent_discount=percent,
                fixed_discount=fixed_discount,
            )
            response_b64 = server.serialize_ciphertext(result.bill)
            response = client.deserialize_ciphertext(response_b64)
            outputs.append(float(client.decrypt(response)[0]))
        return outputs

    batch_sample = batch_evaluation()
    sequential_sample = sequential_evaluation()
    batch_bill_b64 = server.serialize_ciphertext(batch_sample.bills)
    sequential_bill_b64 = [
        server.serialize_ciphertext(result.bill) for result in sequential_sample
    ]
    decrypted = client.decrypt(client.deserialize_ciphertext(batch_bill_b64))[:item_count]
    expected = np.asarray(prices) * np.asarray(quantities) * (
        1.0 - np.asarray(percents)
    ) - np.asarray(fixed)

    return {
        "environment": {
            "profile": profile_name,
            "python": sys.version,
            "platform": platform.platform(),
            "pyfhel": pyfhel_package.__version__,
            "slot_capacity": server.slot_count,
            "item_count": item_count,
            "warmups": warmups,
            "measured_runs": runs,
            "clock": "time.perf_counter_ns (monotonic)",
            "p95_method": "nearest-rank, rank=ceil(0.95*n), one-based",
        },
        "accuracy": {
            "expected": expected.tolist(),
            "decrypted": decrypted.tolist(),
            "absolute_error": np.abs(decrypted - expected).tolist(),
            "max_absolute_error": float(np.max(np.abs(decrypted - expected))),
        },
        "server_evaluation": {
            "batch": summarize(measure(batch_evaluation, warmups=warmups, runs=runs)),
            "sequential": summarize(
                measure(sequential_evaluation, warmups=warmups, runs=runs)
            ),
        },
        "local_crypto_round_trip": {
            "note": "Includes client crypto and serialization, but not real HTTP/network",
            "batch": summarize(measure(batch_round_trip, warmups=warmups, runs=runs)),
            "sequential": summarize(
                measure(sequential_round_trip, warmups=warmups, runs=runs)
            ),
        },
        "ciphertext_payload_sizes": {
            "batch": {
                "binary_bytes": len(base64.b64decode(batch_quantity_b64))
                + len(base64.b64decode(batch_bill_b64)),
                "base64_bytes": len(batch_quantity_b64.encode("ascii"))
                + len(batch_bill_b64.encode("ascii")),
                "ciphertext_count": 2,
            },
            "sequential": {
                "binary_bytes": sum(
                    len(base64.b64decode(value))
                    for value in sequential_quantity_b64 + sequential_bill_b64
                ),
                "base64_bytes": sum(
                    len(value.encode("ascii"))
                    for value in sequential_quantity_b64 + sequential_bill_b64
                ),
                "ciphertext_count": 2 * item_count,
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["balanced", "deeper"], default="balanced")
    parser.add_argument("--item-count", type=int, choices=[2, 8], default=8)
    parser.add_argument("--warmups", type=int, default=5)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    result = run_benchmark(args.profile, args.item_count, args.warmups, args.runs)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if not args.quiet:
        print(rendered)


if __name__ == "__main__":
    main()
