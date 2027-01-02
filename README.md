# Folio · Multimodal Document RAG

Find the page that supports a claim in a technical PDF. Folio ranks evidence, shows an excerpt or a locally generated answer, and opens each citation alongside the original page.

**Try it on CPU** with search across selected PDFs, linked table answers, page highlights and a retrieval inspector. Optional local models add dense search, hybrid ranking, OCR, visual retrieval and generated answers. The React dashboard compares three recorded benchmarks, including **100 human-reviewed questions across five real PDFs**.

[Guided demo and engineering case study](docs/case-study.md) · [Reproduce 650 development rankings](docs/case-study.md#reproduce)

![Folio displaying the Burst result and its source table on page two of Atlas](docs/workspace.png)

## Run locally

Use Python 3.12, Node.js 22.18.0 and npm 10. Start from the repository root in two terminals. The default setup needs no model, GPU or API key.

**Terminal 1 · FastAPI**

```sh
python -m pip install uv==0.14.0
uv sync --locked
uv run --locked python scripts/build_corpus.py
uv run --locked uvicorn document_intelligence.api:create_app --factory --no-access-log
```

**Terminal 2 · React**

```sh
cd dashboard
npm ci
npm run dev
```

Open [Folio](http://127.0.0.1:5173), import `data/synthetic-v1/atlas.pdf` and choose **Open PDF**. Search for **Burst** and follow **Cite · Page 2**. The table header supplies the units. Page 3 demonstrates why keyword search alone can miss an image-only chart.

Choose **Table lookup** and ask “What interval does the default Atlas profile use?” The reader shows **Drift · 240 ms**. Follow the two citations to check the profile on page 1 and the measurement on page 2.

For a containerized CPU demo, run `docker compose up --build --wait` at the root and visit [port 8080](http://127.0.0.1:8080). Use an authorized PDF or generate the examples as above. See [deployment and local models](docs/architecture.md).

## What the benchmark revealed

On two held-out UK energy reports, hybrid search retrieved all required pages for **29 of 36** answerable questions. BM25 did so for 28, with a median retrieval time of 0.24 ms versus 467.83 ms for hybrid. Hybrid covered every text question but missed part of all three cross-page evidence sets. Open **Experiments → Energy · v3** for the [90-question study and rankings](benchmark/v3/README.md#recorded-results).

### Visual retrieval on synthetic manuals

On one three-page French manual, direct page-image ranking found both pages for a cross-page question and the unlabeled chart. The five other methods missed the chart. Measurements cover **four answerable questions** and **five timed queries** on this held-out document.

| Method | Page Recall@2 | Median retrieval |
| --- | ---: | ---: |
| BM25 | 0.75 | 0.11 ms |
| Dense + BM25 rank fusion | 0.75 | 482.96 ms |
| Direct page images | 1.00 | 3,857.03 ms |

Even a relevant citation can accompany a wrong answer. In a separate human-reviewed follow-up across both manuals, five of eight answerable questions received fully correct answers. [See the complete results, recorded failures and reproduction steps](docs/evaluation.md).

The [hardware pilot](benchmark/v2/README.md#recorded-text-comparison) tests ten human-reviewed questions in English, French and Arabic against a real Arduino pinout. Switch the dashboard benchmark to **Hardware · v2** to compare four methods by query language.

## Architecture

```mermaid
flowchart LR
    UI[React · TypeScript · Vite · Tailwind] --> API[FastAPI]
    API --> Core[Document services]
    CLI[CLI and evaluation] --> Core
    Core --> PDF[pypdf and PDFium workers]
    Core <--> DB[(SQLite)]
    Core --> Rank[Page ranking]
    Rank --> Answer[Excerpt or generation]
    Rank -. optional .-> Local[Local Ollama]
    Answer -. optional .-> Local
    Answer --> Citations[Validated evidence IDs]
```

- [PDF ingestion, provenance and retention](docs/ingestion.md)
- [Retrieval, generation, API examples and deployment](docs/architecture.md)
- [Synthetic corpus and annotation design](benchmark/v1/README.md)
- [Multilingual hardware benchmark pilot](benchmark/v2/README.md)
- [Energy report benchmark, sources and failure analysis](benchmark/v3/README.md)
- [Tests, CI and development](docs/development.md)

This is a local single-user application. Optional [API access controls](docs/architecture.md#workspace-controls) protect the local workspace. PDFs and derived data are stored unencrypted. Use trusted inputs on loopback. Generated readings can be wrong. Check the cited pages.

## Licensing

Folio is licensed under the [Apache License, Version 2.0](LICENSE). Third-party software, fonts, models and source documents retain their respective licenses. See [dashboard notices](dashboard/public/third-party-notices.txt) and [parser and model references](docs/architecture.md#dependencies). Model weights and PDFs are excluded from this repository.
