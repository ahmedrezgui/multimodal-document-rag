# Multimodal Document RAG

Technical PDFs often split the evidence for a single question across paragraphs, tables and diagrams. This project aims to make answers traceable to the pages that support them.

**Available today** — Folio is a local React workspace with a live FastAPI connection check. It shows the running API version, environment and last successful check. You can retry a failed request, switch themes and open the workspace guide.

The document library is empty by design. PDF import, retrieval, visual analysis and answer generation are unavailable. There are no retrieval or answer quality results yet.

## Run locally

Use Python 3.12, Node.js 22.18.0 and npm 10. Start in the repository root with two terminals. No model, GPU, Docker or API key is required.

**Terminal 1 · API**

```sh
python -m pip install uv==0.14.0
uv sync --locked
uv run --locked uvicorn document_intelligence.api:create_app --factory --no-access-log
```

**Terminal 2 · Dashboard**

```sh
cd dashboard
npm ci
npm run dev
```

Open [Folio](http://127.0.0.1:5173) and select **Check connection**. If the check fails, try the [health endpoint](http://127.0.0.1:8000/api/health) directly.

![Folio running locally in Chromium with an empty library and a successful FastAPI check](docs/workspace.png)

See the [engineering guide](docs/development.md) for the request flow, API contract, tests, troubleshooting and privacy boundaries.

## Licensing

This repository has no project license yet. See the [third-party notices](dashboard/public/third-party-notices.txt) for the dashboard dependencies and fonts.
