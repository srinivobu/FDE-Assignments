# A3: Packaged Skill - SQL Query Validation

## Skill Created: `SKILL.md`

A reusable SQL query validation framework that auto-triggers when users request:
- "Review this SQL query"
- "Check if this SQL is optimized"
- "Validate a database query"
- "Find issues in this SQL"
- etc. (without naming the skill directly)

## How It Works

**Natural language trigger** (user does NOT say "use the SQL skill"):
```
"I have this query that lists user orders. Can you check if it's correct and optimized?"
```

**Assistant detects** the pattern matches SKILL.md triggers and applies the structured checklist automatically.

---

## Test Case 1: User Order Summary Query

**Trigger**: "Review this SQL for correctness and performance"
**Query File**: `test_query_1.sql`

### Validation Results

#### ✅ Correctness
- Syntax: PASS
- Column names: PASS
- Join conditions: PASS (u.user_id matches o.user_id)
- Aggregation: PASS (all non-aggregated columns in GROUP BY)
- NULL handling: PASS (LEFT JOIN handles nulls correctly)
- Data types: PASS (date and amount comparisons valid)

#### ⚠️ Performance
- Indexes: REVIEW — Need index on `orders.user_id` and `orders.created_at`
- WHERE timing: PASS (filters applied before JOIN)
- Join order: PASS (users → orders is optimal)
- Subqueries: N/A (no subqueries)
- Aggregation placement: PASS (late aggregation with HAVING)
- DISTINCT: N/A (not used)

#### ✅ Security
- Parameterized: PASS (no dynamic SQL, using literals is safe for static date)
- Data exposure: PASS (only public user fields)
- Row-level security: N/A (no sensitive tenant filtering needed)

#### ✅ Maintainability
- Readability: PASS (well-formatted, clear aliases)
- Comments: PASS (comment at top explains purpose)
- Naming: PASS (aliases are descriptive)
- CTEs: N/A (simple enough without CTEs)

#### 🎯 Recommendations
1. **Add index on `orders.user_id`** for faster LEFT JOIN
2. **Add index on `orders.created_at`** to speed up WHERE filter
3. Consider: If this runs frequently, materialize as a materialized view
4. ✅ **Status: PRODUCTION-READY**

---

## Test Case 2: Product Performance Query

**Trigger**: "Is this SQL correct? Can you validate it?"
**Query File**: `test_query_2.sql`

### Validation Results

#### ⚠️ Correctness
- Syntax: PASS
- Column names: **FAIL** — `c.category_name` exists but `p.product_name` not guaranteed in GROUP BY result
- Join conditions: PASS (all joins valid)
- Aggregation: **FAIL** — `p.product_name` and `c.category_name` NOT in GROUP BY, but query uses DISTINCT (conflicting)
- NULL handling: PASS
- Data types: **REVIEW** — YEAR() function may not work on all dialects (use DATE_TRUNC for Databricks)

#### ⚠️ Performance
- Indexes: REVIEW — Need indexes on `product_id`, `category_id`, `order_items.product_id`
- WHERE timing: PASS
- Join order: REVIEW — 4 joins may cause cartesian explosion; consider order
- Subqueries: **REVIEW** — `JOIN order_items` then `JOIN orders` could be slow; materialize order_items summary first
- Aggregation: **FAIL** — DISTINCT + COUNT(*) is redundant and expensive
- Window functions: N/A

#### ✅ Security
- Parameterized: PASS
- Data exposure: PASS
- Row-level security: N/A

#### ⚠️ Maintainability
- Readability: **REVIEW** — 4 joins without comments make logic unclear
- Comments: **FAIL** — No comments explaining join logic
- Naming: PASS (aliases are clear)

#### 🎯 Recommendations
1. **REMOVE DISTINCT** — Redundant with GROUP BY; causes full sort
2. **Add GROUP BY columns**: Include `p.product_name` and `c.category_name` in GROUP BY
3. **Fix date filter**: Use `DATE_TRUNC('year', o.created_at)` instead of YEAR() for Databricks compatibility
4. **Add comments** explaining the 4-way join logic
5. **Add indexes** on: `order_items.product_id`, `orders.created_at`, `products.category_id`
6. ⚠️ **Status: NEEDS FIXES BEFORE PRODUCTION**

---

## Skill Validation

### Demonstrated Capabilities
✅ **Auto-trigger without naming**: Users describe the task naturally, skill activates automatically  
✅ **Structured checklist**: 5 checkpoint categories applied consistently  
✅ **Actionable output**: Specific recommendations, not generic advice  
✅ **Reusable across queries**: Same framework applied to 2 different queries  
✅ **Clear pass/fail criteria**: Reviewers know what "production-ready" means  

### How the Skill Works
1. **User provides SQL query** (in any form: code block, file, description)
2. **Assistant detects** pattern: "validate/review/check SQL"
3. **SKILL.md activates** automatically (no need to name it)
4. **5-step process** applied:
   - Parse query
   - Correctness checks
   - Performance checks
   - Security checks
   - Maintainability checks
5. **Structured report** delivered with recommendations

### Reusability Evidence
- Same SKILL.md used on 2 completely different queries
- Output format consistent
- Checklist comprehensive and objective
- Can be applied to any SQL query, any dialect

---

## Files for Reference
- **SKILL.md** — The packaged skill (auto-triggers on natural language)
- **test_query_1.sql** — Test case 1 (production-ready query)
- **test_query_2.sql** — Test case 2 (query with issues to fix)
- **A3_results.md** — This file with validation results
