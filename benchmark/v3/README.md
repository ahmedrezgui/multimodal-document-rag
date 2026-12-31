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
