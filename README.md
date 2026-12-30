# Multimodal Document RAG

Technical PDFs often split the evidence for a single question across paragraphs, tables and diagrams. This project aims to make answers traceable to the pages that support them.

**Available today** — Import technical PDFs in Folio, a local React workspace backed by FastAPI. Inspect page warnings in the library and trace text chunks to their original documents, page numbers and character offsets through the CLI.

The current parser reads embedded text. Image-only pages stay in the record with a warning. OCR, visual analysis, search and answer generation are unavailable.

## Run locally

Use Python 3.12, Node.js 22.18.0 and npm 10. Start in the repository root with two terminals. No model, GPU, Docker or API key is required.

**Terminal 1 · API**

```sh
python -m pip install uv==0.14.0
uv sync --locked
uv run --locked python scripts/build_corpus.py
uv run --locked uvicorn document_intelligence.api:create_app --factory --no-access-log
```

**Terminal 2 · Dashboard**

```sh
cd dashboard
npm ci
npm run dev
```

Open [Folio](http://127.0.0.1:5173), select **Import PDF** and choose `data/synthetic-v1/atlas.pdf`. Expand **Review 1 page** to see why the chart on page 3 has no text chunks.

![Folio showing an imported synthetic recorder manual with a warning on page 3](docs/workspace.png)

Read the [ingestion and retention guide](docs/ingestion.md), [synthetic benchmark design](benchmark/v1/README.md) and [engineering guide](docs/development.md).

## Licensing

This repository has no project license yet. See the [third-party notices](dashboard/public/third-party-notices.txt) for the dashboard dependencies and fonts.
