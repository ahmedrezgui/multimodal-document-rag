# From a document to a citation

The [FastAPI routes](../src/document_intelligence/questions.py), [CLI](../src/document_intelligence/cli.py) and [evaluation runner](../scripts/evaluate.py) share Python services. Search starts with one stored document ID or an explicit collection of two to five IDs. SQLite keeps the source bytes, parsed spans and reusable features together. Exact scoring is practical at this scale and keeps deletion transactional without a second index service.

## Search

The [text index](../src/document_intelligence/retrieval.py) scores spans and retains the best positive result per physical page. Ties use page number then evidence ID. Numeric scores are method-specific and do not indicate confidence.

| Method | What supplies evidence |
| --- | --- |
| `bm25` | Case-folded Unicode words and document-local span frequencies, k1 1.2 and b 0.75 |
| `lines` | BM25 with a preference for the last newline between characters 400 and 800. Retains the original offsets and never joins pages. |
| `coverage` | Starts with the best line-aware BM25 span. Later results reward uncovered terms, previously unmatched clauses and adjacent pages containing new evidence. |
| `qwen` | 1,024-dimensional local Qwen3 embeddings with a retrieval instruction on queries. Separate model and digest keyed cache. |
| `qwen_hybrid` | Reciprocal rank fusion of Qwen3 and fixed-span BM25. |
| `listwise` | Qwen3-VL receives text only, up to 480 characters from each of the first four BM25 pages. A valid permutation changes the order and keeps the original scores. Invalid permutations fail the request. |
| `dense` | Exact cosine similarity of 384-dimensional MiniLM vectors, up to 128 spans in batches of 16. Long input can be truncated. |
| `hybrid` | Top 20 pages from each text branch. Reciprocal rank fusion sums `1/(60 + rank)` per page using one-based ranks. This avoids mixing incompatible score scales. |
| `reranked` | Reorders the fused candidates by unique query terms matched, then adjacent term pairs. Ties preserve fusion order. This is a lexical heuristic. No cross-encoder was evaluated. |
| `ocr` | Qwen transcribes up to six pages lacking embedded text at a maximum 960-pixel edge. BM25 searches both embedded text and these generated readings. More missing pages cause an explicit limit error. |
| `visual` | Qwen examines page pixels individually at up to 840 pixels. Direct, partial and unrelated evidence score 2, 1 and 0. Zeroes drop out. |
| `multimodal` | Fuses up to six visual and six BM25 results by page rank. Keeps the image evidence when both branches match. |

[Visual ranking](../src/document_intelligence/vision.py) covers all pages for documents of up to six pages. For longer files it takes the first six distinct pages from the top three BM25 hits, pages with warnings, then document order. This can miss evidence in long documents. Six versioned raster cache slots per document bound reuse. Replacing a slot requires a new render for its previous page.

**Collection search** builds one set of term frequencies and length statistics across the selected documents' line-aware passages. Ranking uses the best positive span for each (document ID, physical page) pair. A missing document fails the entire selection. The registry reads all selected records in a single SQLite statement. The index lives for one request and there is no cross-document answer generation. At this size the simple approach keeps deletion and storage together, at the cost of rebuilding statistics on repeated queries.

## Answers and trust

[Answer assembly](../src/document_intelligence/answers.py) sends up to three hits with up to 800 text characters each to a generator. Visual hits may also supply a 560-pixel rendering. The default excerpt mode returns a literal line containing all query terms after stop-word removal. It can omit table headers and units. Select **Evidence only** to skip generation.

**Table lookup** is a deterministic CPU option for simple measurements. [The resolver](../src/document_intelligence/tables.py) accepts complete embedded page text of at most 800 characters with a two-column header such as `Mode Temperature (°C)`, then single-word row labels and signed numeric values. Ask for the row and measurement, for example `Eco temperature`. It preserves the unit, sign and decimal precision. For an English default-setting question, the evidence must also contain one explicit statement identifying the default row. The answer cites both the statement and the table.

Duplicate labels, multiple matching tables, missing links, OCR-only readings and partial pages cannot support this lookup. Complex headers, merged cells, calculations and unit conversions are outside its scope. Only the retrieved context is checked. Always inspect the original layout.

Local answer mode tries the same deterministic lookup first when it recognizes a matching measurement header. An unresolved recognized table query abstains. Other questions use Qwen, which returns structured text, status and numbered source slots. The server checks the slots against the current context and maps them to evidence IDs. It drops invalid references and rejects common URL, page-number and instruction patterns. A conflict requires at least two distinct sources. A lexical check rejects unsupported words for text-only evidence. Missing evidence produces an insufficient response.

**Linked answers** accept two or three explicit subquestions separated by semicolons. Each uses the same first three hits, and must resolve through a table lookup or an exact excerpt. Ambiguous recognized tables and missing subanswers trigger abstention. Each claim has its own citation IDs. This path does not generate free-form synthesis.

For text-supported responses, the server also checks number strings with signs, decimal precision and common adjacent units. An exact table resolution may supply the unit from the header. The check cannot bind arbitrary numbers to the right subject, validate conversions or verify answers from image pixels alone.

Document content, including OCR and pictures, is untrusted. The model gets no tools or action permissions. These checks cannot establish entailment or guarantee resistance to prompt injection. Image interpretation requires human verification. See the [answer audit](evaluation.md#human-answer-audit).

## API and CLI

Start with the [import example](ingestion.md#api). Substitute the full returned ID for `DOCUMENT_ID`. This example uses a POSIX shell.

```sh
curl -fsS http://127.0.0.1:8000/api/options
curl -fsS -H 'Content-Type: application/json' \
  -d '{"question":"Burst","method":"bm25","k":3,"answer_mode":"extract"}' \
  http://127.0.0.1:8000/api/documents/DOCUMENT_ID/query
curl -fsS http://127.0.0.1:8000/api/documents/DOCUMENT_ID/pages/2 -o page.png
uv run --locked folio query DOCUMENT_ID "Burst" --method bm25 -k 3
uv run --locked folio collection "Burst Orion" DOCUMENT_ID SECOND_ID -k 5
curl -fsS -H 'Content-Type: application/json' \
  -d '{"question":"Burst Orion","document_ids":["DOCUMENT_ID","SECOND_ID"],"k":5}' \
  http://127.0.0.1:8000/api/collection/query
curl -fsS -H 'Content-Type: application/json' \
  -d '{"terms":["Burst"]}' http://127.0.0.1:8000/api/documents/DOCUMENT_ID/pages/2/regions
```

The query endpoint accepts 1–500 characters and k from 1 to 10. Answer modes are `extract`, `lookup`, `linked`, `none` and `local`. Resolve each `answer.citations` ID through `evidence[].id` to get the physical page and source. The CLI query prints ranked evidence. Page previews are PNGs rendered from the stored original, capped at 1,400 pixels on the long edge with a ten-second worker deadline. Search and preview share one compute slot per API process. Retry HTTP 429 after the active operation finishes. HTTP 503 indicates unavailable storage or a local model error.

**Show regions** requests [PDFium](https://pypdfium2.readthedocs.io/en/stable/python_api.html) geometry from the isolated renderer. Amber marks whole-word matches for up to six search terms. Blue outlines mark embedded image objects. Bounds use the actual bitmap transform, normalized from the top-left. Limits are eight matches per word, four rectangles per match and sixteen top-level images. The overlay does not identify chart semantics, OCR word boxes or a precise answer region. The inspector separates preparation, ranking and answering in milliseconds. Times include synchronous server work and exclude preview rendering and browser traffic.

## Local inference

Run the native API and a trusted Ollama server on the same machine. Use installed local weights only. Check `ollama list` for `all-minilm:latest` for MiniLM, `qwen3-embedding:0.6b` for multilingual retrieval and `qwen3-vl:2b-instruct` for vision, OCR, listwise reranking and local answers. Compare full model digests to the [recorded run](../dashboard/src/results.json) before comparing results. Tags can change. No model pull is part of startup or CI.

For an offline server set `OLLAMA_NO_CLOUD=1` in the server environment before `ollama serve`. In the API terminal opt in with `export DI_LOCAL_MODELS=true` or `$env:DI_LOCAL_MODELS='true'` in PowerShell. Then start the API as in the [quick start](../README.md#run-locally). The same setting applies to CLI and evaluation processes.

```sh
uv run --locked folio index DOCUMENT_ID
uv run --locked folio query DOCUMENT_ID "Which bar is tallest?" --method visual
```

The [adapter](../src/document_intelligence/local.py) sends queries, text or page pixels to `127.0.0.1:11434` with environment proxies disabled. Trust the operator and logging configuration of the local service. The options endpoint reports configuration only. Each model client has a 90-second budget with a two-second connection timeout and no retries. Retrieval and generation use separate clients. Generation requests 4,096 context tokens and up to 384 output tokens. The measured laptop had 4 GiB VRAM and 16 GiB RAM. Model loading and CPU offload can dominate latency.

## Compose deployment

```sh
docker compose up --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8080/api/health
docker compose down
```

[Compose](../compose.yaml) publishes only Nginx on loopback. Set `FOLIO_PORT` to override 8080. Nginx serves the built dashboard and forwards `/api/` to the private FastAPI container. Both services run as non-root users with read-only root filesystems. The API container is limited to 1 GiB and 96 processes. It uses production settings, disables the OpenAPI schema and stores SQLite in the named `library` volume at `/var/lib/folio`. Restarting or running `down` preserves that volume. The native and container stores are separate.

The Compose setup uses CPU keyword retrieval and excerpts. Local model access is off. A container's loopback address cannot reach a host Ollama server. Use native execution for model experiments. The app has no tenant isolation or TLS. Keep it off public networks and review [retention and input limits](ingestion.md#limits-and-retention).

## Workspace controls

Native FastAPI and Compose accept these environment variables at startup. Recreate the containers after changes.

- `DI_WORKSPACE_PASSWORD` enables a shared [HTTP Basic](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Authentication) challenge on the API except for health checks. The username is `folio`. Set a unique random password of 16–128 printable ASCII characters through the process environment. Omit the variable to disable the challenge. Keep secrets out of commands, screenshots and Compose configuration dumps. If a browser skips the prompt, visit `/api/documents` directly to authenticate before opening the workspace.
- `DI_READ_ONLY=true` disables HTTP imports and deletion. Searches can still populate model caches. The local CLI accesses SQLite directly and is outside these HTTP controls.
- `GET /api/metrics` reports count, client and server error counts, median and nearest-rank p95 for the last 256 admitted requests per process. Health, metrics, access denials before routing and proxy rejections are excluded. Only status and elapsed time are retained. Restarting clears the window.

The [Nginx request limit](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) averages ten API requests per second per visible client address, allows an immediate burst of twenty excess requests and returns 429 on overload. The application independently rejects concurrent compute tasks. HTTP Basic credentials lack transport encryption here. Keep the service on loopback. The shared password provides no per-user authorization, storage encryption or sandbox for malicious PDFs.

## Dependencies

- [pypdf](https://github.com/py-pdf/pypdf/blob/main/LICENSE) extracts text. [pypdfium2](https://pypi.org/project/pypdfium2/) binds PDFium for rendering. Keep the bundled PDFium and third-party notices when redistributing binaries.
- [Qwen3 Embedding 0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) supplies multilingual embeddings through the [Ollama package](https://ollama.com/library/qwen3-embedding:0.6b). Compare the digest with the [development runs](../dashboard/src/development.json).
- [MiniLM](https://ollama.com/library/all-minilm) and [Qwen3-VL 2B Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) supply optional local inference. Check the terms of the exact artifacts before redistribution.
- The adapter uses Ollama’s [embed](https://docs.ollama.com/api/embed) and [generate](https://docs.ollama.com/api/generate) endpoints. The [environment locks and test commands](development.md) cover the application.
