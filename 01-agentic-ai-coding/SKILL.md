# SKILL.md: SQL Query Validation

## When to Use This Skill

**Triggers:** Any request matching these patterns:
- "Review this SQL query for..."
- "Check if this SQL is optimized"
- "Validate a database query"
- "Find issues in this SQL"
- "Is this query correct?"
- "SQL review / audit / check / validate"

**You should NOT name the skill directly.** The assistant detects the trigger pattern automatically and applies this skill.

## Purpose
Provide a structured, repeatable checklist for validating SQL queries before they reach production. Covers correctness, performance, security, and maintainability.

## Prerequisites
- SQL query or query file (any dialect: PostgreSQL, MySQL, Databricks SQL, etc.)
- Database schema or table structure (if validating joins/columns)

## Step-by-Step Process

### Step 1: Parse the Query
- Extract all SELECT, WHERE, JOIN, GROUP BY, ORDER BY clauses
- Identify source tables and columns
- Note any functions, aggregations, or window functions
- Flag any unknown table/column names

### Step 2: Correctness Checks
Run through these **correctness checkpoints**:

| Checkpoint | Question |
|---|---|
| **Syntax** | Does the query parse without syntax errors? |
| **Column names** | Do all selected columns exist in source tables? |
| **Join conditions** | Are join keys correctly specified? Do types match? |
| **Aggregation** | If using GROUP BY, are all non-aggregated columns in the GROUP BY? |
| **NULL handling** | Does the query handle NULLs correctly (IS NULL vs =)? |
| **Data types** | Are comparisons between compatible types? |
| **Duplicates** | Will the query produce duplicate rows unintentionally? |

### Step 3: Performance Checks
Run through these **performance checkpoints**:

| Checkpoint | Question | Risk |
|---|---|---|
| **Indexes** | Are WHERE/JOIN columns indexed? | Table scans |
| **WHERE timing** | Is WHERE applied before expensive operations? | Billions of rows processed |
| **Join order** | Is the query joining smallest-to-largest tables? | Cartesian explosion |
| **Subqueries** | Could expensive subqueries be materialized as CTEs? | Repeated execution |
| **Aggregation placement** | Is aggregation done as late as possible? | Large intermediate sets |
| **DISTINCT / GROUP BY** | Is DISTINCT/GROUP BY necessary or redundant? | Unnecessary shuffles |
| **Window functions** | Is the PARTITION BY appropriate? | Full table partitioning |

### Step 4: Security Checks
Run through these **security checkpoints**:

| Checkpoint | Question |
|---|---|
| **SQL injection** | Are parameterized queries used (not string concatenation)? |
| **Data exposure** | Does the query expose sensitive columns unnecessarily? |
| **Row-level security** | Should user/tenant filtering be applied? |
| **Credentials** | Are database passwords hardcoded? |

### Step 5: Maintainability Checks
Run through these **maintainability checkpoints**:

| Checkpoint | Question |
|---|---|
| **Readability** | Is the query formatted for readability? |
| **Comments** | Are complex joins or logic explained? |
| **Naming** | Are column aliases meaningful? |
| **CTEs** | Could nested subqueries be replaced with CTEs for clarity? |
| **Dependencies** | Are all source tables stable or documented as staging? |

### Step 6: Output Format
Provide results as:

```markdown
## SQL Query Validation Report

**Query**: [Brief description]

### ✅ Correctness
- Syntax: PASS
- Column names: PASS
- Join conditions: PASS
- Aggregation: PASS
- NULL handling: PASS

### ⚠️ Performance
- Indexes: REVIEW — Filter columns not indexed
- WHERE timing: PASS
- Join order: PASS
- Subqueries: REVIEW — `SELECT * FROM users` runs twice
- Aggregation: PASS

### ✅ Security
- Parameterized: PASS
- Data exposure: PASS
- Row-level security: N/A

### ✅ Maintainability
- Readability: PASS
- Comments: Needs docs for the complex join logic
- Naming: PASS

### 🎯 Recommendations
1. Add index on `orders.customer_id`
2. Document why the join on `users.email` instead of ID
3. Extract the user filtering to a CTE for clarity
```

## Success Criteria
You've successfully completed this skill when:
- ✅ All 5 checkpoint categories are reviewed
- ✅ Each checkpoint gets a PASS/FAIL/REVIEW status
- ✅ Recommendations are specific and actionable
- ✅ Reviewer can confidently decide: "Query is production-ready"
