# FHE Online Store: Encrypted Balances and Transactions with CKKS

<p align="center">
    <a href="https://www.python.org/">
        <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat&logo=python&logoColor=white" alt="Python"/>
    </a>
    <a href="https://flask.palletsprojects.com/">
        <img src="https://img.shields.io/badge/Flask-3.1.3-000000?style=flat&logo=flask&logoColor=white" alt="Flask"/>
    </a>
    <a href="https://pyfhel.readthedocs.io/">
        <img src="https://img.shields.io/badge/Pyfhel-3.5.0-5C2D91?style=flat" alt="Pyfhel"/>
    </a>
    <a href="https://numpy.org/">
        <img src="https://img.shields.io/badge/NumPy-2.5.5-013243?style=flat&logo=numpy&logoColor=white" alt="NumPy"/>
    </a>
    <a href="https://www.sqlite.org/">
        <img src="https://img.shields.io/badge/SQLite-Storage-003B57?style=flat&logo=sqlite&logoColor=white" alt="SQLite"/>
    </a>
    <a href="https://react.dev/">
        <img src="https://img.shields.io/badge/React-18.3.1-61DAFB?style=flat&logo=react&logoColor=black" alt="React"/>
    </a>
    <a href="https://www.typescriptlang.org/">
        <img src="https://img.shields.io/badge/TypeScript-5.6.3-3178C6?style=flat&logo=typescript&logoColor=white" alt="TypeScript"/>
    </a>
    <a href="https://vite.dev/">
        <img src="https://img.shields.io/badge/Vite-5.4.11-646CFF?style=flat&logo=vite&logoColor=white" alt="Vite"/>
    </a>
</p>

<p align="center">
    <img src="public/App.gif" alt="Application interface" width="700"/>
</p>

A simple online store where balances, top-up amounts, purchase quantities and bills stay encrypted from the user's device to the server's database. It uses the Cheon–Kim–Kim–Song (CKKS) homomorphic encryption scheme, so the server computes bills and updates balances directly on ciphertext and never sees the secret key.

The user runs a small local client that generates the keys, encrypts every sensitive input, decrypts every result and serves a web GUI. The store server only receives the CKKS parameters, the public key, the relinearization key and ciphertexts.

<h3>API Documentation: <a href="https://staryo40.github.io/tugas-4-if4020-kripto/api/">FHE Online Store API</a></h3>

---

## Table of Contents

- [Features](#features)
- [Program Structure](#program-structure)
- [Technology and Frameworks](#technology-and-frameworks)
- [Program Requirements](#program-requirements)
- [Installation](#installation)
- [Running the Program](#running-the-program)
- [CKKS Scheme and Parameters](#ckks-scheme-and-parameters)
- [REST API Contract](#rest-api-contract)
- [Key Files and Serialization](#key-files-and-serialization)
- [Database Scheme](#database-scheme)
- [Design Decisions](#design-decisions)
- [Test Results](#test-results)
- [Performance and Accuracy](#performance-and-accuracy)
- [Security Analysis](#security-analysis)
- [Application Screenshots](#application-screenshots)
- [Creators](#creators)
- [Team Roles](#team-roles)

---

## Features

1. **Store services** (all through the web GUI)
   - Activate an account with keys generated on the user's device
   - Check balance, top up, purchase, and view the transaction history
   - Bills computed on ciphertext with percentage, fixed and combined discounts
   - Negative balances detected and flagged by the client after decryption
2. **Keys**
   - Two CKKS parameter profiles, `balanced` and `deeper`
   - Export and import of the parameters, secret key, public key and relinearization key as one zip, so an account can be reopened on another device without new keys
   - Several accounts with different key pairs on the same server
3. **Transparency**
   - Base64 ciphertext preview next to every decrypted value
   - The last JSON request sent to the server, with every ciphertext shortened
4. **Bonus**
   - SIMD endpoint computing several independent bills in the slots of one ciphertext
   - Hosted API documentation (OpenAPI rendered with Redoc)

---

## Program Structure

The repository is split into a trusted client that runs on the user's device and an untrusted server that only holds public keys and ciphertext.

1. `config/profiles/`: the two CKKS parameter profiles
2. `data/`: product catalog with discount rules, and the mapping from string IDs to the numbers stored in encrypted metadata
3. `src/shared/`: CKKS library wrapper, Base64 codec, profile loader and request schemas used by both sides
4. `src/backend/`: the server (REST routes, ciphertext evaluator, key store, SQLite storage, catalog)
5. `src/frontend/client/`: the client logic (key manager, encryption and decryption, server API calls)
6. `src/frontend/gui/`: the React web GUI, served by the local client
7. `tests/`: unit tests and the functional scenarios U01–U10 plus SIMD
8. `benchmarks/`: performance, artifact size, accuracy and SIMD measurements
9. `results/`: raw benchmark data and one JSON record per test scenario
10. `docs/api/`: the OpenAPI specification and its hosted page
11. `public/`: GIF and screenshots used in this README
12. `keys/`, `server_data/`: local client keys and server data, created at run time and gitignored

```bash
.
├── config/profiles/          # balanced.json, deeper.json
├── data/                     # catalog.json, id_mapping.json
├── src/
│   ├── shared/               # crypto.py, profiles.py, schemas.py, base64_codec.py
│   ├── backend/
│   │   ├── main.py           # server entry point
│   │   ├── app.py            # Flask app factory
│   │   ├── routes/           # account.py, money.py
│   │   ├── evaluator/        # bill, top-up and SIMD evaluation on ciphertext
│   │   ├── keystore/         # public artifacts per user
│   │   ├── storage/          # SQLite schema and storage
│   │   └── catalog/          # prices and discount rules
│   └── frontend/
│       ├── main.py           # local client entry point, serves the GUI
│       ├── client/           # keymanager.py, service.py, api_client.py
│       └── gui/              # React + TypeScript (Vite)
├── tests/
│   ├── unit/
│   └── functional/
├── benchmarks/
├── results/
│   ├── raw/
│   └── tests/
├── docs/api/
└── public/
```

---

## Technology and Frameworks

**Cryptography**
- **Pyfhel 3.5.0** – CKKS context and key generation, encoding, encryption, evaluation, serialization, decryption and decoding, on the Microsoft SEAL backend
- **NumPy 2.5.5** – the vectors passed to and read from Pyfhel

**Backend**
- **Python 3.13** – runtime for the server and the local client
- **Flask 3.1.3** – REST API of the store server and the local client service
- **SQLite** (Python standard library) – persistent storage of encrypted balances and history

**Frontend**
- **React 18.3.1** – the web GUI
- **TypeScript 5.6.3** – typed GUI code
- **Vite 5.4.11** – GUI build and development server

**Testing**
- **pytest 9.2.0** – unit and functional tests

**Documentation**
- **OpenAPI 3.0 + Redoc 2.1.5** – the hosted API reference

---

## Program Requirements

- **CPython 3.13.x** – required by `pyproject.toml` (`>=3.13,<3.14`)
- **A C++17 compiler** – Pyfhel 3.5.0 builds a native extension when it is installed
- **uv** (recommended) – creates the virtual environment and installs the Python dependencies
- **Node.js 18 or newer with npm** – only to build the GUI
- **A modern browser** – to open the GUI

---

## Installation

1. Clone the repository.

```bash
git clone https://github.com/Staryo40/tugas-4-if4020-kripto.git
cd tugas-4-if4020-kripto
```

2. Create the virtual environment and install the Python dependencies, including pytest.

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e ".[test]"
```

On Windows the interpreter is `.venv\Scripts\python.exe` instead of `.venv/bin/python`.

3. Build the GUI once. The local client serves the built files from `src/frontend/gui/dist/`.

```bash
cd src/frontend/gui
npm ci
npm run build
cd ../../..
```

---

## Running the Program

### Run Locally

The store server and the local client run as two processes. Start them from the repository root, each in its own terminal.

1. Start the store server.

```bash
.venv/bin/python -m backend.main
```

2. Start the local client.

```bash
.venv/bin/python -m frontend.main
```

3. Open http://127.0.0.1:5001 in a browser.

| Service | URL | Description |
| --- | --- | --- |
| Store server | http://127.0.0.1:5000 | Untrusted. Stores public keys and ciphertext in `server_data/` |
| Local client and GUI | http://127.0.0.1:5001 | Trusted. Holds the secret keys in `keys/` and serves the GUI |

Both processes read their settings from environment variables. `.env.example` lists the server's.

| Variable | Default | Used by |
| --- | --- | --- |
| `SERVER_HOST` | `127.0.0.1` | Server |
| `SERVER_PORT` | `5000` | Server |
| `SERVER_DATA_DIR` | `server_data` | Server |
| `SERVER_URL` | `http://127.0.0.1:5000` | Client |
| `CLIENT_PORT` | `5001` | Client |
| `CLIENT_KEYS_DIR` | `keys` | Client |
| `ID_MAPPING` | `data/id_mapping.json` | Client |

To act as a second device, start another client with its own key folder and port:

```bash
CLIENT_PORT=5002 CLIENT_KEYS_DIR=keys-device2 .venv/bin/python -m frontend.main
```

Press `Ctrl+C` in each terminal to stop. The data stays in `server_data/` and `keys/` for the next run.

### Using the GUI

1. **Create keys.** Enter a user ID, pick a CKKS profile and click **Generate keys**. The key pair is generated on this device. Nothing is sent yet.
2. **Activate.** The page lists what is sent (parameters, public key, relinearization key, a balance of 0 encrypted here) and what stays (the secret key). Click **Activate account**.
3. **Check balance.** The balance panel shows the decrypted value and the raw decrypted number on the left, and the end of the stored ciphertext with its size on the right. **Check balance** reloads it from the server.
4. **Top up.** Enter an amount in rupiah. It is encrypted before it is sent.
5. **Purchase.** Pick a product (name and price), a discount code and a quantity, then click **Buy**. The quantity is encrypted here. The server computes the bill on ciphertext, and the bill and new balance are decrypted here.
6. **History.** The purchases table shows every transaction decrypted from the server's history: product, discount and quantity from the encrypted metadata, the bill, and the stored bill ciphertext.
7. **Inspect the request.** Expand **Last request sent to the server** to see the JSON the client sent, with every ciphertext shortened.
8. **Manage keys.** Click the account button at the top right to switch accounts, create another account, **Export keys** as a zip, or **Import keys** from a zip.

A balance below zero is shown in red with a warning, because the server subtracts every bill without being able to read the balance.

### Running Tests

```bash
.venv/bin/python -m pytest -q
```

This runs 81 tests: unit tests in `tests/unit/` and the functional scenarios in `tests/functional/`. Each functional scenario writes its input, steps, expected result and actual result to `results/tests/<ID>.json`. To run one scenario:

```bash
.venv/bin/python -m pytest -q tests/functional/test_u05_transactions_history.py
```

### Running Benchmarks

```bash
.venv/bin/python benchmarks/store_performance.py
.venv/bin/python benchmarks/simd_comparison.py --profile balanced --item-count 8 --output results/raw/simd_balanced_8.json
.venv/bin/python benchmarks/simd_http.py
```

| Script | Output |
| --- | --- |
| `store_performance.py` | `results/raw/store_performance.json`, `results/raw/store_timings.csv` |
| `simd_comparison.py` | `results/raw/simd_<profile>_<items>.json` |
| `simd_http.py` | `results/raw/simd_http.json` |
| `tests/functional/test_balance_accuracy.py` (pytest) | `results/raw/accuracy_<profile>.csv` |

---

## CKKS Scheme and Parameters

| Parameter | `balanced` | `deeper` |
| --- | --- | --- |
| Polynomial degree $N$ | 8192 | 16384 |
| Slots | 4096 | 8192 |
| Modulus chain (bits) | `[60, 40, 40, 60]` | `[60, 40, 40, 40, 60]` |
| Scale $\Delta$ | $2^{40}$ | $2^{40}$ |
| Multiplications before the chain ends | 2 | 3 |
| Security | 128-bit (Pyfhel/SEAL check) | 128-bit (Pyfhel/SEAL check) |

A purchase computes the bill $t$ and the new balance $s'$ entirely on ciphertext:

$$t = p \cdot q \cdot (1 - d) - k \qquad s' = s - t$$

where $q$ is the encrypted quantity from the client, and the price $p$, the percentage discount $d$ and the fixed discount $k$ come from the server's catalog and are encrypted with the account's public key. This takes two ciphertext × ciphertext multiplications. Each one is followed by `relinearize` and `rescale_to_next`, so the bill ends at modulus level 2. A top-up is one addition $s' = s + a$.

Pyfhel uses the Number Theoretic Transform (NTT) built into Microsoft SEAL. This project does not implement NTT itself.

**Level and scale handling**

- Before an addition or subtraction, the level and scale of both operands are aligned with `align_mod_n_scale`.
- Before a multiplication only the levels are matched, by modulus switching.
- The server encrypts each multiplier at the scale $\Delta \cdot q_i / s$, where $q_i$ is the prime the next rescale removes and $s$ is the other operand's scale. After the rescale, the product lands exactly on $\Delta$. Without this, Pyfhel rounds the slightly-off scale back to $\Delta$ and every bill becomes too large by a fixed ratio (see [Design Decisions](#design-decisions)).
- Pyfhel resets `mod_level` to 0 when it loads a ciphertext. The wrapper recovers the real level by counting how many modulus switches a copy can still take.

The tolerance for decrypted money values is set to Rp 0.25 before testing (`MONEY_ABSOLUTE_TOLERANCE`). Product and discount numbers in the metadata are recovered by rounding, with a tolerance of 0.1.

---

## REST API Contract

All bodies are JSON. Fields ending in `_b64` are Pyfhel binary objects encoded as canonical Base64. The full reference, with types and examples, is in the [hosted API documentation](https://staryo40.github.io/tugas-4-if4020-kripto/api/) (source: `docs/api/openapi.yaml`).

| Service | Method | Endpoint | Input | Output |
| --- | --- | --- | --- | --- |
| Activate | POST | `/api/activate` | `user_id`, `profile_name`, `format_version`, `context_b64`, `public_key_b64`, `relin_key_b64`, `initial_balance_ct_b64` | 201: `user_id`, `status`, `balance_ct_b64` |
| CheckBalance | GET | `/api/balance/<user_id>` | – | `user_id`, `balance_ct_b64` |
| Topup | POST | `/api/topup` | `user_id`, `amount_ct_b64` | `user_id`, `balance_ct_b64` |
| Transact | POST | `/api/transact` | `user_id`, `product_id`, `discount_code` (or null), `quantity_ct_b64`, `metadata_ct_b64` | `transaction_id`, `bill_ct_b64`, `balance_ct_b64` |
| GetTransact | GET | `/api/transactions/<user_id>` | – | `user_id`, `transactions[]` of `transaction_id`, `metadata_ct_b64`, `bill_ct_b64` |
| Catalog | GET | `/api/catalog` | – | `products` (public price per product ID) |
| SIMD bills (bonus) | POST | `/api/simd/bills` | `user_id`, `item_count`, `items[]` of `product_id` and `discount_code`, `quantities_ct_b64` | `item_count`, `bills_ct_b64` |

**Status codes:** 200 on success (201 for Activate); 400 for malformed JSON, missing or extra fields, wrong types, invalid Base64, objects that fail to load, or an unknown product or discount; 404 when the account is not activated; 409 when Activate is called twice for the same user. Errors have the body `{"error": {"message": ..., "status": ...}}`. A rejected request never changes stored data.

### SIMD Batching Bonus

The SIMD endpoint computes independent bills in the slots of one ciphertext. Slot $i$ holds the quantity of `items[i]`. The server encrypts the price vector, the $(1-d)$ vector and the fixed-discount vector, then evaluates the same formula on the whole vector with two ciphertext × ciphertext multiplications. It returns one ciphertext whose slot $i$ is the bill of `items[i]`.

- **Slot order:** slot $i$ matches `items[i]`.
- **Padding:** unused slots are encoded as zero, and the client reads only slots `0` to `item_count − 1`.
- **Capacity:** `item_count` must equal the length of `items`, be at least 1, and be at most 4096 (`balanced`) or 8192 (`deeper`). Anything else returns 400.
- **No side effects:** the balance and history are not changed. Purchases still use `/api/transact`.

```json
{
  "user_id": "alice",
  "item_count": 2,
  "items": [
    {"product_id": "beras-pandan-wangi", "discount_code": "percent-20"},
    {"product_id": "tempe", "discount_code": null}
  ],
  "quantities_ct_b64": "<one ciphertext holding [q0, q1]>"
}
```

```json
{
  "item_count": 2,
  "bills_ct_b64": "<one ciphertext holding [bill0, bill1]>"
}
```

---

## Key Files and Serialization

Every artifact is serialized with Pyfhel's own `to_bytes` methods and declared as format version 1. On the wire it is canonical RFC 4648 Base64 inside JSON.

**Client key folder** (`keys/<user_id>/`, and the same files inside the exported `<user_id>-ckks-keys.zip`)

| File | Content | Sent to server |
| --- | --- | --- |
| `account.json` | User ID, profile name, format version | – |
| `context.bin` | CKKS parameters (no secret key) | Yes, at activation |
| `public.key` | Public key | Yes, at activation |
| `relin.key` | Relinearization key | Yes, at activation |
| `secret.key` | Secret key | **Never** |

**Server key store** (`server_data/keys/<user_id>/`): `context.bin`, `public.key`, `relin.key`, and `manifest.json`, which is written last so a half-written account is never loaded.

**Checks before use**

- The server rebuilds an engine from the context, public key and relinearization key, checks that the context matches the declared profile, and refuses a context that contains a secret key.
- A client import is validated (all files present, same profile, keys load) before anything is written.
- A valid format does not prove that a ciphertext or relinearization key belongs to the same key pair. See U09.

---

## Database Scheme

The server stores everything in one SQLite file, `server_data/store.db`. Only ciphertexts and open identifiers are stored.

```sql
CREATE TABLE accounts (
    user_id TEXT PRIMARY KEY,
    balance_ct_b64 TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE transactions (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL REFERENCES accounts (user_id),
    metadata_ct_b64 TEXT NOT NULL,
    bill_ct_b64 TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX transactions_by_user ON transactions (user_id, sequence);
```

| Column | Content |
| --- | --- |
| `balance_ct_b64` | Encrypted balance |
| `transaction_id` | Random UUID (version 4) |
| `metadata_ct_b64` | Encrypted vector `[product_number, quantity, discount_number]` |
| `bill_ct_b64` | Encrypted bill |
| `sequence` | Insertion order, used to return the history oldest first |

A purchase updates the balance and inserts the history row in one SQLite transaction, so the two never disagree.

---

## Design Decisions

- **The client is a local service, not code in the browser.** Pyfhel is a Python library, so the client runs as a small Flask process on `127.0.0.1` that holds the keys, and the browser only talks to it. The secret key never leaves that process.
- **Product and discount IDs are sent in the clear.** The server needs them to look up the price and discount rule. Their numeric forms are still stored encrypted in the metadata, so the history can be decrypted only by the client.
- **The server encrypts the catalog values itself.** Prices and discount rules are public. The server encrypts them with the account's public key so they can be multiplied with the encrypted quantity.
- **Insufficient balance does not stop a purchase.** The server cannot read the balance. It subtracts the bill, and the client flags a negative balance after decrypting.
- **Exact-scale multipliers.** After a rescale the true scale is $\Delta^2 / q_i$, which is slightly off $\Delta$ because $q_i$ is a prime near $2^{40}$, not $2^{40}$ itself. Pyfhel's alignment then rounds the scale back to $\Delta$ without changing the data, so the value is multiplied by $q_i / 2^{40}$. On `deeper`, whose primes sit further from $2^{40}$, that made an Rp 66,000 bill come out Rp 0.30 too high, above the tolerance. Encrypting each multiplier at the scale that cancels $q_i$ brought the largest error in the accuracy sequences down from 0.091 to below 0.0001.
- **Dependency injection on the server.** The routes take a key store, a catalog and a storage object through interfaces. The unit tests use in-memory mocks and the real server uses files and SQLite, with no change to the route code.
- **One request at a time on the server.** Pyfhel objects are cached per account and are not thread-safe, so the server runs with `threaded=False`.

---

## Test Results

Every scenario is automated in `tests/functional/` and writes its full record (input, steps, expected and actual results, including decrypted values before rounding) to `results/tests/`. All 81 tests pass.

| ID | Scenario | Expected | Actual | Result |
| --- | --- | --- | --- | --- |
| U01 | Activation and initial balance, both profiles | Balance decrypts to 0 | $-9.9 \times 10^{-10}$ (`balanced`), $6.5 \times 10^{-10}$ (`deeper`). The request carries no secret key | Pass |
| U02 | Key and session persistence | After restarting the server and importing the exported keys on a fresh device, the balance (Rp 78,000) and history still decrypt | 77,999.99994. History of 1 with the right product, discount and quantity. Same public key | Pass |
| U03 | Isolation between users | Alice and Bob keep separate balances and histories, and Bob's key cannot read Alice's balance | Alice 33,200.00003, Bob 1,234.5. Bob's key on Alice's ciphertext gives −23,251,199.8 | Pass |
| U04 | Repeated top-up, whole and decimal, both profiles | Six top-ups summing to Rp 116,485.55 | Largest error per step $7.5 \times 10^{-9}$ | Pass |
| U05 | Purchases with percentage, fixed and combined discounts, both profiles | Every bill, the final balance (−Rp 5,650) and the full GetTransact history match | Largest bill error 0.00034. Final balance −5,649.9994 (`deeper`). All 4 history entries match | Pass |
| U06 | Bill above the balance | Rp 82,500 purchase on Rp 5,000 gives −Rp 77,500, flagged by the client | −77,500.0002, flagged negative | Pass |
| U07 | Multiplicative depth limit, both profiles | The chain allows 2 (`balanced`) or 3 (`deeper`) multiplications, then the library refuses | Library raises `ValueError: scale out of bounds` at multiplication 3 and 4. Levels and scales recorded per stage | Pass |
| U08 | Invalid payloads and ciphertexts | 400 without changing data | Malformed JSON, wrong type, invalid Base64 and unloadable binary all return 400. Balance and history unchanged | Pass |
| U09 | Relinearization key from another key pair | Library error or a wrong result | No error. The bill decrypts to −22,117,961.6 instead of 22,000. The correct key gives 22,000.00001 | Pass |
| U10 | Account not activated | 404 for CheckBalance, Topup and Transact | 404 "Account is not activated" for all three | Pass |
| SIMD | 2 and 8 bills in one ciphertext, both profiles | Each slot matches the reference and the same item sent alone | Largest slot error 0.00066. Balance and history unchanged | Pass |

U03 and U09 show that a wrong key usually does not raise an error in CKKS. It produces a meaningless number that only a comparison with the reference reveals. U08 also shows that a ciphertext changed by valid homomorphic operations (encrypted 10 + encrypted 1) still loads and decrypts to 11. Format validation cannot detect tampering.

---

## Performance and Accuracy

**Environment:** AMD Ryzen 7 8845HS (16 logical CPUs), Linux 7.3.3 (Fedora 44), CPython 3.13.18, Pyfhel 3.5.0, NumPy 2.5.5, Flask 3.1.3, Werkzeug 3.1.9.

**Method:** 5 warm-up runs, then 30 measured runs, timed with `time.perf_counter_ns`. P95 is the nearest rank, the value at position $\lceil 0.95n \rceil$ in the sorted data (one-based). Both profiles use the same inputs: a top-up of Rp 25,000 and a purchase of `product-1` × 2 with `both-10-500`. Raw samples are in `results/raw/store_timings.csv`.

### Timings (median / P95, ms)

| Metric | `balanced` | `deeper` |
| --- | ---: | ---: |
| Key generation: parameters (context) | 58.77 / 60.17 | 86.04 / 87.00 |
| Key generation: secret and public key | 1.76 / 1.82 | 4.49 / 5.21 |
| Key generation: relinearization key | 3.82 / 4.16 | 12.96 / 16.00 |
| Client: top-up encode and encrypt | 2.76 / 3.20 | 7.20 / 10.08 |
| Client: top-up decrypt and decode | 0.82 / 0.91 | 2.35 / 3.37 |
| Client: purchase encode and encrypt (quantity + metadata) | 5.43 / 7.04 | 14.04 / 20.89 |
| Client: purchase decrypt and decode (bill + balance) | 0.58 / 0.67 | 2.28 / 3.73 |
| Server: top-up evaluation | 0.07 / 0.08 | 0.17 / 0.29 |
| Server: top-up Add | 0.05 / 0.05 | 0.12 / 0.15 |
| Server: purchase evaluation | 12.42 / 14.23 | 35.34 / 49.15 |
| Server: purchase Mult (both) | 0.47 / 0.49 | 1.35 / 1.49 |
| Server: purchase relinearization (both) | 2.73 / 2.83 | 9.32 / 10.58 |
| Server: purchase rescaling (both) | 0.74 / 0.79 | 2.35 / 2.60 |
| Server: purchase Sub (both) | 0.03 / 0.04 | 0.13 / 0.16 |
| End-to-end top-up (HTTP + SQLite) | 12.34 / 14.31 | 31.24 / 34.47 |
| End-to-end purchase (HTTP + SQLite) | 33.19 / 49.78 | 88.96 / 94.40 |

Pyfhel combines encoding with encryption and decryption with decoding in one call, so those pairs are timed together. Pyfhel also generates the secret and public keys in one call. The server evaluation totals include encrypting the catalog values and aligning operands. The primitive rows only time the native Pyfhel calls.

### Artifact sizes (binary / Base64)

| Artifact | `balanced` | `deeper` |
| --- | ---: | ---: |
| Parameters | 121 B / 164 B | 128 B / 172 B |
| Public key | 454.0 KiB / 605.3 KiB | 1.06 MiB / 1.42 MiB |
| Secret key | 226.9 KiB / 302.6 KiB | 545.2 KiB / 726.9 KiB |
| Relinearization key | 1.33 MiB / 1.77 MiB | 4.27 MiB / 5.69 MiB |
| Fresh ciphertext (amount, quantity, metadata, balance after top-up) | 384.1 KiB / 512.1 KiB | 1.00 MiB / 1.33 MiB |
| Bill and balance after a purchase | 128.1 KiB / 170.8 KiB | 512.1 KiB / 682.8 KiB |

`deeper` doubles $N$ and adds a prime, so its ciphertexts and keys are about 2.4–4× larger and most operations are about 2.5–3.5× slower. In exchange it allows one more multiplication. Ciphertexts get smaller after a purchase because each rescale drops a prime from the modulus.

### Accuracy

Five purchase sequences per profile, each starting from a new account. The decrypted balance is compared with an exact decimal reference after every operation, not only at the end. Per-step values are in `results/raw/accuracy_<profile>.csv`.

| Sequence | Operations | Final balance | Max absolute error `balanced` | Max absolute error `deeper` |
| --- | ---: | ---: | ---: | ---: |
| weekly-shop: top-up, plain purchase, percent discount | 3 | 15,300.00 | $1.6 \times 10^{-6}$ | $1.5 \times 10^{-5}$ |
| fractional: decimal top-up, fractional quantities, fixed discount | 3 | 875.75 | $6.1 \times 10^{-5}$ | $2.0 \times 10^{-5}$ |
| zero-balance: purchase down to 0, top-up, combined discount | 4 | 14,250.00 | $1.4 \times 10^{-5}$ | $5.4 \times 10^{-5}$ |
| overdraft: purchases past 0, then a top-up | 4 | 2,900.00 | $3.5 \times 10^{-6}$ | $4.1 \times 10^{-5}$ |
| repeat-topup: two decimal top-ups, fixed discount, plain purchase | 4 | 750.75 | $8.8 \times 10^{-6}$ | $4.5 \times 10^{-5}$ |

The relative error is at most $7.0 \times 10^{-8}$, and is marked undefined when the reference balance is 0. Every step is far below the Rp 0.25 tolerance.

### SIMD batching

The same bills computed in one batched ciphertext against one at a time, with identical inputs and method (5 warm-ups, 30 runs). End-to-end runs through real HTTP. The one-at-a-time side calls the same endpoint once per item.

| Profile | Items | Server evaluation, batch / one at a time (median ms) | End-to-end over HTTP, batch / one at a time (median ms) | Ciphertext data, batch / one at a time (Base64) | Max error |
| --- | ---: | ---: | ---: | ---: | ---: |
| `balanced` | 2 | 12.72 / 25.26 | 22.5 / 51.6 | 683 KiB / 1.33 MiB | $9.2 \times 10^{-5}$ |
| `balanced` | 8 | 13.87 / 105.88 | 30.7 / 227.8 | 683 KiB / 5.34 MiB | $8.5 \times 10^{-5}$ |
| `deeper` | 2 | 35.03 / 70.69 | 62.0 / 125.8 | 2.00 MiB / 4.00 MiB | $1.5 \times 10^{-4}$ |
| `deeper` | 8 | 34.02 / 277.24 | 62.6 / 503.7 | 2.00 MiB / 16.00 MiB | $2.8 \times 10^{-4}$ |

A batch costs about the same as a single bill, because all slots are processed by the same polynomial operations. With 8 items it is about 7–8× faster end to end and sends 8× less ciphertext data. P95 values are in `results/raw/simd_*.json`.

---

## Security Analysis

### What the server can and cannot read
- **Cannot read:** balances, amounts, quantities, bills and history metadata. They are RLWE ciphertexts, and decrypting them needs the secret key, which never leaves the client. The server only has the public key and the relinearization key, which allow encryption and evaluation but not decryption. The server's engine refuses to decrypt, and activation rejects any context that contains a secret key.
- **Can still observe:**
  - user IDs, product IDs, discount codes and transaction IDs
  - when each request is made, and how many purchases each user makes
  - ciphertext sizes, which reveal the profile and how many operations a value went through
  - the public prices, so a purchase reveals what was bought, though not how many

### Parameters
- **Security level:** both profiles use the 128-bit RLWE security level that SEAL checks for the given $N$ and total modulus size. `balanced` (N = 8192, 200 bits) and `deeper` (N = 16384, 240 bits) are within SEAL's limits of 218 and 438 bits.
- **Trade-off:** a larger $N$ allows a longer modulus chain at the same security level. That means more multiplications, but larger and slower artifacts.
- **Precision:** the scale $2^{40}$ sets precision to about 12 decimal digits around the value. This is plenty for rupiah amounts.
- **Out-of-range parameters** are rejected by Pyfhel when the context is generated.

### Key risks
- **The secret key** sits unencrypted in `keys/<user_id>/secret.key` and in every exported zip. Anyone who copies either can decrypt that account's balance and history. Exports should be stored like passwords, and the folder protected by the operating system.
- **Sending a context that contains the secret key** would give the server everything. The client exports the context and keys separately, and the server refuses a context that holds a secret key.

### Approximation limits
- **Money values:** CKKS is approximate. Every decrypted value carries a small error, here at most about $10^{-4}$, that grows with the number of operations and with the size of the value. The client rounds for display only, and the raw decrypted value is shown next to it.
- **Product and discount IDs** are recovered by rounding the decrypted metadata to the nearest whole number, with a tolerance of 0.1. A value outside that tolerance is marked "uncertain ID" in the history.
- **Sufficient balance cannot be enforced.** The server cannot compare an encrypted balance with an encrypted bill. A comparison would need either decryption or a deep polynomial approximation that this modulus chain cannot afford. So the balance can go negative, and only the client can detect it.

### Confidentiality versus integrity
CKKS provides confidentiality only.
- **The server can tamper:** it can replace a stored ciphertext with an older one, with another encryption under the same public key, or with the result of homomorphic operations (for example, add 1,000,000 to a balance), and the client cannot tell. U08 shows a modified ciphertext loading and decrypting normally.
- **Malformed data is caught:** format validation catches broken objects, but not valid-looking ones.
- **Possible remedy:** integrity would need authentication outside CKKS, for example a MAC or signature computed by the client over each value it expects.

### Replay and rollback
The design does not handle either.
- **Replay:** replaying a captured Topup request adds the amount again.
- **Rollback:** the server could restore an old balance and history, and the client would accept it.
- **What a fix needs:**
  - a unique request ID per call, which the server rejects if it has seen it before
  - a sequence number per account, kept by both sides
  - trusted state stored on the client: the last sequence number, and a hash or MAC of the latest balance ciphertext, so it can detect an older state

---

## Application Screenshots

| No | Page | Screenshot |
| --- | --- | --- |
| 1 | Create keys: user ID and CKKS profile | <img src="public/screenshots/01-create-keys.png" alt="Create keys" width="420"> |
| 2 | Activate: what is sent and what is kept | <img src="public/screenshots/02-activate.png" alt="Activate" width="420"> |
| 3 | Activated account with an encrypted balance of 0 | <img src="public/screenshots/03-activated.png" alt="Activated" width="420"> |
| 4 | Store after a top-up and three purchases, with history | <img src="public/screenshots/04-store.png" alt="Store" width="420"> |
| 5 | Last request JSON: open IDs, Base64 ciphertexts | <img src="public/screenshots/05-request-json.png" alt="Request JSON" width="420"> |
| 6 | Account panel: switch accounts, export and import keys | <img src="public/screenshots/06-accounts.png" alt="Accounts" width="420"> |
| 7 | Second user on `deeper` with a negative balance | <img src="public/screenshots/07-negative-balance.png" alt="Negative balance" width="420"> |
| 8 | Dark theme | <img src="public/screenshots/08-dark.png" alt="Dark theme" width="420"> |

---

## Creators

<table>
    <tr align="left">
        <td><b>NIM</b></td>
        <td><b>Name</b></td>
        <td align="center"><b>GitHub</b></td>
    </tr>
    <tr align="left">
        <td>13523063</td>
        <td>Syahrizal Bani Khairan</td>
        <td align="center">
            <a href="https://github.com/rizalkhairan">
                <img src="https://github.com/rizalkhairan.png" width="48px;" alt=""/>
                <br/><sub><b>@rizalkhairan</b></sub>
            </a>
        </td>
    </tr>
    <tr align="left">
        <td>13523066</td>
        <td>Ghifary Komara Putra</td>
        <td align="center">
            <a href="https://github.com/Sanesasaha">
                <img src="https://github.com/Sanesasaha.png" width="48px;" alt=""/>
                <br/><sub><b>@Sanesasaha</b></sub>
            </a>
        </td>
    </tr>
    <tr align="left">
        <td>13523100</td>
        <td>Aryo Wisanggeni</td>
        <td align="center">
            <a href="https://github.com/Staryo40">
                <img src="https://github.com/Staryo40.png" width="48px;" alt=""/>
                <br/><sub><b>@Staryo40</b></sub>
            </a>
        </td>
    </tr>
</table>

---

## Team Roles

| Contributor | Features |
| --- | --- |
| 13523063 - Syahrizal Bani Khairan | Product catalog and discount rules, U08 and U10, accuracy sequences, store performance benchmark |
| 13523066 - Ghifary Komara Putra | CKKS wrapper and serialization, parameter profiles, ciphertext evaluator, Topup and Transact endpoints, request schemas, SIMD endpoint and local SIMD benchmark, unit tests |
| 13523100 - Aryo Wisanggeni | Local client and key management, React GUI, Activate, CheckBalance and GetTransact endpoints, key store, SQLite storage, catalog endpoint, exact-scale fix, U01–U07 and U09, SIMD client and HTTP benchmark, API documentation |
