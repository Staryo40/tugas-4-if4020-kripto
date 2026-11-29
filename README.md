# FHE Online Store: Encrypted Balances and Transactions with CKKS

<!-- TODO: append " | <group code>" to the title if the course assigns one -->

<p align="center">
    <!-- TODO: one badge per major tech once the stack is chosen, e.g.
    <a href="{official-site}">
        <img src="https://img.shields.io/badge/{Label}-{version}-{hex}?style=flat&logo={logo}&logoColor=white" alt="{Label}"/>
    </a>
    -->
</p>

<p align="center">
    <img src="public/App.gif" alt="Application interface" width="700"/>
</p>

A simple online store where balances, top-up amounts, purchase quantities and bills stay encrypted from the user's device to the server's database. It uses the Cheon–Kim–Kim–Song (CKKS) homomorphic encryption scheme, so the server computes bills and updates balances directly on ciphertext and never sees the secret key.

<!-- TODO (bonus): <h3>API Documentation: <a href="{url}">{name}</a></h3> -->

---

## Table of Contents

- [Features](#features)
- [Program Structure](#program-structure)
- [Technology and Frameworks](#technology-and-frameworks)
- [Program Requirements](#program-requirements)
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

- Account activation with keys generated on the user's device
- Check balance, top up, purchase, and view transaction history
- Bills computed on ciphertext with percentage and fixed discounts
- SIMD bonus endpoint computing 2 or more independent bills in one CKKS ciphertext
- Key and parameter export and import, so an account can be reopened without new keys
- Base64 ciphertext preview next to each decrypted value
- Two CKKS parameter profiles for benchmarking

---

## Program Structure

The repository is split into a trusted client that runs on the user's device and an untrusted server that only holds public keys and ciphertext.

1. `config/profiles/`: CKKS parameter profiles, kept separate from app logic
2. `data/`: product catalog, discount rules, and ID mapping
3. `src/shared/`: CKKS library wrapper, serialization, and API schemas used by both sides
4. `src/backend/`: the server (REST endpoints, ciphertext evaluator, key store, storage, validation, catalog)
5. `src/frontend/`: the client (key management, encryption and decryption) and the web GUI
6. `tests/`: functional tests U01–U10, reference model, and fixtures
7. `benchmarks/`: performance, artifact size, and accuracy measurements
8. `results/`: raw data, test outputs, and figures
9. `docs/`: API documentation, diagrams, and the report
10. `keys/`: local key storage for the client (gitignored)

```bash
.
├── config/profiles/
├── data/
├── src/
│   ├── shared/
│   ├── backend/
│   │   ├── routes/
│   │   ├── evaluator/
│   │   ├── keystore/
│   │   ├── storage/
│   │   ├── validation/
│   │   └── catalog/
│   └── frontend/
│       ├── client/
│       └── gui/
├── tests/
│   ├── reference/
│   ├── functional/
│   └── fixtures/
├── benchmarks/
├── results/
│   ├── raw/
│   ├── tests/
│   └── figures/
├── docs/
│   ├── api/
│   ├── diagrams/
│   └── report/
└── keys/
```

---

## Technology and Frameworks

**Frontend**
- **Pending Person A integration** – the client/GUI implementation is not part of the current Person B slice.

**Backend**
- **Python 3.13** – application runtime.
- **Flask 3.1.3** – REST API server and route blueprints.

**Cryptography**
- **Pyfhel 3.5.0** – CKKS context/key generation, encoding, encryption, evaluation,
  serialization, decryption and decoding. Documentation: https://pyfhel.readthedocs.io/en/latest/
- **NumPy 2.5.5** – finite floating-point vector inputs for Pyfhel.

**Database**
- **Pending Person C integration** – route tests currently use the explicitly marked in-memory mock.

---

## Program Requirements

- **CPython 3.13.x** – the verified runtime; `.python-version` records this choice.
- **C++17 compiler** – Pyfhel 3.5.0 builds a native extension on installation.
- **uv** (recommended) – creates the isolated environment and installs dependencies.

The previous Anaconda-based Python 3.11 environment on the development machine could
build Pyfhel but crashed natively inside `contextGen`. A clean CPython 3.13 environment
was verified successfully and is therefore the supported development environment.

---

## Running the Program

### Run Locally

Create and populate a clean environment on Windows:

```powershell
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[test]"
```

The Flask application is an application factory in `backend.app`. It intentionally
requires injected keystore, catalog and storage implementations. Until Person A and C
merge those components, unit tests wire the factory to mocks in
`backend.routes.mocks`; there is no misleading standalone production command yet.

### Using the GUI

<!-- TODO: activation, key export/import, check balance, top up, purchase, history -->

### Running Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

The Person B unit slice currently contains 41 tests. Full U01-U10 execution and the
mandatory real-HTTP end-to-end benchmark remain integration work.

---

## CKKS Scheme and Parameters

| Parameter | Profile 1 | Profile 2 |
| --- | --- | --- |
| Name | `balanced` | `deeper` |
| Polynomial degree (N) | 8192 | 16384 |
| Modulus chain | `[60, 40, 40, 60]` | `[60, 40, 40, 40, 60]` |
| Scaling factor (Δ) | `2^40` | `2^40` |
| Security level | 128-bit library check | 128-bit library check |

Each ciphertext-ciphertext multiplication is followed explicitly by
`relinearize` and `rescale_to_next`. Before addition, subtraction, or multiplication,
`align_mod_n_scale` aligns copies of both operands. Unit traces verify that the mandatory
bill calculation advances from modulus level 0 to 1 and then 2, while relinearization
returns ciphertext size to 2.

Pyfhel uses the Microsoft SEAL backend's built-in Number Theoretic Transform (NTT)
implementation; this project does not implement or replace NTT.

The currently declared absolute tolerance for decrypted monetary assertions is `0.25`.
In the verified reference transaction, observed absolute bill error was approximately
`0.0182` for `balanced` and `0.1040` for `deeper`. Raw benchmark and accuracy-sequence
results still need to be collected by Person C.

---

## REST API Contract

| Service | Method | Endpoint | Input | Output |
| --- | --- | --- | --- | --- |
| Activate | POST | Pending Person A path | `user_id`, `profile_name`, format version, public context, `pk`, `rk`, encrypted zero balance | `user_id`, status |
| CheckBalance | GET | Pending Person A | User ID | Encrypted balance |
| Topup | POST | `/api/topup` | `user_id`, `amount_ct_b64` | `user_id`, `balance_ct_b64` |
| Transact | POST | `/api/transact` | `user_id`, open product/discount IDs, `quantity_ct_b64`, `metadata_ct_b64` | `transaction_id`, `bill_ct_b64`, `balance_ct_b64` |
| GetTransact | GET | Pending Person A | User ID | Encrypted history |
| SIMD bills (bonus) | POST | `/api/simd/bills` | `user_id`, `item_count`, ordered `items`, one `quantities_ct_b64` | `item_count`, one `bills_ct_b64` |

Successful Person B endpoints return 200. Malformed JSON, fields, Base64, ciphertexts,
or catalog selections return 400. Inactive accounts consistently return 404. Request
validation and homomorphic evaluation finish before mock storage is mutated.

### SIMD Batching Bonus

The SIMD endpoint computes independent bills in slots of one CKKS ciphertext. It does
not update the balance or append transaction history. Required purchases still use
`/api/transact`.

Request example:

```json
{
  "user_id": "user-1",
  "item_count": 2,
  "items": [
    {"product_id": "product-1", "discount_code": null},
    {"product_id": "product-2", "discount_code": "percent-20"}
  ],
  "quantities_ct_b64": "<one ciphertext containing [q0, q1]>"
}
```

Response example:

```json
{
  "item_count": 2,
  "bills_ct_b64": "<one ciphertext containing [bill0, bill1]>"
}
```

Slot `i` corresponds to `items[i]` and encrypted quantity `q[i]`. Pyfhel encodes
unused slots as zero; the client reads only slots `0` through `item_count - 1` and
ignores the remainder. `item_count` must equal the number of `items`, must be positive,
and must not exceed the active profile capacity: 4096 slots for `balanced` or 8192 for
`deeper`. Oversized or malformed batches return HTTP 400. Every item in a batch uses
the same account context, public key and relinearization key.

Unit tests cover 2 and 8 bills with different discount modes, compare every decrypted
slot with plaintext references and separate encrypted evaluations, check zero padding,
and verify that the endpoint sends and returns one ciphertext rather than an array.
The final real-HTTP end-to-end comparison remains pending until the real client,
catalog and storage integrations are available. Local evaluation, crypto round-trip and
artifact-size comparisons are available now.

The local comparison harness uses five warm-ups, thirty measured runs,
`time.perf_counter_ns`, and nearest-rank P95:

```powershell
.venv\Scripts\python.exe benchmarks\simd_comparison.py `
  --profile balanced --item-count 8 --warmups 5 --runs 30 `
  --output results\raw\simd_balanced_8.json
```

Raw results are committed for 2 and 8 items under both profiles. Local medians from the
current machine are:

| Profile | Items | Batch eval median/P95 | Sequential eval median/P95 | Batch local round-trip median/P95 | Sequential local round-trip median/P95 | Batch Base64 | Sequential Base64 | Max absolute error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| balanced | 2 | 14.78 / 17.30 ms | 25.94 / 28.86 ms | 21.11 / 23.63 ms | 42.22 / 44.92 ms | 699356 B | 1398712 B | 0.01006 |
| balanced | 8 | 13.69 / 15.06 ms | 107.64 / 114.86 ms | 21.02 / 42.43 ms | 167.25 / 177.40 ms | 699356 B | 5594848 B | 0.02066 |
| deeper | 2 | 36.21 / 40.36 ms | 70.78 / 77.14 ms | 61.76 / 68.62 ms | 122.63 / 130.48 ms | 2097456 B | 4194912 B | 0.05774 |
| deeper | 8 | 36.63 / 43.91 ms | 284.08 / 299.62 ms | 61.22 / 64.80 ms | 495.18 / 516.49 ms | 2097456 B | 16779648 B | 0.11846 |

“Local round-trip” includes client encryption/decryption, serialization, and server
evaluation but deliberately excludes a real HTTP/network hop. Do not present it as the
final end-to-end result; rerun through the integrated processes for that measurement.

---

## Key Files and Serialization

| Artifact | File | Sent to server |
| --- | --- | --- |
| Parameters/context | Pyfhel 3.5.0 binary, Base64 in JSON | Yes |
| Secret key | Pyfhel 3.5.0 binary, local client export only | No |
| Public key | Pyfhel 3.5.0 binary, Base64 in JSON | Yes |
| Relinearization key | Pyfhel 3.5.0 binary, Base64 in JSON | Yes |
| Ciphertext | Pyfhel 3.5.0 binary, Base64 in JSON/storage mock | Yes |

The wrapper declares serialization format version `1`. Standard RFC 4648 Base64 is
decoded strictly and must use canonical padding. A server engine is reconstructed only
from context, public key and relinearization key; its decryption method rejects use when
the secret key is absent.

---

## Database Scheme

<!-- TODO -->

---

## Design Decisions

- The backend accepts dependency interfaces instead of importing database/catalog code.
  This allows Person A/C implementations to replace mocks without changing route logic.
- Sensitive numeric values are never included as plaintext in Person B request/response
  models. Product ID and discount code remain open as permitted by the specification.
- The server encrypts catalog price, `(1-d)`, and fixed discount with the account public
  key before the two mandatory ciphertext-ciphertext multiplications.
- Insufficient balance does not reject a transaction. The encrypted balance becomes
  negative and the trusted client is responsible for warning after decryption.

---

## Test Results

<!-- TODO: U01–U10 with input, steps, expected result, actual result -->

| ID | Scenario | Result |
| --- | --- | --- |
| U01 | Activation and initial balance | |
| U02 | Key and session persistence | |
| U03 | Isolation between users | |
| U04 | Repeated topup | |
| U05 | Transactions and history | |
| U06 | Insufficient balance | |
| U07 | Multiplicative depth limit | |
| U08 | Invalid payloads and ciphertexts | |
| U09 | Wrong relinearization key | |
| U10 | Account not activated | |

---

## Performance and Accuracy

<!-- TODO: median and P95 per metric for both profiles, artifact sizes, error per sequence -->

---

## Security Analysis

<!-- TODO -->

---

## Application Screenshots

<!-- TODO -->

| No | Page | Screenshot |
| --- | --- | --- |
| 1 | | |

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
| 13523063 - Syahrizal Bani Khairan | |
| 13523066 - Ghifary Komara Putra | |
| 13523100 - Aryo Wisanggeni | |
