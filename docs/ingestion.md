# PDF ingestion and provenance

The dashboard and CLI share one [ingestion pipeline](../src/document_intelligence/ingestion.py). Each import runs synchronously. A successful response means the PDF and its evidence have been committed to SQLite. It can include extraction warnings.

```mermaid
flowchart LR
    Browser -->|raw PDF| API[FastAPI]
    API --> Registry
    CLI --> Registry
    Registry -->|bounded bytes| Worker[pypdf child process]
    Worker -->|pages and spans| Registry
    Registry -->|one transaction| SQLite
```

## Try the CLI

From the repository root, install the [locked development environment](../README.md#run-locally). The [corpus generator](../scripts/build_corpus.py) uses ReportLab and Pillow only for synthetic test data.

```sh
uv run --locked python scripts/build_corpus.py
uv run --locked folio ingest data/synthetic-v1/atlas.pdf
uv run --locked folio list
```

Replace `DOCUMENT_ID` with the full `doc_` identifier returned by either command. Inspect prints extracted text to the terminal. Keep its output private for sensitive documents.

```sh
uv run --locked folio inspect DOCUMENT_ID
```

In the Atlas fixture, the first page identifies the default profile. The second page contains its interval. The third page has an image without a text layer. Inspect should show three page records, two text chunks and a `no_text` warning. Compare the document hash with `data/synthetic-v1/manifest.json`.

## API

With the server running, use curl from the repository root. In Windows PowerShell use `curl.exe`. The request body contains the raw PDF. The optional `X-Document-Name` header is a percent-encoded UTF-8 display name and defaults to `document.pdf`.

```sh
curl -fsS -H "Content-Type: application/pdf" -H "X-Document-Name: atlas.pdf" --data-binary "@data/synthetic-v1/atlas.pdf" http://127.0.0.1:8000/api/documents
curl -fsS http://127.0.0.1:8000/api/documents
```

POST returns one summary with its ID, name, ingestion time, page and chunk counts, and warnings keyed by page number. GET returns the latest 50 summaries. Neither endpoint returns raw PDF bytes or page text. Open the PDF in the reader or use the [search and preview endpoints](architecture.md#api-and-cli) to inspect evidence.

The server rejects wrong media types (415), oversized bodies (413), encrypted, malformed or out-of-policy PDFs (422), concurrent uploads (429) and parser timeouts (504). Failed imports leave existing records intact. If a client disconnects, processing can still finish. Refresh before retrying.

## Resolving a span

| Field | Meaning |
| --- | --- |
| Document ID | `doc_` followed by the SHA-256 digest of the original PDF bytes |
| Page ID | Document ID plus `:p` and the one-based physical page number, independent of printed page labels |
| Region ID | Page ID, text span bounds and SHA-256 of the extracted slice encoded as UTF-8 |
| Chunk ID | Region ID plus the fixed-window algorithm version and width |

Use Python `page.text[chunk.start:chunk.end]` to recover the exact slice. Offsets count Unicode code points in the stored extraction, starting at zero and excluding the end position. These are text spans. No geometric coordinates are inferred. Windows are 800 characters by default, never cross pages and omit whitespace-only slices. The document records the parser version and window width. Reimport to refresh extraction after a parser change.

The baseline uses [pypdf](https://github.com/py-pdf/pypdf/blob/main/LICENSE) under BSD-3-Clause. It requires no model downloads. [Text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) can lose layout, reading order, glyphs and table structure. Page warnings distinguish absent text, extraction failure, detected images and failed image inspection. No warning guarantees visual completeness.

## Limits and retention

- Accept up to 8 MiB, 100 pages and 500,000 extracted characters per document. The API reads one upload per process with a 20-second body deadline. The parser runs in a separate process with a 15-second deadline. Linux additionally limits the worker address space to 512 MiB. Windows has no equivalent hard memory cap here.
- The file must have a PDF header and trailing EOF marker and pass strict parsing. These checks may reject recoverable PDFs. Parsing can consume memory before the text and page limits apply. Process isolation here provides cancellation, not a security sandbox. Use trusted, authorized inputs on a single-user machine.
- The default registry is `~/.folio/documents.sqlite3` under the current user's home. Set `DI_STORAGE_DIR` to a private, unsynced directory before starting both API and CLI to override it. The store is unencrypted. Anyone with local access may be able to read the data. Do not expose this app to a network.
- The [registry](../src/document_intelligence/registry.py) keeps the original PDF, file name, timestamp, text and spans until deletion. Reimporting identical bytes refreshes the summary and evidence in place. Distinct bytes create a new record even if the names match.
- SQLite also stores optional model vectors, transcriptions and page thumbnails with build timestamps and version fingerprints. Reimport clears these cached features. Deletion removes them through a foreign key cascade.
- To remove a stored PDF and its evidence, use the reader's delete control, `DELETE /api/documents/DOCUMENT_ID` or `uv run --locked folio delete DOCUMENT_ID`. The source file, external backups and other copies remain. SQLite row deletion does not promise secure erasure. There is no automatic retention expiry.
