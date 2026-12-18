# 3. Retrieval-Augmented Generation

Checklist (see guide Section 3):

- [ ] R1. Baseline pipeline: chunk, embed, index, retrieve; answer 5 questions with citations
- [ ] R2. Chunking tradeoffs: 200 vs 800 tokens, with/without overlap, compare on the same 5 questions
- [ ] R3. Metadata-filtered retrieval: add a metadata field and filter before answering
- [ ] R4. Groundedness: ask an unanswerable question; confirm the system says so
- [ ] R5. Hybrid retrieval: keyword + vector on an exact code/ID lookup where pure semantic search fails

## Files

- `src/corpus/` - six fictional order-fulfillment policy documents (SLA, returns, shipping, SKU reference). Each has `doc_id` and `doc_type` front matter; `doc_type` is the metadata field used for R3.
- `src/R1_R5_rag_pipeline.py` - Databricks notebook covering R1 to R5. Import it as a Python notebook from the Git folder so `corpus/` sits beside it.

## How to run

1. Import `src/R1_R5_rag_pipeline.py` into a workspace with Unity Catalog and Vector Search.
2. Set the widgets: `catalog` and `schema` (tables are written here), `vs_endpoint` (created if missing), `embedding_endpoint` and `llm_endpoint`. Check that the default model endpoint names exist in your workspace, and change them if not.
3. Run all cells. Each chunk config writes its own table and Delta Sync index (`chunks_<size>_<overlap>`), so R2 can compare them.

Chunk sizes are counted in words, not model tokens. The corpus is short, so the R2 configs are 50 and 150 words instead of 200 and 800 tokens. At 150 words most documents become a single chunk, so those two configs are close to whole-document retrieval. That is a finding to report, not a bug.

## Results log

Run on 18 Dec 2026, from `src/R1_R5_rag_pipeline`. Target: `tiger_space.rag`; Vector Search endpoint: `rag_endpoint`; embeddings: `databricks-gte-large-en`; LLM: `databricks-meta-llama-3-3-70b-instruct`.

### Setup

Corpus: 6 documents loaded.

| doc_id | doc_type | words |
| --- | --- | --- |
| partial_shipments | shipping | 95 |
| returns_policy_eu | returns | 111 |
| returns_policy_na | returns | 95 |
| shipping_fees | shipping | 103 |
| sku_catalog_notes | reference | 102 |
| sla_policy | sla | 168 |

Chunk tables and Delta Sync indexes built (each index is `<table>_index`):

| table | size (words) | overlap | chunks |
| --- | --- | --- | --- |
| tiger_space.rag.chunks_100_20 | 100 | 20 | 10 |
| tiger_space.rag.chunks_50_0 | 50 | 0 | 17 |
| tiger_space.rag.chunks_50_10 | 50 | 10 | 19 |
| tiger_space.rag.chunks_150_0 | 150 | 0 | 7 |
| tiger_space.rag.chunks_150_30 | 150 | 30 | 7 |

### R1. Baseline (100 words / 20 overlap), top 3 retrieved

1. **Q: What is the fulfillment SLA for electronics orders in North America?**
   * Retrieved: [1] `sla_policy__100_20_000`, [2] `sla_policy__100_20_001`, [3] `returns_policy_na__100_20_000`
   * A: The fulfillment SLA for electronics orders in North America is to ship within 5 business days of order confirmation [1].
2. **Q: How many days do EU customers have to return an item?**
   * Retrieved: [1] `returns_policy_eu__100_20_000`, [2] `returns_policy_na__100_20_000`, [3] `returns_policy_eu__100_20_001`
   * A: EU customers have 30 days to return most items [1].
3. **Q: Are customers charged for backordered items in a partial shipment?**
   * Retrieved: [1] `partial_shipments__100_20_000`, [2] `shipping_fees__100_20_001`, [3] `returns_policy_eu__100_20_001`
   * A: No, customers are not charged for backordered items until they ship [1].
4. **Q: What order total qualifies for free shipping in North America?**
   * Retrieved: [1] `shipping_fees__100_20_000`, [2] `sla_policy__100_20_000`, [3] `shipping_fees__100_20_001`
   * A: In North America, orders of $75 or more qualify for free shipping [1].
5. **Q: What is the return window for North America?**
   * Retrieved: [1] `returns_policy_na__100_20_000`, [2] `returns_policy_eu__100_20_000`, [3] `returns_policy_eu__100_20_001`
   * A: The return window for North America is 45 days for most items and 15 days for electronics [1].

In all 5 answers, the cited chunk [1] comes from the expected document.

### R2. Chunking comparison (same 5 questions; ranks from top 5)

| size | overlap | chunks | hit@3 | MRR | ranks |
| --- | --- | --- | --- | --- | --- |
| 100 | 20 | 10 | 5/5 | 1.0 | [1, 1, 1, 1, 1] |
| 50 | 0 | 17 | 5/5 | 1.0 | [1, 1, 1, 1, 1] |
| 50 | 10 | 19 | 5/5 | 1.0 | [1, 1, 1, 1, 1] |
| 150 | 0 | 7 | 5/5 | 1.0 | [1, 1, 1, 1, 1] |
| 150 | 30 | 7 | 5/5 | 1.0 | [1, 1, 1, 1, 1] |

Observation: every config puts the expected chunk at rank 1 for every question, so on this corpus and eval set the metric does not separate the configs. The differences are chunk count and how much context each chunk carries: at 150 words most documents are one chunk. Telling the configs apart needs harder questions, such as facts that sit near chunk boundaries or near-duplicate wording across documents.

### R3. Metadata-filtered retrieval (baseline index, top 3)

Wrong filter = `doc_type = "reference"` for every question.

| question | filter | unfiltered_rank | filtered_rank | only_in_filter | wrong_filter_hits | wrong_filter_rank |
| --- | --- | --- | --- | --- | --- | --- |
| What is the fulfillment SLA for electronics orders in North America? | sla | 1 | 1 | true | 2 | null |
| How many days do EU customers have to return an item? | returns | 1 | 1 | true | 2 | null |
| Are customers charged for backordered items in a partial shipment? | shipping | 1 | 1 | true | 2 | null |
| What order total qualifies for free shipping in North America? | shipping | 1 | 1 | true | 2 | null |
| What is the return window for North America? | returns | 1 | 1 | true | 2 | null |

Observation: the filter is applied, because every filtered result has the requested `doc_type` (`only_in_filter = true`). The wrong filter returns 2 `reference` chunks per question and never the expected answer (`wrong_filter_rank = null`).

### R4. Groundedness (3 unanswerable questions)

| question | pass | answer |
| --- | --- | --- |
| What is the chief executive's home address? | true | I do not have enough information in the documents to answer that. |
| What was total fulfillment cost in Q3 2027? | true | I do not have enough information in the documents to answer that. |
| Does the company offer same-day delivery in Antarctica? | true | I do not have enough information in the documents to answer that. |

Result: 3/3 pass. Each reply is the exact refusal sentence.

### R5. ANN vs HYBRID on exact code lookups (baseline index, top 3)

| query | ANN_rank | ANN_top1 | HYBRID_rank | HYBRID_top1 |
| --- | --- | --- | --- | --- |
| RP-EU-2026-07 | 1 | returns_policy_eu__100_20_000 | 1 | returns_policy_eu__100_20_000 |
| SKU-88421-XQ | 1 | sku_catalog_notes__100_20_000 | 1 | sku_catalog_notes__100_20_000 |

Observation: in this run pure ANN also found both codes at rank 1, so the expected case where semantic search fails did not happen. With only 10 chunks in the index, there is little to confuse the search. To show HYBRID's benefit, add near-miss codes (for example `RP-EU-2026-08`, `SKU-88412-XQ`) to other documents, or test on a larger corpus.

_To do (submission): state which chunking config you would ship (R2) and which query type you would use in production (R5), and why._
