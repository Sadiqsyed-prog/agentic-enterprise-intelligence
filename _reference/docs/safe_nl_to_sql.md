# Safe NL-to-SQL Guardrail Pipeline

Structured enterprise queries never execute unvalidated LLM output against the operational database. Every query passes through a multi-stage deterministic defense pipeline.

---

## 1. Safe NL-to-SQL Flow Diagram

```mermaid
flowchart TD
    Q["Natural-Language Analytics Question"] --> Intent["1. Pre-Parse Safety Check\n(Reject DDL/DML intent keywords, multi-statements, comments)"]
    Intent -->|Unsafe intent| Refuse1["Refuse + Log to audit_logs"]
    Intent -->|Clean intent| Gen["2. NL-to-SQL Translator\n(Schema-aware deterministic templates + optional LLM)"]
    Gen --> Parse["3. sqlglot AST Parser\n(Parse into PostgreSQL/SQLite AST)"]
    Parse -->|Parse error or >1 statement| Refuse2["Refuse + Log Violation"]
    Parse --> Policy["4. AST Policy Validator"]

    subgraph PolicyGate["Deterministic AST Policy Gate"]
        P1["Root node is Select (or safe Union of Selects)"]
        P2["All referenced tables in 5-table allowlist"]
        P3["All referenced columns in table allowlist"]
        P4["No SELECT * wildcard (except COUNT(*))"]
        P5["No blocked functions (pg_sleep, lo_import, dblink...)"]
        P6["Enforce LIMIT <= ANALYTICS_MAX_ROWS (100)"]
    end

    Policy --> PolicyGate
    PolicyGate -->|Any check fails| Refuse2
    PolicyGate -->|All checks pass| Exec["5. Execute via Least-Privilege RO Connection\n(aei_readonly + statement_timeout=3000ms)"]
    Exec --> Result["6. Return Bounded Rows + Columns + Chart Spec + SQL Citation"]
```

---

## 2. Allowlisted Demo Analytics Schema

Only these five synthetic enterprise tables exist in the read-only analytics store:

1. `departments(dept_id, name, budget_usd, headcount, location)`
2. `products(product_id, sku, name, category, unit_price_usd, unit_cost_usd, active)`
3. `customers(customer_id, company_name, segment, region, industry, annual_contract_value)`
4. `sales_orders(order_id, order_date, quarter, customer_id, product_id, dept_id, quantity, gross_revenue_usd, discount_pct, net_revenue_usd, status)`
5. `support_tickets(ticket_id, created_date, customer_id, category, priority, resolution_hours, sla_met, satisfaction_score)`

Operational tables (`users`, `audit_logs`, `documents`, `document_chunks`, `chat_sessions`, `chat_messages`) are **explicitly denied** at both the AST policy layer and database role layer.
