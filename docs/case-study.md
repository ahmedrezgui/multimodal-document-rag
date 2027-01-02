# When does a second retrieval method help?

Folio searches technical PDFs locally. One problem drives the design. A result can point to a genuine measurement and still miss the page explaining which setting applies. The reader exposes the sources behind each answer, and the evaluator counts how often **every required page** appears in the first *k* results.

## Two-minute demo

1. Follow the [quick start](../README.md#run-locally). Drop the generated Atlas and Orion PDFs into the library together. Select both and search for `Burst Orion`. Follow the Atlas result to its original table.
2. In the reader, search for `Burst`. Choose **Show regions** to locate the word in the original page. Open **Retrieval inspector** to separate preparation, ranking and answer time.
3. Set **Linked answers** and enter `Burst interval; default profile interval`. The first claim cites the measurement table. The second also cites the page naming the default profile. Reduce the result limit to one and repeat. Folio now lacks the complete evidence and abstains.
4. Open **Experiments → Development runs → Energy · page coverage**. Change the cutoff from two to four. Observe which methods recover all the supporting pages.

![The same keyword query finding different pages across two selected PDFs](collection.png)

## Development evidence

The four runs below contain **650 method–query trials**. The [hardware pilot](../benchmark/v2/README.md) repeats ten questions in three languages against one English pinout. The [energy development split](../benchmark/v3/README.md) contains 20 French and 30 Arabic questions on different reports. Unanswerable cases contribute only to latency. The previously evaluated UK reports were excluded from these experiments. All results here are exploratory.

| Run | Commit | Trials | What changed |
| --- | --- | ---: | --- |
| Energy coverage | `312f0cd` | 150 | Fixed windows, line boundaries, greedy term coverage |
| Energy listwise | `57cce0c` | 100 | BM25 alone or reordered with local Qwen3-VL |
| Energy embeddings | `5855e90` | 250 | BM25, MiniLM and Qwen3, with both fusion variants |
| Hardware embeddings | `2ac5970` | 150 | Same five methods on translated questions |

### Which embeddings worked?

| Page Recall@2 | BM25 | MiniLM | MiniLM + BM25 | Qwen3 | Qwen3 + BM25 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Energy · Arabic | 89.29% | 16.07% | 44.64% | 51.79% | 76.79% |
| Energy · French | 88.89% | 75.00% | 88.89% | 88.89% | 83.33% |
| Hardware · English | 50.00% | 75.00% | 62.50% | 100% | 81.25% |
| Hardware · French | 68.75% | 68.75% | 81.25% | 81.25% | 81.25% |
| Hardware · Arabic | 68.75% | 68.75% | 81.25% | 68.75% | 93.75% |

The new embedding model recovered more Arabic energy evidence than MiniLM. BM25 still completed 24 of 28 questions versus 14 for Qwen3 and 21 for Qwen3 fusion. Median retrieval times were 0.79, 537.01 and 616.12 ms respectively. BM25 stays the default.

Qwen3 alone completed all eight English hardware questions, including the serial cross-page question. Fusion lost the complete serial evidence. On the Arabic translations, fusion covered seven of eight questions. Shared identifiers and the tiny sample limit generalization. The two energy languages also differ in document length, publisher and layout.

![Development comparison with complete evidence counts and measured retrieval latencies](development.png)

### Does a larger result set help?

| Energy development · complete sets | Top 2 | Top 3 | Top 4 | Top 5 |
| --- | ---: | ---: | ---: | ---: |
| Fixed-window BM25 | 40/46 | 42/46 | 46/46 | 46/46 |
| Line-aware BM25 | 37/46 | 40/46 | 43/46 | 45/46 |
| Complementary pages | 38/46 | 41/46 | 43/46 | 43/46 |

The [coverage heuristic](../src/document_intelligence/coverage.py) starts from the highest BM25 hit. Later choices combine 0.45 times BM25, the inverse document frequencies of newly covered terms, a point per newly matched question clause and a 15% bonus on new term weight for adjacent pages. These fixed weights are exploratory. The method improved French coverage at two from 16 to 17 complete sets relative to fixed windows, but lost three on Arabic.

The French PDF has only four pages. Returning four pages can exhaust that entire document. On the longer Arabic report BM25 recovered both cross-page sets at four and neither at two. The answer builder still uses only three hits. Increasing the result limit lets a person inspect more pages without silently enlarging the generator context.

The [listwise reranker](../src/document_intelligence/reranking.py) completed 16/18 French and 23/28 Arabic questions at two. BM25 completed 16/18 and 24/28. The model took a median 1.36 s and 1.34 s respectively and could only reorder the first four candidates. This experiment used a text prompt to a local generative model. No dedicated cross-encoder was tested.

### Measurement conditions

Windows 11, i7-11370H, 16 GiB RAM, RTX 3050 Ti Laptop with 4 GiB VRAM, Python 3.12.8 and Ollama 0.40.22. Each timed query ran once after index preparation. Retrieval includes model calls, any reranking and model startup during a query. Timing excludes browser traffic, index construction and answer generation. The coverage run recorded five results and the others recorded two. Cutoff changes rescore stored prefixes. Timing comparisons across runs are approximate.

The [run metadata](../dashboard/src/development.json) contains model digests, dependency versions, seed, ingestion and build times. The [rankings](../benchmark/trials.jsonl) contain page IDs, timing, parent RSS and model token counts where applicable. Peak sampled Python parent RSS was 67.47 MiB, excluding model server, GPU and workers. Ollama reported 53,070 indexing tokens and 59,002 retrieval tokens across all four runs. Provider charges were zero. No energy measurement was taken.

## Concurrent requests and answer checks

The [load check](../scripts/load_check.py) combines two reviewed Atlas development questions into one linked query. It checks both exact values and their citation sets, then checks abstention with one unsupported subquestion. This is a synthetic regression check. The [human answer audit](evaluation.md#human-answer-audit) is separate.

At `3368c3b`, after one warm-up, [20 serial requests](../benchmark/load.json) succeeded with median 1.49 ms and p95 1.76 ms. Across 20 synchronized bursts of four, 20 succeeded and 60 received HTTP 429. Median and p95 for accepted requests were 3.14 and 3.53 ms. Every accepted request passed both claim checks. The unsupported pair abstained. This in-process ASGI test excludes networking, Nginx, model inference and PDF rendering. One compute slot limits contention but gives no queue or fairness guarantees.

## Reproduce

From the repository root after [setup](../README.md#run-locally), verify the published comparisons offline and exercise the local API without touching the active library.

```sh
uv run --locked python scripts/development.py --verify
uv run --locked python scripts/load_check.py
```

For fresh runs, use the [v2 hardware setup](../benchmark/v2/README.md) and only the two [v3 development reports](../benchmark/v3/README.md). Coverage runs on CPU without weights. Enable [local inference](architecture.md#local-inference) for the remaining experiments using the model digests in the snapshot. The export writes to `reports/generated/` and leaves committed results unchanged.

```sh
uv run --locked python scripts/evaluate.py --split energy-dev --coverage
uv run --locked python scripts/evaluate.py --split energy-dev --listwise
uv run --locked python scripts/evaluate.py --split energy-dev --multilingual
uv run --locked python scripts/evaluate.py --split hardware --multilingual
uv run --locked python scripts/development.py
```

For a new independent comparison, freeze the candidate methods and collect unseen documents with separately checked page labels. A useful next test would include longer technical manuals, noisy scans and tables with multi-level headers.
