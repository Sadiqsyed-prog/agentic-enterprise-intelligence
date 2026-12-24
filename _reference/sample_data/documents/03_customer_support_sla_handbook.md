# [SYNTHETIC SAMPLE DATA] Customer Support SLA & Escalation Handbook

**Document ID**: OPS-SLA-2026-03  
**Owner**: Customer Success & Support (`Pune Hub`)  

---

## 1. Priority Tiers & Resolution Targets

| Priority Tier | Definition | Target Resolution Time | Escalation Trigger |
|---------------|------------|------------------------|--------------------|
| `P1-Critical` | Production outage or security/data access failure affecting all users | **<= 4.0 hours** | Immediate page to On-Call Engineering Lead at 2.0 hours |
| `P2-High` | Major workflow degradation with workaround available | **<= 12.0 hours** | Escalate to Senior Tier-2 Specialist at 8.0 hours |
| `P3-Medium` | Standard configuration question, minor defect, or report formatting request | **<= 48.0 hours** | Review in daily queue triage |

---

## 2. SLA Compliance & Customer Satisfaction Standards

- **Target SLA Compliance Rate**: >= **85%** across all priority tiers, and **100%** target on `P1-Critical` tickets for Enterprise segment accounts.
- **CSAT Target**: Average customer `satisfaction_score` >= **4.2 / 5.0**.
- Any customer with **two or more SLA breaches** in a rolling 6-month window or a satisfaction score below **3.0** must receive a Root Cause Analysis (RCA) report within 5 business days.

---

## 3. SafeQuery & HybridRAG Support Guidance

- Customers on the `24x7 Priority SLA Add-on` (`AC-SLA-400`) receive dedicated weekend engineering coverage and automated telemetry health checks.
- Support engineers investigating billing or revenue discrepancies must coordinate with Finance before issuing credits or refunds (`status = 'refunded'`).
