# Synthetic recorder corpus v1

Run `uv run --locked python scripts/build_corpus.py` from the repository root. The generator reads [two original fictional device records](corpus.json) and draws the tables and charts locally. It needs no external corpus, image or font download. There is no third-party document content. Generated PDFs and the SHA-256 manifest stay under `data/synthetic-v1/` and are excluded from Git. No separate redistribution license is granted here.

Each PDF has three physical pages numbered from one. Page 1 describes the default profile and export format, page 2 contains a table, and page 3 contains a raster chart without a text layer. These are synthetic fixtures. They do not establish performance on scans or real manuals.

[Question annotations](questions.jsonl) are provisional pending human review. Resolve each document key through the generated manifest and scope each question to that document. Listed pages have binary relevance 1 and other pages have relevance 0. Cross-page answers require both pages. A null answer with no relevant pages is an abstention case. Exclude those cases from retrieval recall and report abstention separately.

Atlas is the English development document. Orion is the French held-out document. Each split has five questions covering text, tables, cross-page evidence, a chart and an unanswerable case. Never tune on Orion. Language and split are confounded and both documents share a template, so this is a pipeline check only. There are no Arabic, OCR or diagram examples. Expand with independently sourced documents before making comparative claims.

Review each question against the rendered PDF, check that the answer is supported by all and only the listed pages, and confirm that abstention cases have no answer anywhere in that PDF. Record corrections and freeze a reviewed version before tuning.
