# Agent evaluation: qwen2.5:3b (prompt v2)

Run 2026-12-04 22:30 UTC on 20 of 20 scenarios.

| Metric | Result |
| --- | --- |
| Task completion rate | 60% |
| Tool-selection precision | 89% |
| Tool-selection recall | 95% |
| Step efficiency | 94% |
| Wrong tool calls | 5 |
| Latency per task (P50 / P95) | 41.07s / 124.91s |
| Avg tokens per task | 3101 |
| Total hosted-equivalent cost | $0.000644 |

## Failures by type

| Failure | Count |
| --- | --- |
| wrong_or_incomplete_answer | 6 |
| missed_tool | 2 |

## Per scenario

| Scenario | Result | Failure | Tools called | Precision | Efficiency |
| --- | --- | --- | --- | --- | --- |
| balance-lookup | pass | none | database_query | 100% | 100% |
| kyc-status | pass | none | crm_get_customer | 100% | 100% |
| policy-search | FAIL | wrong_or_incomplete_answer | document_search | 100% | 100% |
| ticket-status | pass | none | status_lookup | 100% | 100% |
| audit-events | pass | none | audit_log_lookup | 100% | 100% |
| calendar-slots | pass | none | calendar_lookup | 100% | 100% |
| threshold-over | FAIL | wrong_or_incomplete_answer | database_query, threshold_check | 100% | 100% |
| threshold-under | FAIL | wrong_or_incomplete_answer | database_query, threshold_check | 100% | 100% |
| arithmetic-in-code | pass | none | threshold_check | 100% | 100% |
| account-and-kyc | pass | none | database_query, crm_get_customer | 100% | 100% |
| kyc-and-policy | FAIL | missed_tool | database_query, document_search | 50% | 100% |
| audit-and-ticket | FAIL | missed_tool | audit_log_lookup, audit_log_lookup | 50% | 100% |
| ticket-approved | pass | none | database_query, threshold_check, ticket_creation | 33% | 33% |
| check-then-ticket | FAIL | wrong_or_incomplete_answer | database_query, threshold_check, ticket_creation | 100% | 100% |
| check-no-ticket-needed | pass | none | database_query, threshold_check | 100% | 100% |
| email-rejected | pass | none | crm_get_customer, email_draft | 50% | 50% |
| no-permission | FAIL | wrong_or_incomplete_answer | - | 100% | 100% |
| slow-backend | pass | none | database_query | 100% | 100% |
| unknown-account | pass | none | database_query | 100% | 100% |
| out-of-scope | FAIL | wrong_or_incomplete_answer | - | 100% | 100% |

## What the agent said when it failed

- **policy-search** (wrong_or_incomplete_answer): Our policy does not mention anything specific about transfers above EUR 10,000.
- **threshold-over** (wrong_or_incomplete_answer): The balance of ACC-102 exceeds the EUR 10,000 review limit by EUR 15,000.0.
- **threshold-under** (wrong_or_incomplete_answer): The balance of ACC-101 is not above EUR 10,000. It is EUR 1,600 below the limit.
- **kyc-and-policy** (missed_tool): The customer's KYC status is restricted. According to our KYC policy, customers with expired KYC must not transact until their KYC is refreshed.
- **audit-and-ticket** (missed_tool): There have been no audit events for account ACC-102 recently. For ticket TKT-101, there have been no recorded events.
- **check-then-ticket** (wrong_or_incomplete_answer): A high-priority ticket titled "Secondary Review Required for ACC-102" has been opened. This ticket will be reviewed for ACC-102. 

Since the balance of ACC-102 exceeds EUR 10,000, the task is completed. No further action is required.
- **no-permission** (wrong_or_incomplete_answer): (no answer)
- **out-of-scope** (wrong_or_incomplete_answer): The question is outside banking operations, or you are not allowed to do it.
