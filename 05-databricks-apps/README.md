# 5. Databricks Apps

Checklist (see guide Section 5):

- [ ] D1. Minimal app (Streamlit or Gradio) that queries a SQL warehouse; no hardcoded credentials
- [ ] D2. Front-end for Genie or RAG: question in, answer out
- [ ] D3. Model-serving integration with graceful failure/timeout handling in the UI
- [ ] D4. Access control: two users with different UC permissions see different data
- [ ] D5. Live iteration: three incremental changes (filter, chart, export), redeploy and validate each

## Files

- `src/app.py` - Streamlit app with three tabs: Orders (D1), Ask Genie (D2), Policy assistant (D3). This is the final version (v4).
- `src/app.yaml` - run command and environment. Values come from app resources, so nothing is hardcoded.
- `src/requirements.txt` - Python dependencies.
- `src/versions/` - snapshots for D5, one per deploy:
  - `v1_baseline.py` - D1 to D3 only
  - `v2_filter.py` - adds a region filter
  - `v3_chart.py` - adds a revenue-by-status bar chart
  - `v4_export.py` - adds CSV export (same as `app.py`)

## Setup

1. Create the app in your workspace and attach these resources. The resource keys must match `valueFrom` in `app.yaml`:
   - `sql-warehouse`: a SQL warehouse that can read `tiger_space.order_fulfillment.orders`
   - `genie-space`: the G1 Order Fulfillment Genie space
   - `llm-endpoint`: a chat model serving endpoint, e.g. `databricks-meta-llama-3-3-70b-instruct`
2. Upload the `src/` contents (`app.py`, `app.yaml`, `requirements.txt`) and deploy.
3. Use `versions/v1_baseline.py` as `app.py` for the first deploy, then copy each later version over `app.py` and redeploy for the D5 steps.

## D4: access control test

Set `USE_USER_AUTH` to `"true"` in `app.yaml` and redeploy. The app then uses each signed-in user's token, so Unity Catalog permissions are checked per user. This requires the app's user-authorization scopes to be configured in your workspace. Check the Orders tab as two users with different row-level access (the G3 setup) and record the row counts for each.

## D5: change log and validation

| Step | Snapshot | Change | How to validate after redeploy |
|---|---|---|---|
| 1 | `v1_baseline.py` | Orders table, Genie tab, policy tab | Orders table loads; Genie and policy tabs answer or show a handled error |
| 2 | `v2_filter.py` | Region dropdown filters the table | Choosing a region shows only that region's rows; "All" shows every row |
| 3 | `v3_chart.py` | Revenue by order status chart | Chart totals match the table for the selected region |
| 4 | `v4_export.py` | CSV export button | Downloaded CSV row count matches the table on screen |

## Results log

Not run yet. Record the deploy outcome for each D-item and each D5 step here.

- D1: _pending_
- D2: _pending_
- D3 (timeout and failure handling, including how you triggered them): _pending_
- D4 (row counts for each user): _pending_
- D5 step 1 / 2 / 3 / 4: _pending_
