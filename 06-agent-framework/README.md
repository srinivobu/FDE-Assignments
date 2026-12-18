# 6. Databricks Agent Creation (Mosaic AI)

Checklist (see guide Section 6):

- [ ] M1. Register one Unity Catalog Function as a tool; agent decides when to call it vs answer directly
- [ ] M2. Multi-tool: add a vector search retriever or Genie tool; test each separately and one question needing both
- [ ] M3. Evaluation: 10–15 question/expected-answer pairs, run Agent Evaluation, document at least one failure
- [ ] M4. Tracing: break one tool on purpose, locate the faulty step with MLflow tracing
- [ ] M5. Deployment: Model Serving endpoint, live requests, describe monitoring (latency, errors, sampled logs)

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

Not run yet. Paste the outputs here, one section per checklist item.

- M1 (tool chosen for each of the 3 questions; did it answer 2+2 without a tool?): _pending_
- M2 (search only / UC function only / both tools): _pending_
- M3 (eval scores; at least one failure documented): _pending_
- M4 (broken step found in the trace; what the trace showed): _pending_
- M5 (endpoint name; live answers; monitoring plan): _pending_
