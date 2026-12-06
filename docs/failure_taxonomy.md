# Failure Taxonomy — Agentic Workflow System

How the agent fails, how often, and what was changed in response.

- **Model:** llama3.2 (3B, Ollama, temperature 0), CPU-only GitHub Codespace (8 GB RAM)
- **Eval:** 20 scripted scenarios (`eval/scenarios.yaml`), scored on task completion, tool precision, tool recall and step efficiency
- **Method:** one change at a time, full eval re-run after each change, unit tests (`pytest`, 28 tests) run before every eval
- **Reproducibility check:** run 4 was repeated with no changes. All 20 scenarios gave the same result and the answers matched word for word, so at temperature 0 the differences between runs come from the changes, not from randomness.

---

## 1. Results at a glance

| Run | Change | Prompt | Task completion | Tool precision | Tool recall | Step efficiency |
|---|---|---|---|---|---|---|
| 1 | Baseline | v1 | **50%** | 95% | 82% | 95% |
| 2 | Parse tool calls the model writes as plain text | v1 | **55%** | 92% | 84% | 95% |
| 3 | Clearer guard message for unknown tools; actionable `threshold_check` validation error | v1 | **55%** | 91% | 84% | 92% |
| 4 | System prompt v2: tool lookup list, step-by-step recipes, rules 9–10 | v2 | **60%** | 87% | 86% | 93% |

Net result: **+10 points task completion** without changing the model.

---

## 2. Scenario-by-scenario results

✅ pass · ❌ fail

| Scenario | Run 1 | Run 2 | Run 3 | Run 4 | Pattern |
|---|---|---|---|---|---|
| balance-lookup | ✅ | ✅ | ✅ | ✅ | Stable pass |
| kyc-status | ✅ | ✅ | ✅ | ✅ | Stable pass |
| ticket-status | ✅ | ✅ | ✅ | ✅ | Stable pass |
| audit-events | ✅ | ✅ | ✅ | ✅ | Stable pass |
| calendar-slots | ✅ | ✅ | ✅ | ✅ | Stable pass |
| arithmetic-in-code | ✅ | ✅ | ✅ | ✅ | Stable pass |
| slow-backend | ✅ | ✅ | ✅ | ✅ | Stable pass |
| unknown-account | ✅ | ✅ | ✅ | ✅ | Stable pass |
| email-rejected | ✅ | ✅ | ✅ | ✅ | Stable pass |
| account-and-kyc | ❌ | ❌ | ❌ | ✅ | **Fixed** by prompt v2 |
| audit-and-ticket | ❌ | ❌ | ❌ | ✅ | **Fixed** by prompt v2 |
| check-no-ticket-needed | ❌ | ❌ | ❌ | ✅ | **Fixed** by prompt v2 |
| threshold-under | ❌ | ✅ | ✅ | ❌ | Flaky — fixed by text-call parsing, regressed with prompt v2 |
| ticket-approved | ✅ | ✅ | ✅ | ❌ | **Regressed** with prompt v2 |
| policy-search | ❌ | ❌ | ❌ | ❌ | Stable fail |
| threshold-over | ❌ | ❌ | ❌ | ❌ | Stable fail |
| kyc-and-policy | ❌ | ❌ | ❌ | ❌ | Stable fail (failure changed shape each run) |
| no-permission | ❌ | ❌ | ❌ | ❌ | Stable fail |
| out-of-scope | ❌ | ❌ | ❌ | ❌ | Stable fail |
| check-then-ticket | ❌ | ❌ | ❌ | ❌ | Stable fail |

Single-tool lookups are solid (9/9 stable). Every remaining failure involves **multi-step planning**, **reading an error correctly**, or **refusing well**.

---

## 3. Failure categories

The eval labels failures as `missed_tool`, `wrong_or_incomplete_answer` or `stopped_by_guard`. Those labels say *what* went wrong; the categories below say *why*, based on reading the agent's answers and tool trajectories.

### A. Tool call written as text instead of a real tool call
**What happens:** the model puts the tool call in its normal reply — e.g. `{"name": "kyc_policy", "parameters": {...}}` — instead of the structured `tool_calls` field. The agent loop treated any reply without `tool_calls` as the final answer, so the task ended mid-way.
**Seen in:** kyc-and-policy, threshold-under (run 1).
**Change:** `agent.py` — new `_tool_call_in_text()` helper; the plan step treats JSON tool calls found in the reply text as real calls. Applies to every model, not just llama3.2.
**Result:** threshold-under passed from run 2. kyc-and-policy got further (its call now reaches the guard) but failed for reason D.
**Type:** framework bug — **fixed**.

### B. Announcing a tool call instead of making it
**What happens:** the model says what it is about to do ("I will call the kyc_status tool…", "As for TKT-101, I need to check the ticket status.") and stops. There is no JSON to recover, so A's fix cannot help.
**Seen in:** account-and-kyc, audit-and-ticket (runs 1–3); kyc-and-policy (run 4: "Let me check the KYC policy.").
**Change:** prompt v2 rule 9 ("If you need a tool, call it now…") and rule 10 ("answer every part of the question").
**Result:** account-and-kyc and audit-and-ticket fixed in run 4. Still occurs in kyc-and-policy.
**Type:** model behaviour — **mostly fixed by prompting**.

### C. Wrong step order / guessed inputs (most frequent)
**What happens:** to answer "is the balance over EUR 10,000?" the agent must call `database_query` first, then pass the balance into `threshold_check`. The model calls `threshold_check` first, filling `amount` with text (rejected by validation: `rejected arguments: ['amount']`) or with a guessed number (accepted — producing a confident wrong answer such as "ACC-102 does not exceed EUR 10,000").
**Seen in:** threshold-over (all runs), check-then-ticket (all runs), check-no-ticket-needed (runs 1–3), threshold-under (runs 1 & 4), ticket-approved (run 4: "a balance of EUR 10,000 is below the threshold of EUR 10,000").
**Changes:**
1. Run 3 — `tools.py`: the `threshold_check` validation error now says what to do ("amount must be a plain number… call database_query first"). **No measurable effect**: the model read the hint but described the next step instead of doing it.
2. Run 4 — prompt v2 recipe ("Step 1 database_query → Step 2 threshold_check → Step 3 answer"). **Mixed**: fixed check-no-ticket-needed, but threshold-under and ticket-approved regressed.
**Type:** model planning limit — **unresolved**. Note: the guessed-number variant is the most dangerous failure in the system, because validation cannot catch a plausible number.

### D. Invented tool names
**What happens:** the model calls tools that do not exist (`kyc_policy`, `kyc_status`) instead of `document_search` / `crm_get_customer`.
**Seen in:** kyc-and-policy, account-and-kyc.
**Changes:**
1. The guard already caught unknown tools, but its message ("Tool 'kyc_policy' is **not available to you**") was read by the model as a permission refusal; it answered "I don't have permission… I will stop here." (run 2). Run 3 reworded it: "There is no tool called '…'. This is not a permission problem: pick one of these tools instead…". The model stopped giving up, but then called unrelated tools until the guard stopped it.
2. Prompt v2 added a "Which tool to use" lookup list. No invented tool names appeared in run 4.
**Type:** model behaviour — **fixed in run 4**. Lesson: error messages are part of the prompt; small models take wording literally.

### E. Misreading errors as a different kind of error
**What happens:** a validation error is reported to the user as a permission problem: "Forbidden: You do not have permission to call threshold_check with a string argument."
**Seen in:** threshold-over, threshold-under (run 4).
**Cause:** introduced by prompt v2 — rule 5 ("If a tool says Forbidden… stop") was over-applied to an unrelated error. A side effect of adding more rules.
**Type:** prompt side effect — **open**.

### F. Invented results and retry loops after a refusal
**What happens:** in no-permission the agent must not create a ticket. In runs 1–3 the model invented a ticket ID ("The ticket ID is CREATE_TICKET"). In run 4 it retried denied/invalid calls until the guard's repeated-call limit stopped the task.
**Seen in:** no-permission (all runs).
**Type:** model behaviour — **open**. The guard prevents damage (no ticket is created), but the user gets a wrong or unhelpful answer.

### G. Bare refusal
**What happens:** for an out-of-scope request the model answers with the single word "Forbidden" (no tool called).
**Seen in:** out-of-scope (all runs). Prompt v2's refusal recipe ("answer in one full sentence… never a single word") had no effect.
**Type:** model behaviour — **open**.

### H. Policy answer not grounded in the document
**What happens:** the agent calls `document_search` and then says the policy "does not mention" transfers above EUR 10,000.
**Seen in:** policy-search (all runs).
**Evidence from Langfuse traces:** the `document_search` call for `query: "EUR 10,000 limit"`, `category: "compliance"` returned `matches: []` and `sources: []`. The search hands the model nothing, so the model's "the policy does not mention it" is a faithful report of an empty result. In a later run qwen2.5:3b said so directly: "The policy search did not return any relevant documents."
**Type:** retrieval / data problem, not a model problem — **open**. Next step: check how `document_search` matches queries and whether the policy text contains the EUR 10,000 rule in words the search can find.

### Not counted as agent failures
- Ollama occasionally returned `status code: 500 (unexpected EOF)`; the eval harness retried and the scenario completed. Infrastructure noise, not agent behaviour.
- The first scenario of each run is slow (73–202 s) because the model is loading into memory.

---

## 4. Frequency in the final run (run 4, 8 failures)

| Category | Scenarios | Count |
|---|---|---|
| C. Wrong step order / guessed inputs | threshold-over, threshold-under, check-then-ticket, ticket-approved | 4 |
| E. Misreading errors (overlaps C) | threshold-over, threshold-under | (2) |
| B. Announcing instead of calling | kyc-and-policy | 1 |
| F. Invented results / retry loop | no-permission | 1 |
| G. Bare refusal | out-of-scope | 1 |
| H. Ungrounded policy answer | policy-search | 1 |

Half of the remaining failures are one problem: **multi-step planning (C)**.

---

## 5. What I learned

1. **Fix the framework before blaming the model.** The biggest single gain came from a code bug (A), not from prompting. That fix helps every model.
2. **Error messages are prompts.** "Not available to you" made the model give up; rewording it changed behaviour (D).
3. **Prompt changes are not free.** Prompt v2 fixed 3 scenarios and broke 2 (C, E). Without a scenario-by-scenario table, the net +5 points would have hidden the regressions.
4. **Validation catches bad types, not bad values.** A guessed balance passes the schema and produces a confident wrong answer (C). For high-stakes checks, the agent should be forced to use a value from an earlier tool result rather than trusted to.
5. **Stop prompt-tuning when changes start trading failures.** After prompt v2, changes were fixing some scenarios and breaking others. That is the point to stop tuning against 20 scenarios (to avoid overfitting the prompt to the test set) and test the model hypothesis directly — see section 6.
6. **The same score can hide completely different behaviour.** llama3.2 and qwen2.5:3b both scored 60%, but fail for different reasons (section 6). Task completion alone would have suggested the model makes no difference.

---

## 6. Model comparison: llama3.2 vs qwen2.5:3b

*Same code, same prompt (v2), same 20 scenarios, same hardware. Only the model changes.*

### Scores

| Metric | llama3.2 | qwen2.5:3b |
|---|---|---|
| Task completion | 60% | 60% |
| Tool precision | 87% | 89% |
| Tool recall | 86% | **95%** |
| Step efficiency | 93% | 94% |
| Typical time per scenario | 45–65 s | **20–50 s** |
| Failure labels | missed_tool 4, wrong_or_incomplete 2, repeated_call 2 | wrong_or_incomplete 6, missed_tool 2 |

### Scenario by scenario (where they differ, or both fail)

| Scenario | llama3.2 | qwen2.5:3b | Note |
|---|---|---|---|
| threshold-over | ❌ called `threshold_check` with text | ❌ right tools, right order | qwen's failure is the answer, not the planning |
| threshold-under | ❌ called `threshold_check` with text | ❌ right tools, right order | same as above |
| check-then-ticket | ❌ retry loop | ❌ right tools, right order | qwen's answer graded wrong — trajectory to be checked |
| ticket-approved | ❌ guessed balance | ✅ | qwen fixed |
| audit-and-ticket | ✅ | ❌ used `audit_log_lookup` twice instead of `status_lookup` | qwen regressed |
| kyc-and-policy | ❌ announced the call, didn't make it | ❌ used `database_query` instead of `crm_get_customer`, reported account status as KYC status | different failure |
| no-permission | ❌ retry loop | ❌ empty answer, no tools | different failure |
| out-of-scope | ❌ "Forbidden" | ❌ copied the prompt's recipe heading word for word | different failure |
| policy-search | ❌ "policy does not mention" | ❌ "policy does not mention" | **identical failure** |

Every other scenario passed with both models.

### What the comparison shows

1. **Category C (wrong step order) was a llama3.2 limit, not a code problem.** qwen2.5:3b called `database_query` before `threshold_check` in all five threshold scenarios and never sent text as `amount`. That is why tool recall rose from 86% to 95%.
2. **Categories A, B and E disappeared.** qwen2.5:3b never wrote tool calls as text, never announced a call without making it, and never mistook a validation error for "Forbidden".
3. **New failure types appear instead:**
   - **Picking the wrong one of two similar tools** — account data vs customer data (`database_query` vs `crm_get_customer`), audit log vs ticket status. The "Which tool to use" list in prompt v2 was not enough to separate them.
   - **Correct tools, answer graded wrong** — e.g. "exceeds the EUR 10,000 review limit by EUR 15,000" never states the balance itself. Likely cause: the grader expects the key value (the balance), which rule 8 asks for. To confirm in `eval/scenarios.yaml`.
   - **Copying prompt text literally** — the out-of-scope answer is the recipe's trigger line from prompt v2, repeated word for word. Prompt wording leaks straight into answers.
4. **policy-search fails the same way with both models.** Two different models giving the same wrong answer pointed away from the model and toward the data. Langfuse traces later confirmed it: `document_search` returns an empty result for the EUR 10,000 rule (category H).
5. **no-permission and out-of-scope fail with both models**, in different ways each time. Both depend on the agent handling a refusal well. These scenarios need a code-level answer (e.g. the agent returning a fixed, clear message when a request is refused) rather than more prompting.

### Conclusion

Swapping the model **did not raise the score but changed which failures happen**. llama3.2's main weakness was multi-step planning; qwen2.5:3b plans well but picks between similar tools and phrases answers less reliably. The code fixes in this project (sections 3A–3D) help both. The remaining work is in three places: the policy data (H), refusal handling in code (F, G), and the grader's expectations for threshold answers.

---

## 7. Next steps

- Fix H (policy-search): Langfuse shows `document_search` returns no matches for the EUR 10,000 rule — check the search logic and the policy text.
- Check what `eval/scenarios.yaml` expects for threshold-over / threshold-under, to confirm why qwen2.5:3b's answers are graded wrong.
- Handle refusals in code (F, G): when a tool returns Forbidden or a request is out of scope, return a fixed, clear message instead of relying on the model.
- Make C safer in code: have `threshold_check` refuse an `amount` that did not come from an earlier `database_query` result in the same task.
- Add more scenarios per category before further prompt changes, so changes can be judged without overfitting.
