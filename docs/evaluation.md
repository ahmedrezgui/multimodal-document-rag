# Measuring retrieval and answers

See the [development comparisons](case-study.md) for multilingual embeddings, reranking, coverage by cutoff and local concurrency measurements.

The real-document benchmarks cover 100 distinct reviewed questions. The [v2 hardware pilot](../benchmark/v2/README.md) counts ten questions once each across their English, French and Arabic translations. The [v3 energy study](../benchmark/v3/README.md#recorded-results) adds 90 questions across four reports, with 40 held out by publisher family. Both studies measure retrieval. The answer audit below covers synthetic documents only.

The [reviewed v1 benchmark](../benchmark/v1/README.md) contains two synthetic recorder manuals and ten questions. Each document contributes one text, table, cross-page, chart and unanswerable question. Atlas is English development data. Orion is French held-out data. A shared template and one language per split prevent any language comparison.

## First comparison

[Raw results](../dashboard/src/results.json) at `1fd1df3` contain the 60 rankings, input hashes, settings, model digests, versions, token counts and timings. Every method used the same document per question, 800-character chunks and at most two distinct physical pages. The dashboard reads this fixed snapshot.

![Six methods on the held-out Orion questions in the experiment dashboard](experiments.png)

| Method | Recall@1 | Recall@2 | MRR@2 | nDCG@2 | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | .625 | .750 | .750 | .750 | 0.109 | 0.189 |
| MiniLM | .625 | .750 | .750 | .750 | 461.41 | 561.55 |
| Hybrid | .625 | .750 | .750 | .750 | 482.96 | 527.63 |
| Hybrid with lexical reranking | .625 | .750 | .750 | .750 | 429.28 | 484.60 |
| BM25 with OCR | .625 | .750 | .750 | .750 | 0.078 | 0.090 |
| Direct page images | .875 | 1.000 | 1.000 | 1.000 | 3857.03 | 6190.73 |

The table reports Orion. Atlas had the same quality scores for the first five methods. Direct images scored .875 Recall@1, .875 Recall@2, 1.0 MRR@2 and .9033 nDCG@2 on Atlas.

- [Page metrics](../src/document_intelligence/metrics.py) average over the four answerable questions per split. Recall divides distinct relevant pages found by all required pages. MRR uses the reciprocal rank of the first relevant page, or zero on a miss. Binary nDCG discounts each hit by `1/log2(rank+1)` and divides by the ideal gain at the same cutoff.
- All five text-based methods found the required text, table and cross-page evidence within two results on both documents. None found the two unlabeled charts. OCR cannot transcribe the relative heights of bars into printed words. Dense search and reranking showed no benefit here.
- Image ranking found both charts but returned only the table for the Atlas cross-page question. MRR was perfect even with this omission. Recall exposed the missing evidence.

### Measurement conditions

Windows 11, Python 3.12.8, i7-11370H, 16 GiB system memory, RTX 3050 Ti Laptop with 4 GiB VRAM, Ollama 0.40.22. The run used local MiniLM and Qwen3-VL 2B Instruct, temperature zero and generation seed 42. Model outputs and time can vary across runtimes.

Each query was timed once with the document index already prepared. Retrieval includes query embedding, ranking, any reranking and, for vision, rendering and image inference. It excludes generation, HTTP between browser and application, and building the index. Five times per split include the abstention case. Nearest-rank p95 is the maximum. Small timing differences between text methods do not establish speedups.

| Preparation in ms | Atlas | Orion |
| --- | ---: | ---: |
| Parse and store | 485.17 | 435.23 |
| BM25 | 2.77 | 1.41 |
| MiniLM, fresh vectors | 4124.64 | 2112.82 |
| Hybrid, reused vectors | 228.57 | 232.73 |
| Reranked, reused vectors | 213.88 | 270.91 |
| OCR and BM25 | 7420.74 | 2265.88 |

Median vision answer time was 2,538 ms over eight requests with evidence. Peak sampled Python parent RSS was 60.15 MiB, excluding worker processes, model server and GPU memory. Ollama reported 49,209 tokens summed across preparation, retrieval and generation, including inputs. Provider charges were zero. Local compute and energy costs were not measured.

## Human answer audit

In the first run, the excerpt and vision paths each abstained on all ten questions. Exact extraction requires the meaningful query terms on one line. The vision model could provide a candidate value while declaring insufficient support. The server honored that status.

A subsequent experiment clarified the generation instructions. The [reviewed responses](../benchmark/answer-audit.json) at `7442556` cover both documents after the first results had been inspected. This is an exploratory audit. It cannot serve as a new independent test.

| Judgment | Count | What the reviewer checked |
| --- | ---: | --- |
| Correct | 5/8 | Both extensions, both named intervals with units and the second Atlas bar |
| Partial | 2/8 | Both default intervals were right, but the profile name and supporting first page were absent |
| Incorrect | 1/8 | Orion returned “12 cm” instead of the first bar |
| Appropriate abstention | 2/2 | Neither manual gives storage capacity |

All eight cited pages belonged to the relevant page sets. Those citations covered eight of ten required pages, with mean per-question coverage of 87.5% and six complete sets out of eight. This measures **page relevance**. The Orion chart answer was unsupported despite citing the right page. The model repeated a value from an example in the generation instructions. The example was removed. Atlas also illustrates a retrieval miss, while Orion’s cross-page failure occurred even though both pages reached the generator.

## Later development checks

At `6f334d8`, [Atlas only](../benchmark/development-run.json), the updated local generator returned the correct extension and identified the middle bar. It dropped units on both intervals and still omitted the default profile. The new visual and BM25 fusion recovered both required pages at k=2, but put an unrelated page above the chart. Its Recall@1 was .625 and Recall@2 was 1.0. The later run uses raster caching and an extra retrieval method from the original six-way comparison. No new held-out result is claimed.

[Delta](../benchmark/probes.jsonl) contains two additional English development probes with labels derived from the synthetic drawing code. These probes have no independent human review and are excluded from v1. In the [recorded probe run](../benchmark/probes-run.json), embedded-text methods returned nothing. OCR, direct vision and visual fusion ranked the correct page first on both probes. Direct image generation read **RIVER** and identified **Buffer** after Sensor. Two clean raster pages say little about noisy scans, complex diagrams or OCR accuracy.

## Reproduce

From the root after [setup](../README.md#run-locally), run the first two commands offline. The final commands require [local inference](architecture.md#local-inference).

```sh
uv run --locked python scripts/evaluate.py
uv run --locked python scripts/score_audit.py
uv run --locked python scripts/evaluate.py --full --split development
uv run --locked python scripts/evaluate.py --full --split probes
```

For v1 the evaluator rebuilds the synthetic corpus in temporary storage. It defaults to development and BM25. Use `--output PATH` to preserve a run before repeating it. Otherwise it replaces `reports/generated/SPLIT.json`. Full v1 runs compare nine retrieval modes, recording answers for BM25 and direct vision. Use `--split held-out` or `--split all` only for a frozen comparison. To reproduce the original six modes, use a separate checkout of `1fd1df3` with the recorded model digests and run `uv run --locked python scripts/evaluate.py --full` there. That version scored both splits by default.

For the next independent test, use new manuals with varied layouts, more cases per modality and independently reviewed support for each claim. Freeze the evaluation before further tuning.
