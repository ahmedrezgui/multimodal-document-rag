# Running and testing Folio

Follow the [quick start](../README.md#run-locally) first. On Windows, use `py -3.12` for the Python command if needed. If PowerShell blocks scripts, use `npm.cmd` and `npx.cmd`. The commands assume `uv` is on your PATH.

## How a check works

```mermaid
sequenceDiagram
    participant UI as React workspace
    participant Proxy as Vite
    participant API as FastAPI
    UI->>Proxy: GET /api/health
    Proxy->>API: Forward to 127.0.0.1 port 8000
    API-->>Proxy: Health JSON with Cache-Control no-store
    Proxy-->>UI: Same-origin response
    UI->>UI: Validate fields and render the result
```

The [FastAPI factory](../src/document_intelligence/api.py) reads [settings](../src/document_intelligence/config.py) once per application instance. The installed Python package supplies the version. A successful check confirms the API process responded at that moment. It says nothing about the readiness of a parser, model or index.

The browser calls a relative URL. [Vite](../dashboard/vite.config.ts) proxies requests during development and preview. [Nginx](../dashboard/nginx.conf) handles the same route in Compose. FastAPI needs no cross-origin allowlist.

The [TypeScript client](../dashboard/src/api/health.ts) validates incoming JSON because TypeScript types disappear at runtime. Each check has a five-second deadline. The [connection panel](../dashboard/src/Connection.tsx) cancels outstanding work on unmount and clears stale details on retry. It checks on workspace entry and on request. The timestamp uses the browser clock.

## API contract

With the server running, open [GET /api/health](http://127.0.0.1:8000/api/health) or run this command from a shell with curl.

```sh
curl -fsS http://127.0.0.1:8000/api/health
```

The default response is HTTP 200 with the following body.

```json
{"status":"ok","version":"0.1.0","environment":"development"}
```

Set `DI_ENVIRONMENT` in the process environment before starting the API. Allowed values are `development` (default), `test` and `production`. Invalid values stop startup. Only development exposes [the OpenAPI schema](http://127.0.0.1:8000/api/openapi.json). Selecting production disables the schema but does not secure or deploy the service.

If the direct request succeeds and the UI fails, check [the proxied route](http://127.0.0.1:5173/api/health) and confirm that port 8000 belongs to this service. The dashboard rejects HTML fallback pages and unexpected response fields such as an unknown environment.

## Checks

From the repository root, run the Python checks and build an installable wheel.

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv build --wheel
```

From `dashboard/`, run the frontend checks. The build runs `npm run typecheck` before bundling. Stop any existing servers on ports 8000 and 4173 before the browser tests. Playwright starts its own API and preview server.

```sh
npm ci --engine-strict
npm run lint
npm test
npm run build
npx playwright install --only-shell chromium
npm run e2e
```

The browser installation is needed only once per browser version. On Linux, add `--with-deps` if system libraries are missing.

| Layer | Evidence |
| --- | --- |
| [pytest](../tests/) | API contracts, upload limits, provenance, parser failures, CLI, deletion, retrieval, local doubles, answer checks and evaluation |
| [Vitest and React Testing Library](../dashboard/src/Library.test.tsx) | Library validation, upload states, errors and [connection recovery](../dashboard/src/Connection.test.tsx) |
| [Playwright](../dashboard/e2e/workspace.spec.ts) | Live API, retry, mobile navigation, import, reload, deduplication, citation navigation, abstention, deletion and split selection |

The Chromium run writes desktop and mobile captures to `dashboard/test-results/`. The README uses the desktop capture from a successful local run.

[GitHub Actions](../.github/workflows/ci.yml) defines separate backend and dashboard jobs. Both use locked dependencies. To enable the [pre-commit hook](../.githooks/pre-commit) in a fresh checkout, run `git config --local core.hooksPath .githooks` after installing dependencies. The hook checks staged whitespace and runs lint or type checks against the working tree for changed components.

## Data and access

Use loopback addresses for this single-user demo. API password protection is optional. Run tests with the [workspace controls](architecture.md#workspace-controls) unset. [Local inference](architecture.md#local-inference) is optional. The [local registry](ingestion.md) stores originals, extracted text and derived features. Browser tests use a separate registry under the test output directory. The startup event contains status, version and environment. The documented command disables Uvicorn access logs. Browser assets are served locally. Dependency installation and browser setup require access to package registries and download hosts.

The Python lockfile is [uv.lock](../uv.lock). The dashboard uses [package-lock.json](../dashboard/package-lock.json). When changing frontend dependencies, review the [bundled notices](../dashboard/public/third-party-notices.txt), including the Inter font and Lucide icons.

## References

- [FastAPI async testing](https://fastapi.tiangolo.com/advanced/async-tests/)
- [Vite server proxy](https://vite.dev/config/server-options.html#server-proxy)
- [Tailwind source detection](https://tailwindcss.com/docs/detecting-classes-in-source-files)
- [uv locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
- [Playwright web servers](https://playwright.dev/docs/test-webserver)
