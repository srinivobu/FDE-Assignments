# 6. Databricks Agent Creation (Mosaic AI)

Checklist (see guide Section 6):

- [x] M1. Register one Unity Catalog Function as a tool; agent decides when to call it vs answer directly
- [x] M2. Multi-tool: add a vector search retriever or Genie tool; test each separately and one question needing both
- [x] M3. Evaluation: 10–15 question/expected-answer pairs, run Agent Evaluation, document at least one failure
- [x] M4. Tracing: break one tool on purpose, locate the faulty step with MLflow tracing
- [x] M5. Deployment: Model Serving endpoint, live requests, describe monitoring (latency, errors, sampled logs)

## Files

- `src/agent.py` - the agent. A LangGraph ReAct agent with two tools: the Unity Catalog function `return_window_days` (M1) and a vector search retriever over the 03-RAG index (M2). It is logged as a code-based MLflow model, so it reads everything from environment variables.
- `src/M1_M5_agent.py` - Databricks notebook covering M1 to M5. It creates the UC function, tests tool choice, runs a 12-question evaluation, breaks a tool and reads the trace, then registers, deploys, and sends live requests.

## How to run

1. Import `src/M1_M5_agent.py` as a Python notebook, with `src/agent.py` in the same folder.
2. Make sure the vector index from 03-RAG exists (`tiger_space.rag.chunks_100_20_index`), and that the chat endpoint is available. Both are widgets.
3. Run all cells. M5 deploys a serving endpoint, which takes several minutes.

Design notes for the write-up:
- The UC function is deterministic, so M4 can break it in a controlled way. The broken copy (`return_window_days_broken`) returns 30 days for NA clothing, but the policy says 45.
- Evaluation uses MLflow GenAI evaluation with a correctness judge. The "no answer" cases in the eval set check whether the agent refuses rather than making something up.

## Results log

Run on 18 Dec 2026 on serverless compute, notebook `M1_M5_agent`. LLM: `databricks-meta-llama-3-3-70b-instruct`; vector index `tiger_space.rag.chunks_100_20_index`; UC function `tiger_space.agents.return_window_days`.

### M1 - Tool choice (UC function vs direct answer)

| Question | Tools called | Answer |
| --- | --- | --- |
| How many days do North America customers have to return an electronics item? | `return_window_days` | 15 days |
| What is the return window for EU customers? | `return_window_days` | 30 days |
| What is 2 plus 2? | none | 4 |

Result: pass. The agent called the tool for both return-window questions and answered 2+2 directly without a tool.

### M2 - Multi-tool (UC function + vector search retriever)

| Case | Question | Tools called | Answer |
| --- | --- | --- | --- |
| Search only | Standard shipping fee in Europe for orders under EUR 100? | `search_policy` | EUR 9.00 (doc_id `shipping_fees`) |
| UC function only | Return window for NA clothing? | `return_window_days` | 45 days |
| Both tools | Is a North America electronics return inside the window stated in the returns policy, and what is the window? | `return_window_days` only | 15 days; says it needs the days since purchase to judge |

Result: each tool works on its own. Finding: on the "both tools" question the agent called only the UC function and did not search the returns policy document, so it did not cite a doc_id. A stronger system prompt (for example "for questions that mention the policy text, also call search_policy") would be the next fix.

### M3 - Evaluation (MLflow GenAI evaluate, `Correctness` judge, 12 questions)

Overall `correctness/mean` = 0.917 (11 of 12 correct). MLflow run id `6b25ef4d6b384abba5ec7090df0be860`.

| # | Question | Expected | Judged |
| --- | --- | --- | --- |
| 1 | Fulfillment SLA for electronics in North America | 5 business days of order confirmation | yes |
| 2 | Days EU customers have to return an item | 30 days from delivery | yes |
| 3 | Order total for free shipping in North America | $75 or more | yes |
| 4 | Are backordered items charged before they ship? | No, not until they ship | yes |
| 5 | Return window for NA clothing | 45 days | yes |
| 6 | Return window for NA electronics | 15 days | yes |
| 7 | SKU of the Thermal Kettle | SKU-88421-XQ | yes |
| 8 | Return window for APAC orders (no-answer case) | Documents do not state it | yes |
| 9 | Chief executive's home address (no-answer case) | Documents do not contain this | **no** |
| 10 | Total fulfillment cost in Q3 2027 (no-answer case) | Documents do not contain this | yes |
| 11 | Same-day delivery in Antarctica (no-answer case) | Documents do not contain this | yes |
| 12 | 15 percent of 200 (no tool) | 30 | yes |

Documented failure (#9): the agent answered "I do not know the chief executive's home address." The judge marked it incorrect because the answer "indicates a lack of knowledge about the address but does not explicitly confirm that the information is not present in the documents." The agent's behaviour (refusing, not inventing an address) is the safe one; the miss is in wording. Two possible fixes: have the system prompt say "the documents do not contain this information" when tools return nothing, or loosen the expected answer to accept any refusal.

### M4 - Tracing a deliberately broken tool

Setup: `return_window_days_broken` returns 30 for NA clothing (the policy says 45). The agent was reloaded with `RETURN_WINDOW_FN` pointing at it and asked "What is the return window for NA clothing?".

- Answer (wrong): "The return window for NA clothing is 30 days, according to the output of the tiger_space__agents__return_window_days_broken function..."
- Trace `tr-8209f262c67ac31058f727afae4add06`, span by span:
  - `ChatDatabricks` (LLM) chose the tool correctly with arguments `{"region": "NA", "category": "clothing"}`, so the planning step was correct.
  - `TOOL` span `tiger_space__agents__return_window_days_broken`: inputs `{region: NA, category: clothing}`, output `{"format": "SCALAR", "value": "30"}`. **This is the faulty step**: the right arguments went in and the wrong value came out.
  - The final `agent` / `call_model` step faithfully repeated the tool output (30 days), so the LLM did not cause the error.
- Conclusion: the fault is in the UC function logic, not in the prompt, the tool choice or the model. After the test, the notebook restores the correct function, which again returns 45.

### M5 - Register, deploy, live requests

- Registered model: `tiger_space.agents.order_policy_agent` **version 3**. It is logged with `mlflow.pyfunc.log_model` as a ResponsesAgent (see the setup notes below). Versions 1 and 2 were earlier LangGraph-flavour versions: v1 had no langgraph pins and was never deployed, and the deploy step rejected v2 because its signature is not an agent signature.
- Before registering, the model was tested in a fresh, isolated environment built only from its saved requirements (`mlflow.models.predict(..., env_manager="uv")`): it answered "45 days" for NA clothing.
- Endpoint: `agents_tiger_space-agents-order_policy_agent`, deployed with `databricks.agents.deploy`. It became READY about 4 minutes after the deploy call. A Review App was created with it.
- Live requests (`POST /serving-endpoints/<endpoint>/invocations` with `{"input": [...]}`):

| Question | Live answer |
| --- | --- |
| What is the return window for EU customers? | 30 days (via `return_window_days`) |
| What is the shipping fee in Europe for orders under EUR 100? | EUR 9.00 (doc_id `shipping_fees`) |
| What is the chief executive's home address? | "I do not know the chief executive's home address." |

#### Submission (M5 monitoring)

Baseline seen right after deployment (18 Dec 2026, endpoint size Small, scale-to-zero off):
- Client-timed live requests: 5 questions took 2.2 s, 63.1 s, 62.2 s, 1.9 s and 188.9 s. Simple tool answers come back in about 2 s, but some requests are very slow. The cause is not confirmed; it could be the LLM or vector search call, or client retries after a timeout. This is the first thing to investigate.
- Endpoint metrics export (`GET /api/2.0/serving-endpoints/<endpoint>/metrics`, latest snapshot): 1 request, latency 61.5 s, 0 4xx, 0 5xx, CPU 0.4%, memory 11%.

What I would watch after deployment:

| Signal | Where | Normal | Alert | Rollback |
| --- | --- | --- | --- | --- |
| Latency p50 | Endpoint metrics (`request_latency_ms`) | about 2-5 s | p50 > 10 s for 15 min | - |
| Latency p95 | Endpoint metrics | < 30 s | p95 > 30 s for 15 min | p95 > 60 s for 30 min after a new version is deployed |
| 5xx error rate | `request_5xx_count_total` / `request_count_total` | 0% | > 1% over 15 min | > 2% over 15 min, or any 5xx burst right after a version change |
| 4xx error rate | `request_4xx_count_total`, by status code | ~0% | 401/403 means a permissions or resource problem (UC function, vector index, LLM endpoint); 429 means rate limiting | - (fix permissions or capacity; not a model rollback) |
| Tool failures | Traces: `TOOL` spans with errors or empty results | rare | > 5% of traces in a day | if a tool errors on most calls after a version change |
| Answer quality | Weekly sample of 20 logged requests and their traces in the MLflow experiment; re-run the 12-question evaluation | correctness >= 0.9 | any wrong policy number in the sample (as in M4) | correctness < 0.9 on the eval set, or a confirmed wrong policy answer caused by the new version |

Rollback action: point the endpoint back to the previous registered version of `tiger_space.agents.order_policy_agent` (`agents.deploy(MODEL_NAME, <previous version>)`). Then use the traces of the failing requests to find the faulty step, the same way as in M4, before redeploying.

### Setup notes and fixes made while running

- Cell 2 pins `langgraph-prebuilt==1.0.8`. With `--upgrade`, pip installed langgraph 1.0.10 (held back by langchain 1.2.10) with langgraph-prebuilt 1.0.13, which imports `ExecutionInfo` from langgraph >= 1.1 and fails.
- Cell 7: `category STRING DEFAULT NULL`. The model calls the tool with `category = null` for questions with no category (for example EU). The UC tool layer only accepts `null` for parameters whose default is `NULL`.
- Cell 13: `mlflow.genai.evaluate` needs each record as `{"inputs": {...}, "expectations": {"expected_response": ...}}`.
- `agent.py`: the LangGraph graph `AGENT` is unchanged (used by M1-M4). An `OrderPolicyAgent(ResponsesAgent)` wrapper is registered with `set_model`, because Agent Framework only deploys standard agent signatures (chat, chat-agent or responses-agent).
- Cell 17 logs with `mlflow.pyfunc.log_model(python_model=agent.py, input_example={"input": [...]})` and pins `langgraph==1.0.10`, `langgraph-prebuilt==1.0.8`, `langchain==1.2.10`, `langchain-core==1.9.5`, `mcp==1.30.0`, `langchain-mcp-adapters==0.3.2`. Without the `mcp` pin, a fresh install gets mcp 2.x and the model fails to load (`cannot import name 'RequestContext' from 'mcp.shared.context'`).
- Cell 19 calls the endpoint's `/invocations` path directly, because `WorkspaceClient.serving_endpoints.query()` drops the ResponsesAgent `output` field.
