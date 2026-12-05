"""Run from the repo root with .venv/bin/python benchmarks/store_performance.py."""

import csv
import json
import logging
import multiprocessing
import os
import platform
import statistics
import sys
from base64 import b64decode
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from Pyfhel import Pyfhel
from werkzeug.serving import make_server

from backend.app import create_app
from backend.catalog import FileCatalog
from backend.evaluator import evaluate_topup, evaluate_transaction
from backend.main import build_dependencies
from frontend.client import ApiClient, ClientService, KeyManager, load_id_mapping, urllib_transport
from shared.crypto import CkksEngine
from shared.profiles import load_profile
from simd_comparison import nearest_rank


ROOT = Path(__file__).resolve().parents[1]
WARMUPS = 5
RUNS = 30
USER = "benchmark"
AMOUNT = 25000
QUANTITY = 2
PRODUCT = "product-1"
DISCOUNT = "both-10-500"


def timed(samples, metric, operation, *args, **kwargs):
    start = perf_counter_ns()
    result = operation(*args, **kwargs)
    elapsed = (perf_counter_ns() - start) / 1_000_000
    samples[metric] = samples.get(metric, 0) + elapsed
    return result


def serve(directory, ready):
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with make_server("127.0.0.1", 0, create_app(build_dependencies(directory))) as server:
        ready.send(server.server_port)
        ready.close()
        server.serve_forever()


@contextmanager
def local_store(directory):
    ctx = multiprocessing.get_context("spawn")
    with_receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=serve, args=(directory, sender))
    process.start()
    sender.close()
    try:
        with with_receiver as ready:
            if not ready.poll(30):
                raise RuntimeError("Timed out starting the benchmark server")
            port = ready.recv()
        yield ApiClient(urllib_transport(f"http://127.0.0.1:{port}"))
    finally:
        process.terminate()
        process.join()


class PrimitiveTimer:
    """Delegate to Pyfhel and sum native arithmetic time per evaluator invocation."""
    operations = {"add", "sub", "multiply", "relinearize", "rescale_to_next"}

    def __init__(self, native, samples, prefix):
        self.native = native
        self.samples = samples
        self.prefix = prefix

    def __getattr__(self, name):
        method = getattr(self.native, name)
        if name not in self.operations:
            return method

        def measured(*args, **kwargs):
            return timed(self.samples, f"{self.prefix}_{name}", method, *args, **kwargs)

        return measured


def measure_keygen(samples, profile):
    native = Pyfhel()
    status = timed(samples, "keygen_context", native.contextGen, scheme="CKKS",
                   n=profile.poly_modulus_degree, scale=profile.scale,
                   qi_sizes=list(profile.qi_sizes), sec=profile.security_bits)
    if not str(status).lower().startswith("success"):
        raise ValueError(status)
    timed(samples, "keygen_secret_and_public", native.keyGen)
    timed(samples, "keygen_relinearization", native.relinKeyGen)


def run_profile(name, directory):
    profile = load_profile(name)
    mapping = load_id_mapping(ROOT / "data/id_mapping.json")
    metadata = [mapping["products"][PRODUCT], QUANTITY, mapping["discount_codes"][DISCOUNT]]
    entry = FileCatalog(ROOT / "data/catalog.json").lookup(PRODUCT, DISCOUNT)
    pricing = dict(unit_price=entry.unit_price, percent_discount=entry.percent_discount,
                   fixed_discount=entry.fixed_discount)
    rows = []
    with local_store(directory / "server") as api:
        keys = KeyManager(directory / "client")
        device = ClientService(keys, api, mapping)
        client = keys.generate(USER, name)
        device.activate(USER)
        public = client.export_public_artifacts()
        server = CkksEngine.from_public_artifacts(public)

        def server_input(value):
            return server.deserialize_ciphertext(client.serialize_ciphertext(client.encrypt(value)))

        balance, amount, quantity = (server_input(value) for value in (AMOUNT, AMOUNT, QUANTITY))
        purchase = evaluate_transaction(server, balance, quantity, **pricing)
        topped_up, _ = evaluate_topup(server, balance, amount)
        artifacts = {
            "parameters": public.context_b64, "public_key": public.public_key_b64,
            "secret_key": client.export_secret_artifacts().secret_key_b64, "relin_key": public.relin_key_b64,
            "topup_amount": server.serialize_ciphertext(amount),
            "purchase_quantity": server.serialize_ciphertext(quantity),
            "purchase_metadata": client.serialize_ciphertext(client.encrypt(metadata)),
            "balance_after_topup": server.serialize_ciphertext(topped_up),
            "bill": server.serialize_ciphertext(purchase.bill),
            "balance_after_purchase": server.serialize_ciphertext(purchase.updated_balance),
        }
        sizes = {label: {"binary_bytes": len(b64decode(data)), "base64_bytes": len(data)}
                 for label, data in artifacts.items()}
        returned = {label: client.deserialize_ciphertext(artifacts[label])
                    for label in ("balance_after_topup", "bill", "balance_after_purchase")}

        for index in range(WARMUPS + RUNS):
            samples = {}
            measure_keygen(samples, profile)
            timed(samples, "client_topup_encrypt", client.encrypt, AMOUNT)
            timed(samples, "client_topup_decrypt", client.decrypt, returned["balance_after_topup"])
            for value in (QUANTITY, metadata):
                timed(samples, "client_purchase_encrypt", client.encrypt, value)
            for label in ("bill", "balance_after_purchase"):
                timed(samples, "client_purchase_decrypt", client.decrypt, returned[label])

            # Uninstrumented evaluator totals include alignment and catalog-value encryption.
            timed(samples, "server_topup", evaluate_topup, server, balance, amount)
            timed(samples, "server_purchase", evaluate_transaction, server, balance, quantity, **pricing)
            # Repeat the same evaluation with only native arithmetic calls timed.
            for label in ("topup", "purchase"):
                native = PrimitiveTimer(server._he, samples, f"server_{label}")
                instrumented = CkksEngine(native, profile)
                if label == "topup":
                    evaluate_topup(instrumented, balance, amount)
                else:
                    evaluate_transaction(instrumented, balance, quantity, **pricing)

            timed(samples, "http_topup", device.topup, USER, AMOUNT)
            timed(samples, "http_purchase", device.transact, USER, PRODUCT, DISCOUNT, QUANTITY)
            if index >= WARMUPS:
                rows.append(samples)
    return rows, sizes


def main():
    cpuinfo = Path("/proc/cpuinfo")
    cpu = platform.processor()
    if cpuinfo.exists():
        cpu = next((line.partition(":")[2].strip() for line in cpuinfo.read_text().splitlines()
                    if line.startswith("model name")), cpu)
    summary = {
        "environment": {"platform": platform.platform(), "machine": platform.machine(), "cpu": cpu,
                        "logical_cpus": os.cpu_count(), "python": sys.version,
                        "libraries": {p: version(p) for p in ("Pyfhel", "numpy", "Flask", "Werkzeug")}},
        "method": {
            "clock": "perf_counter_ns", "time_unit": "ms", "warmups": WARMUPS, "runs": RUNS,
            "p95": "nearest rank, ceil(0.95 * n), one-based",
            "keygen": "Pyfhel generates the secret and public keys together.",
            "client": "Encoding/encryption and decryption/decoding are combined by Pyfhel. Purchase timings sum both fields.",
            "server": "Fixed fresh ciphertexts. Evaluator totals exclude HTTP and storage. Native primitive samples sum all calls per service invocation in a separate pass.",
            "http": "ClientService calls over loopback to a separate Flask process with SQLite. One temporary account per profile, alternating top-up and purchase including warm-ups.",
            "inputs": {"topup": AMOUNT, "product": PRODUCT, "quantity": QUANTITY, "discount": DISCOUNT},
        },
        "profiles": {},
    }
    output = ROOT / "results/raw"
    all_samples = []
    for name in ("balanced", "deeper"):
        with TemporaryDirectory() as directory:
            rows, sizes = run_profile(name, Path(directory))
        all_samples.extend({"profile": name, "run": i, **row} for i, row in enumerate(rows, 1))
        timings = {}
        for metric in rows[0]:
            values = [row[metric] for row in rows]
            timings[metric] = {"median_ms": statistics.median(values), "p95_ms": nearest_rank(values, 0.95)}
        summary["profiles"][name] = {"timings": timings, "artifact_sizes": sizes}
        print(f"Completed {name}", flush=True)
    with (output / "store_timings.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=all_samples[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_samples)
    (output / "store_performance.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
