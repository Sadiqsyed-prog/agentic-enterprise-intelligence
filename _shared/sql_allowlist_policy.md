# Shared Contract: Safe NL-to-SQL Allowlist Policy

## 1. Permitted Analytics Tables & Columns
Only the five synthetic enterprise analytics tables below may be queried by the NL-to-SQL engine:

| Table | Permitted Columns | Notes |
|-------|-------------------|-------|
| `departments` | `dept_id`, `name`, `budget_usd`, `headcount`, `location` | Organizational units |
| `products` | `product_id`, `sku`, `name`, `category`, `unit_price_usd`, `unit_cost_usd`, `active` | Catalog items |
| `customers` | `customer_id`, `company_name`, `segment`, `region`, `industry`, `annual_contract_value` | Enterprise accounts |
| `sales_orders` | `order_id`, `order_date`, `quarter`, `customer_id`, `product_id`, `dept_id`, `quantity`, `gross_revenue_usd`, `discount_pct`, `net_revenue_usd`, `status` | Transaction facts |
| `support_tickets` | `ticket_id`, `created_date`, `customer_id`, `category`, `priority`, `resolution_hours`, `sla_met`, `satisfaction_score` | Support SLA records |

## 2. Forbidden Tables & Schemas
Explicitly blocked (even if referenced via aliases, subqueries, CTEs, or joins):
- Application operational/security tables: `users`, `audit_logs`, `documents`, `document_chunks`, `chat_sessions`, `chat_messages`, `alembic_version`
- Database metadata/system schemas: `pg_catalog`, `information_schema`, `pg_toast`, `sqlite_master`, `sqlite_schema`, `sqlite_temp_master`

## 3. AST Policy Rules (`sqlglot`)
1. **Single statement only** (no `;`-separated batched statements).
2. **Zero SQL comments** (`--` or `/* ... */` rejected prior to/during parsing).
3. **Root AST node MUST be `Select`** (or `Union` whose every branch is `Select` over allowlisted tables). No `Insert`, `Update`, `Delete`, `Drop`, `Alter`, `Create`, `Truncate`, `Grant`, `Revoke`, `Copy`, `Attach`, `Pragma`, `Command`, `Call`, `Execute`.
4. **No `SELECT *` / wildcard projections** (`exp.Star`) unless inside `COUNT(*)` — explicit column selection keeps payloads bounded and auditable.
5. **Blocked functions**: `pg_sleep`, `sleep`, `pg_read_file`, `pg_ls_dir`, `lo_import`, `lo_export`, `dblink`, `query_to_xml`, `load_extension`, `fts3_tokenizer`.
6. **Mandatory `LIMIT`**: If omitted, auto-inject `LIMIT 100`; if > `ANALYTICS_MAX_ROWS` (default `100`), clamp or reject.
7. **Read-Only Least-Privilege Execution**:
   - PostgreSQL executes under role `aei_readonly` with `SET LOCAL statement_timeout = 3000` and `SET TRANSACTION READ ONLY`.
   - Local SQLite fallback connects via `file:...?mode=ro` URI.
