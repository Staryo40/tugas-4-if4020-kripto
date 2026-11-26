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

<!-- TODO: fill in once the stack is chosen -->

**Frontend**
- **{Tech}** – {what it's used for}

**Backend**
- **{Tech}** – {what it's used for}

**Cryptography**
- **{CKKS library} {version}** – {what it's used for}. Documentation: {link}

**Database**
- **{Tech}** – {what it's used for}

---

## Program Requirements

<!-- TODO: fill in once the stack is chosen -->

- **{Tool} {version}** – {why it's needed}

---

## Running the Program

<!-- TODO: fill in once the stack is chosen -->

### Run Locally

1. Start the server.
```bash
{command}
```

2. Start the client.
```bash
{command}
```

3. Open the GUI in a browser.

| Service | URL | Description |
| --- | --- | --- |
| Server | `http://localhost:{port}` | REST API |
| Client | `http://localhost:{port}` | Web GUI |

To stop:
```bash
{command}
```

### Using the GUI

<!-- TODO: activation, key export/import, check balance, top up, purchase, history -->

### Running Tests

<!-- TODO: commands for U01–U10, both profiles, and the benchmarks -->

```bash
{test command}
```

---

## CKKS Scheme and Parameters

<!-- TODO: library, version, documentation link, and how relinearization, rescaling, and level and scale alignment work in its API -->

| Parameter | Profile 1 | Profile 2 |
| --- | --- | --- |
| Polynomial degree (N) | | |
| Modulus chain | | |
| Scaling factor (Δ) | | |
| Security level | | |

---

## REST API Contract

<!-- TODO: full request and response JSON for each service -->

| Service | Method | Endpoint | Input | Output |
| --- | --- | --- | --- | --- |
| Activate | POST | | | |
| CheckBalance | GET | | | |
| Topup | POST | | | |
| Transact | POST | | | |
| GetTransact | GET | | | |

<!-- TODO: status codes (200/201, 400, and 400 or 404 for inactive accounts) -->

---

## Key Files and Serialization

<!-- TODO: file names, format version, library version needed to load them -->

| Artifact | File | Sent to server |
| --- | --- | --- |
| Parameters | | Yes |
| Secret key | | No |
| Public key | | Yes |
| Relinearization key | | Yes |

---

## Database Scheme

<!-- TODO -->

---

## Design Decisions

<!-- TODO -->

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
