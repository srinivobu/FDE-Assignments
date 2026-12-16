# Databricks notebook source
# MAGIC %md
# MAGIC # G4: Follow up on delivered orders using the Genie API
# MAGIC Import as a Python notebook. Use the G1 Order Fulfillment space with
# MAGIC permission to run Genie and read orders. Copy the space ID from its URL.
# MAGIC Run through the widget cell, enter the ID, then run the remaining cells.

# COMMAND ----------

# MAGIC %pip install -q --upgrade databricks-sdk

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("space_id", "", "G1 Genie space ID")

# COMMAND ----------

from datetime import timedelta

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.dashboards import GenieMessage


def show_turn(question: str, message: GenieMessage) -> None:
    if not message.conversation_id or not message.message_id:
        raise ValueError("Genie did not return conversation and message IDs.")
    print(f"Question: {question}")
    print(f"Conversation: {message.conversation_id}\nMessage: {message.message_id}")
    queries = [
        item.query.query.strip()
        for item in message.attachments or []
        if item.query and item.query.query and item.query.query.strip()
    ]
    if not queries:
        raise ValueError("No SQL returned. Open the conversation to inspect Genie's response.")
    for sql in queries:
        print(f"Generated SQL:\n{sql}")


space_id = dbutils.widgets.get("space_id").strip()
if not space_id:
    raise ValueError("Enter the G1 Genie space ID in the widget.")

genie = WorkspaceClient().genie
timeout = timedelta(minutes=5)
question = "How many orders have order_status = 'delivered' across all dates?"
first = genie.start_conversation_and_wait(
    space_id=space_id, content=question, timeout=timeout
)
show_turn(question, first)

# COMMAND ----------

follow_up = "Break that count down by fulfillment region."
second = genie.create_message_and_wait(
    space_id=space_id,
    conversation_id=first.conversation_id,
    content=follow_up,
    timeout=timeout,
)
if second.conversation_id != first.conversation_id or second.message_id == first.message_id:
    raise RuntimeError("Expected a new message in the original conversation.")
show_turn(follow_up, second)

# COMMAND ----------

# MAGIC %md
# MAGIC **Submission:** Save both outputs showing the same conversation ID, different
# MAGIC message IDs and the generated SQL. The second question never mentions delivery.
# MAGIC Explain whether its SQL retained the delivered-order filter and grouped by
# MAGIC `orders.region`. Matching conversation IDs alone do not prove context was retained.
