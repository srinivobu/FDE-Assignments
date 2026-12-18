# 5. Databricks Apps

Checklist (see guide Section 5):

- [x] D1. Minimal app (Streamlit or Gradio) that queries a SQL warehouse; no hardcoded credentials
- [x] D2. Front-end for Genie or RAG: question in, answer out
- [x] D3. Model-serving integration with graceful failure/timeout handling in the UI
- [ ] D4. Access control: two users with different UC permissions see different data (blocked: needs a second workspace user and the `sql` user-authorization scope; see Results log)
- [x] D5. Live iteration: three incremental changes (filter, chart, export), redeploy and validate each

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
3. For the D5 steps, deploy each snapshot in order. Either copy each version over `app.py` and redeploy, or leave `app.py` alone and override the run command per deployment (`streamlit run versions/v1_baseline.py`, then v2, v3), finishing with a normal deploy of `app.py` (= v4). The Results log run used the command override.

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

Run on 2026-12-18 against app `order-fulfillment-app` (URL `https://order-fulfillment-app-7405613555280074.14.azure.databricksapps.com`).

App resources: `sql-warehouse` (genie-serverless-warehouse, CAN_USE), `genie-space` (G1 Order Fulfillment, CAN_RUN), `llm-endpoint` (databricks-meta-llama-3-3-70b-instruct, CAN_QUERY), plus SELECT on the four `tiger_space.order_fulfillment` tables (`orders`, `fulfillment_items`, `customers`, `products`). Linking the tables as resources gave the app service principal USE CATALOG, USE SCHEMA and SELECT. All of these were checked with SHOW GRANTS.

How it was tested: every deploy was checked through the Apps API (deployment state, app state, app logs). The tab logic was checked by running the app's own helper code (`run_sql`, `with_timeout`, the filter, chart and CSV expressions) in a notebook session against the same warehouse, Genie space and endpoint, under the developer's identity. The pages were not opened in a browser, so the rendered UI was not checked by eye.

- D1: Pass. The Orders query returned 28 rows (4 regions x 7 statuses) in 1.9s. Totals of 2,800,000 orders and 4,347,680,603.65 revenue match a direct query on the table. A scan of all files in `src/` found no tokens, passwords or secrets. The warehouse, Genie space and endpoint come from app resources through `valueFrom`.
- D2: Pass, with one timeout risk. Q1 "total order amount by product category for orders in 2026, top 5" took 33.4s and joined `fulfillment_items`, `orders` and `products`. The answer was electronics 1,129,670,586.08, home 450,101,413.88, sports 309,295,480.42, clothing 159,523,379.07, other 77,535,740.86, an exact match with an independent SQL query. Q2 "orders per customer segment delivered in 2026" took 18.5s and joined `orders` and `customers`: standard 699,856, premium 290,423, vip 92,724, wholesale 81,691. Genie also asked whether to match status exactly. Risk: Q1 ran on a cold warehouse and took longer than the app's `TIMEOUT_S = 30`, so the app would have shown its timeout warning. Raising the timeout to about 60s would avoid this.
- D3 (timeout and failure handling, including how you triggered them): Pass. Each case used the app's `with_timeout` and exception handlers.
  - Normal: "What is a partial shipment?" was answered in 0.8s.
  - Failure, triggered by pointing at a non-existent endpoint `does-not-exist-endpoint`: the handler showed "The model endpoint is unavailable right now." with the API error ("endpoint does not exist") under Details.
  - Timeout, triggered by lowering the timeout to 0.5s: the handler showed "The model endpoint did not respond within 0.5s. Please retry." after 0.5s, with no hang.
- D4 (row counts for each user): Not run, blocked. The workspace has one user (`vasu1585@gmail.com`), and the app's user-token scopes are only `iam.access-control:read` and `iam.current-user:read`, with no `sql` scope. `USE_USER_AUTH` is still `"false"`. To finish D4: add a second user, add the `sql` user-authorization scope to the app, set `USE_USER_AUTH: "true"` and redeploy, then record the Orders row count for each user under the G3 row-level rules.
- D5 step 1 / 2 / 3 / 4: Pass. Each step was deployed from `src/`. Steps 1 to 3 overrode the deployment command (`streamlit run versions/vN_*.py`) so `app.py` was not edited. Step 4 was a normal deploy of `app.py` (= v4) with no override. Every deployment ended SUCCEEDED, the app was RUNNING after each, and the logs show no errors.
  - Step 1, v1_baseline (deployment `01f1fb19062b119d845693005bcad52b`): the Orders table loads with 28 rows. The Genie and policy tabs were checked as in D2 and D3.
  - Step 2, v2_filter (`01f1fb191d09150dafb7e995add5b273`): the dropdown lists All, APAC, EU, LATAM, NA. All shows 28 rows; each region shows 7 rows, all from that region only.
  - Step 3, v3_chart (`01f1fb192de81eafbcf0ffd36969eb5f`): 7 bars per selection, and the chart total equals the table total and an independent SQL sum for every selection. All 4,347,680,603.65; APAC 825,855,360.07; EU 1,255,457,394.66; LATAM 441,672,064.17; NA 1,824,695,784.75.
  - Step 4, v4_export (`01f1fb19411012418d6ccafe613bcc8c`): the exported CSV row count equals the table for every selection (All 28, each region 7). Columns are region, order_status, orders, revenue.
