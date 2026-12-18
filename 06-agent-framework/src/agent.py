"""Order-fulfillment policy agent (M1-M2).

Logged as a code-based MLflow model: the notebook calls
mlflow.langchain.log_model(lc_model="agent.py", ...), so this file is what gets deployed.
Everything configurable comes from environment variables, not from the code.
"""
import os
import uuid

import mlflow
from mlflow.pyfunc import ResponsesAgent
from mlflow.types.responses import ResponsesAgentRequest, ResponsesAgentResponse, to_chat_completions_input
from databricks_langchain import ChatDatabricks, UCFunctionToolkit, VectorSearchRetrieverTool
from langgraph.prebuilt import create_react_agent

CATALOG = os.environ.get("CATALOG", "tiger_space")
SCHEMA = os.environ.get("SCHEMA", "agents")
LLM_ENDPOINT = os.environ.get("LLM_ENDPOINT", "databricks-meta-llama-3-3-70b-instruct")
VS_INDEX = os.environ.get("VS_INDEX", "tiger_space.rag.chunks_100_20_index")
# Swapped to a broken copy in M4 to create a fault for tracing.
RETURN_FN = os.environ.get("RETURN_WINDOW_FN", f"{CATALOG}.{SCHEMA}.return_window_days")

SYSTEM_PROMPT = (
    "You are an order-fulfillment policy assistant. "
    "For return-window questions, call return_window_days with the region and category. "
    "For policy facts (SLA, shipping fees, backorders, SKU codes), call search_policy. "
    "Answer general questions directly without a tool. "
    "If the tools do not contain the answer, say you do not know. Name the source doc_id you used."
)

llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0)

# M1: Unity Catalog function as a tool
uc_tools = UCFunctionToolkit(function_names=[RETURN_FN]).tools

# M2: vector search retriever as a second tool
search_tool = VectorSearchRetrieverTool(
    index_name=VS_INDEX,
    tool_name="search_policy",
    tool_description=(
        "Search the order-fulfillment policy documents: fulfillment SLAs, return policies, "
        "shipping fees, partial shipments, and SKU codes. Returns doc_id and text."
    ),
    num_results=3,
    columns=["doc_id", "chunk_text"],
)

AGENT = create_react_agent(llm, uc_tools + [search_tool], prompt=SYSTEM_PROMPT)


# M5: serving wrapper. Agent Framework deploys only standard agent signatures, so the
# LangGraph graph is exposed through the ResponsesAgent interface for Model Serving.
class OrderPolicyAgent(ResponsesAgent):
    def predict(self, request: ResponsesAgentRequest) -> ResponsesAgentResponse:
        messages = to_chat_completions_input(request.input)
        out = AGENT.invoke({"messages": messages})
        text = out["messages"][-1].content
        return ResponsesAgentResponse(
            output=[self.create_text_output_item(text=text, id=str(uuid.uuid4()))]
        )


mlflow.models.set_model(OrderPolicyAgent())
