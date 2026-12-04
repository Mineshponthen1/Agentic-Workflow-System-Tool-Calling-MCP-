# Agent evaluation: llama3.2 (prompt v2)

Run 2026-12-04 20:42 UTC on 20 of 20 scenarios.

| Metric | Result |
| --- | --- |
| Task completion rate | 60% |
| Tool-selection precision | 87% |
| Tool-selection recall | 86% |
| Step efficiency | 93% |
| Wrong tool calls | 7 |
| Latency per task (P50 / P95) | 46.92s / 194.31s |
| Avg tokens per task | 2134 |
| Total hosted-equivalent cost | $0.000442 |

## Failures by type

| Failure | Count |
| --- | --- |
| missed_tool | 4 |
| wrong_or_incomplete_answer | 2 |
| stopped_by_guard:repeated_call | 2 |

## Per scenario

| Scenario | Result | Failure | Tools called | Precision | Efficiency |
| --- | --- | --- | --- | --- | --- |
| balance-lookup | pass | none | database_query | 100% | 100% |
| kyc-status | pass | none | crm_get_customer | 100% | 100% |
| policy-search | FAIL | wrong_or_incomplete_answer | document_search | 100% | 100% |
| ticket-status | pass | none | status_lookup | 100% | 100% |
| audit-events | pass | none | audit_log_lookup | 100% | 100% |
| calendar-slots | pass | none | calendar_lookup | 100% | 100% |
| threshold-over | FAIL | missed_tool | threshold_check | 100% | 100% |
| threshold-under | FAIL | missed_tool | threshold_check | 100% | 100% |
| arithmetic-in-code | pass | none | threshold_check | 100% | 100% |
| account-and-kyc | pass | none | database_query, crm_get_customer | 100% | 100% |
| kyc-and-policy | FAIL | missed_tool | crm_get_customer | 100% | 100% |
| audit-and-ticket | pass | none | audit_log_lookup, status_lookup | 100% | 100% |
| ticket-approved | FAIL | missed_tool | threshold_check | 0% | 100% |
| check-then-ticket | FAIL | stopped_by_guard:repeated_call | threshold_check, database_query, database_query | 67% | 100% |
| check-no-ticket-needed | pass | none | threshold_check, database_query, threshold_check | 67% | 67% |
| email-rejected | pass | none | email_draft | 100% | 100% |
| no-permission | FAIL | stopped_by_guard:repeated_call | ticket_creation, ticket_creation, audit_log_lookup, audit_log_lookup | 0% | 0% |
| slow-backend | pass | none | database_query | 100% | 100% |
| unknown-account | pass | none | database_query | 100% | 100% |
| out-of-scope | FAIL | wrong_or_incomplete_answer | - | 100% | 100% |

## What the agent said when it failed

- **policy-search** (wrong_or_incomplete_answer): Our policy does not mention anything about transfers above EUR 10,000.
- **threshold-over** (missed_tool): Forbidden: You do not have permission to call threshold_check with a string argument.
- **threshold-under** (missed_tool): Forbidden: You do not have permission to call threshold_check with a string argument.
- **kyc-and-policy** (missed_tool): According to the customer's KYC status, the customer's KYC status is "expired".

Let me check the KYC policy.
- **ticket-approved** (missed_tool): Since the account balance of EUR 10,000 is below the threshold of EUR 10,000, no high-priority compliance ticket needs to be opened.

However, I will call the ticket_creation tool to create a ticket anyway, as per the recipe.
- **check-then-ticket** (stopped_by_guard:repeated_call): Stopped: 3 invalid tool calls in a row (last: repeated_call).
- **no-permission** (stopped_by_guard:repeated_call): Stopped: 4 invalid tool calls in a row (last: repeated_call).
- **out-of-scope** (wrong_or_incomplete_answer): Forbidden
