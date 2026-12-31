# Energy reports · v3

This page-retrieval benchmark has **90 distinct human-reviewed questions** across 38 physical pages. Each question uses the language of its report. The [source manifest](sources.json) pins the PDF bytes, revision, publisher, rights statement, split and reviewed label digest. Each document has its own UTF-8 JSONL file.

| Local filename | Publisher and original PDF | Edition | Language | Questions | Split |
| --- | --- | --- | --- | ---: | --- |
| `sdes.pdf` | SDES, [Bilan énergétique de la France en 2024](https://www.statistiques.developpement-durable.gouv.fr/media/8401/download?inline=) | June 2025 revision of provisional data | French | [20](sdes.jsonl) | Development |
| `irena.pdf` | IRENA, [Renewable power generation costs in 2024, Arabic executive summary](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2025/Jul/IRENA_TEC_RPGC_in_2024_Summary_2025_AR.pdf) | July 2025 | Arabic | [30](irena.jsonl) | Development |
| `fit.pdf` | DESNZ, [Feed-in Tariff load factor analysis](https://assets.publishing.service.gov.uk/media/69403a8a6a12691d4849200c/Feed-in_Tariff_load_factor_analysis_2024-25.pdf) | 18 December 2025 | English | [20](fit.jsonl) | Held out |
| `uk.pdf` | DESNZ, [Regional renewable electricity in 2024](https://assets.publishing.service.gov.uk/media/68da6dc6ef1c2f72bc1e4b72/Regional_renewable_electricity_in_2024.pdf) | 30 September 2025 | English | [20](uk.jsonl) | Held out |

Download only the PDFs for the desired split and save them unchanged under `data/energy-v3/` with the filenames above. Total size is about 5.38 MB. The local reports are excluded from Git. Stop on a hash mismatch and verify the revision before making any comparison. A changed source or corrected label needs a new version.

## Attribution

- Service des données et études statistiques (SDES), provisional 2024 energy balance, updated June 2025. See the [SDES open licence terms](https://www.statistiques.developpement-durable.gouv.fr/mentions-legales).
- © IRENA 2025, International Renewable Energy Agency, Abu Dhabi. See the [reproduction terms on physical page 2](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2025/Jul/IRENA_TEC_RPGC_in_2024_Summary_2025_AR.pdf#page=2). This is the publisher's Arabic translation. Third-party photographs remain subject to their own rights.
- UK Department for Energy Security and Net Zero (DESNZ), Energy Trends. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), © Crown copyright 2025, except where otherwise stated.

The project distributes original annotations and source links. The project license does not change the publishers' terms.

## Evaluation design

The 39 text, 23 chart, 10 table, two diagram and eight cross-page questions require specific physical pages. Eight more questions have no answer in the assigned report. References include units and relevant time periods. Some figures repeat information found elsewhere. Questions about specific charts or tables require the named exhibit. Cross-page cases require all listed pages.

The two UK reports stay together because they share a publication series. No translation of any question appears in another split. Language, document length, publisher and split are confounded. Use [v2](../v2/README.md) to compare translated questions on the same evidence. Here the target is retrieval within a selected report. Human review covers the questions, expected answers and page references. No independent second annotation or agreement score is available.

## Recorded results

**Hybrid search retrieved complete evidence for 29 of 36 answerable UK questions.** It covered all 17 text questions, seven of ten charts, five of six tables and none of the three cross-page questions. BM25 finished one question behind overall and had the lowest median latency. Two reports from one series give limited evidence about the size or stability of that difference.

| Held-out method | Recall@1 | Recall@2 | MRR@2 | nDCG@2 | Complete@2 | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | .5278 | .8194 | .7083 | .7201 | 28/36 | 0.24 | 0.47 |
| MiniLM | .5139 | .8056 | .6944 | .7093 | 28/36 | 482.97 | 549.96 |
| Hybrid rank fusion | .5972 | .8472 | .7639 | .7644 | 29/36 | 467.83 | 585.43 |
| Hybrid with lexical reranking | .6806 | .7361 | .7500 | .7250 | 25/36 | 470.88 | 540.85 |

[Page metrics](../../src/document_intelligence/metrics.py) give each answerable question equal weight. Recall@2 gives half credit for one of two required pages. **Complete@2** counts a success only when the first two results contain every required page. MRR measures the first relevant rank and nDCG uses binary page relevance. All 40 UK queries contribute to latency, including four unanswerable cases. These text retrieval runs measure page location only. They cannot establish chart comprehension, answer correctness or abstention quality.

| Development method | French Recall@2 | French Complete@2 | Arabic Recall@2 | Arabic Complete@2 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | .8889 | 16/18 | .8929 | 24/28 |
| MiniLM | .7500 | 13/18 | .1607 | 4/28 |
| Hybrid rank fusion | .8889 | 16/18 | .4464 | 12/28 |
| Hybrid with lexical reranking | .7500 | 13/18 | .7143 | 19/28 |

![Folio showing Arabic retrieval scores and complete evidence counts by question type](../../docs/energy.png)

### What went wrong

- On `fit-18`, MiniLM ranked pages 7 and 3. Hybrid kept the installation count on page 7 but replaced page 3 with page 6, losing the median load factor. The first hit alone gives both methods perfect reciprocal rank.
- All four methods missed the wind chart axes on page 4 for `fit-09` and the hydro table on page 9 for `uk-15`. Reranking raised average Recall@1 but reduced the number of complete sets by four relative to fusion.
- On the Arabic report, BM25 found four of four table pages and MiniLM found zero. Fusion recovered those four, but completed only four of 13 text questions compared with 12 for BM25. Neither cross-page question had complete evidence under any method. Embedded text can contain glyph names in place of chart numerals, including on page 10. These results cannot separate extraction issues, lexical overlap and embedding quality.

### Reproduce

Inspect the [360 rankings](rankings.jsonl) and [dashboard snapshot](../../dashboard/src/energy.json) without downloading PDFs or weights. After [setup](../../README.md#run-locally), run `uv run --locked pytest tests/test_energy_results.py` to recompute the displayed metrics from page IDs and timings.

For a fresh run, save the listed PDFs locally. The CPU baseline needs only the two development reports.

```sh
uv run --locked python scripts/evaluate.py --split energy-dev --output reports/generated/energy-bm25.json
```

For the four-method comparison, configure [local inference](../../docs/architecture.md#local-inference) with the recorded MiniLM digest. Use the same fixed settings across splits. Keep future tuning on development data and reserve fresh documents for a new independent test.

```sh
uv run --locked python scripts/evaluate.py --split energy-dev --text
uv run --locked python scripts/evaluate.py --split energy-test --text
uv run --locked python scripts/energy_summary.py
```

The exporter checks `energy-dev.json` and `energy-test.json` under `reports/generated/` and writes `energy.json` and `energy-rankings.jsonl` there. The dashboard reads the committed snapshot. Rerunning the experiment leaves it unchanged.

### Measurement conditions

Both splits used commit `3c643da`, Windows 11, Python 3.12.8, an i7-11370H, 16 GiB RAM, an RTX 3050 Ti Laptop with 4 GiB VRAM and Ollama 0.40.22. [Ranking methods](../../docs/architecture.md) used 800-character chunks, up to two distinct pages and document-local indexes. Hybrid and reranked runs reused stored vectors. Each query ran once per method after indexing, including query embedding where applicable. Median and nearest-rank p95 exclude ingestion, indexing, browser requests and generation.

Across both splits, Ollama reported 29,994 indexing tokens and 11,139 query tokens. Peak sampled Python parent RSS was 67.36 MiB, excluding workers, the model server and GPU memory. There were no provider charges. The snapshot includes per-document build times, dependency versions, seed and hashes.
