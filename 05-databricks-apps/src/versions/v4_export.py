import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import timedelta

import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import ChatMessage, ChatMessageRole
from databricks.sdk.service.sql import StatementState

# Everything configurable comes from the environment (set in app.yaml / app resources).
# No credentials live in this file.
WAREHOUSE_ID = os.environ.get("SQL_WAREHOUSE_ID", "")
GENIE_SPACE_ID = os.environ.get("GENIE_SPACE_ID", "")
LLM_ENDPOINT = os.environ.get("LLM_ENDPOINT", "")
USE_USER_AUTH = os.environ.get("USE_USER_AUTH", "false").lower() == "true"
TIMEOUT_S = 30
TABLE = "tiger_space.order_fulfillment.orders"

ORDERS_SQL = f"""
SELECT region, order_status, COUNT(*) AS orders, ROUND(SUM(order_amount), 2) AS revenue
FROM {TABLE}
GROUP BY region, order_status
ORDER BY region, order_status
"""


def client():
    """Use the app's service principal by default. With USE_USER_AUTH=true, use the signed-in
    user's token so Unity Catalog permissions are checked per user (D4)."""
    if USE_USER_AUTH:
        token = st.context.headers.get("X-Forwarded-Access-Token")
        if token:
            return WorkspaceClient(token=token, auth_type="pat")
        st.warning("User token not found; falling back to the app service principal.")
    return WorkspaceClient()


def run_sql(w, sql):
    if not WAREHOUSE_ID:
        raise RuntimeError("SQL_WAREHOUSE_ID is not set. Attach a SQL warehouse resource to the app.")
    resp = w.statement_execution.execute_statement(
        warehouse_id=WAREHOUSE_ID, statement=sql, wait_timeout="50s"
    )
    if resp.status.state != StatementState.SUCCEEDED:
        message = resp.status.error.message if resp.status.error else str(resp.status.state)
        raise RuntimeError(message)
    cols = [c.name for c in resp.manifest.schema.columns]
    return pd.DataFrame(resp.result.data_array or [], columns=cols)


def with_timeout(fn, *args):
    """Run fn with a hard timeout so a slow model endpoint cannot hang the page."""
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(fn, *args)
    try:
        return future.result(timeout=TIMEOUT_S)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


st.set_page_config(page_title="Order fulfillment", layout="wide")
st.title("Order fulfillment")

tab_orders, tab_genie, tab_policy = st.tabs(["Orders", "Ask Genie", "Policy assistant"])

# ---- D1: query a SQL warehouse and show the result -------------------------
with tab_orders:
    try:
        df = run_sql(client(), ORDERS_SQL)
        df["orders"] = pd.to_numeric(df["orders"])
        df["revenue"] = pd.to_numeric(df["revenue"])
        regions = ["All"] + sorted(df["region"].dropna().unique())
        region = st.selectbox("Region", regions)
        if region != "All":
            df = df[df["region"] == region]
        st.dataframe(df, use_container_width=True)
        st.subheader("Revenue by order status")
        chart = df.groupby("order_status", as_index=True)["revenue"].sum()
        st.bar_chart(chart)
        st.download_button(
            "Export CSV",
            data=df.to_csv(index=False),
            file_name="orders_export.csv",
            mime="text/csv",
        )
    except Exception as exc:
        st.error(f"Could not load orders: {exc}")

# ---- D2: question in, answer out (Genie) -----------------------------------
with tab_genie:
    question = st.text_input("Ask a question about orders", key="genie_q")
    if st.button("Ask Genie", disabled=not question):
        if not GENIE_SPACE_ID:
            st.error("GENIE_SPACE_ID is not set.")
        else:
            try:
                w = client()
                msg = with_timeout(
                    lambda: w.genie.start_conversation_and_wait(
                        space_id=GENIE_SPACE_ID,
                        content=question,
                        timeout=timedelta(seconds=TIMEOUT_S),
                    )
                )
                for item in msg.attachments or []:
                    if item.text and item.text.content:
                        st.write(item.text.content)
                    if item.query and item.query.query:
                        with st.expander("Generated SQL"):
                            st.code(item.query.query, language="sql")
            except FutureTimeout:
                st.warning(f"Genie did not answer within {TIMEOUT_S}s. Try again or narrow the question.")
            except Exception as exc:
                st.error("Genie could not answer this question.")
                with st.expander("Details"):
                    st.code(str(exc))

# ---- D3: model-serving endpoint with timeout and failure handling ----------
with tab_policy:
    policy_q = st.text_input("Ask a policy question", key="policy_q")
    if st.button("Ask policy assistant", disabled=not policy_q):
        if not LLM_ENDPOINT:
            st.error("LLM_ENDPOINT is not set.")
        else:
            try:
                w = client()
                resp = with_timeout(
                    lambda: w.serving_endpoints.query(
                        name=LLM_ENDPOINT,
                        messages=[
                            ChatMessage(role=ChatMessageRole.SYSTEM,
                                        content="Answer briefly about order fulfillment policy."),
                            ChatMessage(role=ChatMessageRole.USER, content=policy_q),
                        ],
                        max_tokens=300,
                        temperature=0,
                    )
                )
                st.write(resp.choices[0].message.content)
            except FutureTimeout:
                st.warning(f"The model endpoint did not respond within {TIMEOUT_S}s. Please retry.")
            except Exception as exc:
                st.error("The model endpoint is unavailable right now.")
                with st.expander("Details"):
                    st.code(str(exc))
