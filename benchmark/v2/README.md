# Multilingual hardware benchmark · development pilot

**Human-reviewed development labels.** All ten groups were reviewed against the PDF, including the wording in English, French and Arabic. Each language has one text question, six diagram lookups, one cross-page question and two unanswerable cases. The resulting 30 queries represent ten information needs. This is a cross-language retrieval check on one English document. It cannot establish performance on native French or Arabic manuals.

## Source and setup

Arduino publishes the [UNO R3 Full Pinout, A000066](https://docs.arduino.cc/static/c57a658e0f7afad334f6f73e82dfd83d/A000066-full-pinout.pdf) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The PDF stays unchanged and local. The [manifest](source.json) identifies the publisher, revision, license, size, SHA-256 and physical page count. Folio's Apache license applies to the project code. The third-party document keeps its own license.

Download the linked 346 kB PDF once. Save it as `data/hardware-v2/uno.pdf`, or pass its location with `--hardware-pdf PATH`. After [installing the project](../../README.md#run-locally), run the following command.

```sh
uv run --locked python scripts/evaluate.py --split hardware
```

The evaluator reads only the specified local file. A size or digest mismatch stops the run before ingestion. The default BM25 run needs no model. With [local inference enabled](../../docs/architecture.md#local-inference), add `--full` to compare the nine standard retrieval modes. The hardware run skips answer generation and stores rankings, timings and summaries by query language in `reports/generated/hardware.json`. The original v1 benchmark and dashboard snapshot remain separate.

## Recorded text comparison

![Recorded Arabic query results on the Arduino pinout](../../docs/hardware.png)

With local MiniLM enabled, run `uv run --locked python scripts/evaluate.py --split hardware --text`. The dashboard uses the [summary and run metadata](../../dashboard/src/hardware.json) from `f15ef89`. The [120 individual rankings](rankings.jsonl) include timings and page IDs. A regression test recomputes the dashboard metrics from the rankings and frozen labels.

| Retrieval method | English Recall@2 | French Recall@2 | Arabic Recall@2 |
| --- | ---: | ---: | ---: |
| BM25 | 50% | 68.75% | 68.75% |
| MiniLM | 75% | 68.75% | 68.75% |
| Rank fusion | 62.5% | 81.25% | 81.25% |
| Fusion with lexical reranking | 62.5% | 81.25% | 81.25% |

Every method missed at least one of the two pages needed for the serial question in all three languages. The English phrasing of the reset question found page 5 with BM25. The French and Arabic versions returned no keyword hits. Fusion recovered that page for French but still missed it for Arabic. These examples illustrate the influence of translated terms and shared pin identifiers. The small paired sample cannot rank languages or establish generalization.

The Windows run used an i7-11370H, 16 GiB RAM, a 4 GiB RTX 3050 Ti Laptop GPU and local Ollama 0.40.22. Each method ran once per query on a prepared index. BM25 medians ranged from 0.17 to 0.22 ms by language. MiniLM-based methods took 569–631 ms at the median, including query embedding. The initial dense build took 3.47 seconds. Fusion and reranking reused the stored document vectors. No answer generation was timed.

## Review protocol

The [parallel questions](questions.jsonl) pair all translations with the same answer and one-based physical pages. For each group, inspect the original diagram or text, verify the answer in all three languages, check for alternate supporting pages and confirm that every required page is listed. For an unanswerable group, check all five pages. Treat uncertainty as a reason to revise or exclude a group before freezing it.

Compute macro page Recall@1 and Recall@2, MRR@2 and binary nDCG@2 over the eight answerable groups per language. Timing includes all ten queries. Inspect matched hardware identifiers when interpreting cross-language hits. Identifiers such as D11 can match without a model understanding the question. Keep all translations and related revisions of this board in development. Use different source documents for a future held-out comparison.
