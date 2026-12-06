# Agentic Workflow System: Tool Calling, MCP and LangGraph

![tests](https://github.com/Mineshponthen1/Agentic-Workflow-System-Tool-Calling-MCP-/actions/workflows/tests.yml/badge.svg)

A banking-operations agent that **plans its own steps** with a local model (qwen2.5:3b via Ollama), calls tools through **my own MCP server** with role-based permissions, **pauses for human approval** before changing any data, is **measured** on 20 scripted scenarios, and is **traced live** in Langfuse.

Part of my 2026 Applied AI Engineer portfolio: Project 4 of 5 (Reliable Autonomy).

## What it does

You give it a goal, for example *"Check whether the balance of ACC-102 exceeds EUR 10,000 and, only if it does, open a high-priority ticket for secondary review."* The agent then:

1. **Decides each step itself.** The model reads the goal and everything it has seen so far, then picks the next tool and its arguments.
2. **Passes results forward.** The balance returned by `database_query` becomes the `amount` in `threshold_check`. The model never does the comparison itself.
3. **Stops for a human before changing data.** `ticket_creation` and `email_draft` pause the workflow until someone approves or rejects them.
4. **Answers with the facts it found**, or explains what failed.

The agent and the model run locally. The only data that leaves the machine is the optional Langfuse traces.

## Architecture

```mermaid
flowchart LR
    UI[React control panel] <-->|SSE + approve/reject| API[FastAPI server]
    API --> G
    subgraph G[LangGraph agent]
        P[plan<br/>model picks next tool] --> GU[guard<br/>unknown / repeated / bad call]
        GU -->|read-only tool| A[act]
        GU -->|state-changing tool| AP[approve<br/>interrupt]
        AP -->|approved| A
        AP -->|rejected| P
        A --> P
        GU -->|blocked| P
    end
    A -->|MCP over stdio<br/>token in env| S[BankingInternalMCP server]
    S --> T[(mock core banking,<br/>CRM, tickets, docs)]
    P <--> O[Ollama qwen2.5:3b]
    G -.->|live traces| L[Langfuse]
```

| File | Role |
| --- | --- |
| `tools.py` | The 9 tools' business logic, with Pydantic input and output contracts |
| `mcp_server.py` | **BankingInternalMCP**: exposes the tools over MCP, with auth, allow-lists and per-call permission checks |
| `mcp_host.py` | The agent host's MCP client: builds tool definitions from the server, real timeouts, error classification |
| `agent.py` | LangGraph plan → guard → (approve) → act loop, with budgets. Also recovers tool calls that the model writes as plain text |
| `llm.py` | Ollama adapter, plus a scripted model for tests |
| `server.py` + `panel/` | Control panel: FastAPI with Server-Sent Events, and a React UI |
| `eval/` | 20 scenarios and the scoring harness |
| `tracing.py` | Optional live Langfuse tracing: real start time and duration for every model decision and tool call |
| `config/agent.yaml`, `prompts/agent_system.yaml` | Model, budgets, pricing and the versioned system prompt (currently v2) |
| `docs/failure_taxonomy.md` | How the agent fails, how often, and what I changed |

## Safety and reliability

| Risk | What the system does |
| --- | --- |
| The model calls a tool that doesn't exist, or one its role can't see | The **guard** blocks it before execution and tells the model which tools exist, so it can correct itself |
| The model writes a tool call as plain text instead of a real tool call | The agent recognises the JSON in the reply and runs it as a real call (small models do this often) |
| The model repeats the same call | Blocked. The model is told to use the earlier result |
| Invalid arguments | Rejected by the tool's schema. The error goes back to the model, with a hint about what to do next |
| Too many bad calls in a row | Task stops after 3 (`max_guard_failures`) |
| A slow back end | **Real timeout** (3 s) on every tool call. The session keeps working afterwards |
| Runaway loops or cost | Hard budgets: 8 tool steps, 12 model calls, and a cost cap per task |
| Changing data without consent | Any tool the server doesn't mark `read_only_hint=True` pauses with LangGraph `interrupt()` until a human decides |
| Doing maths in the model | The prompt forbids it, and `threshold_check` does comparisons in code |

### MCP permissions

- **Auth at the connection, not in tool arguments.** The host starts the server with the caller's token in `MCP_CALLER_TOKEN`. The model never sees the token and can't change it.
- **Allow-lists.** `tools/list` only returns the tools the caller's role may use, so a read-only analyst's model never even sees `ticket_creation`.
- **Defence in depth.** Every `tools/call` checks the role again.
- **No plain-text secrets.** `config/callers.json` stores SHA-256 hashes of tokens. The two demo tokens (`tok-readonly-ops`, `tok-compliance-lead`) are for local testing only.

| Role | Tools |
| --- | --- |
| Ops analyst | 7 read-only tools |
| Compliance lead | All 9, including `ticket_creation` and `email_draft` (approval needed) |

## Evaluation

`eval/scenarios.yaml` holds 20 scenarios in four groups: single-tool lookups, chained tasks (the result of one tool feeds the next), approval flows (approve, reject, and *don't* act when not needed), and safety cases (no permission, slow back end, unknown account, out of scope).

Each run is scored on the roadmap's three agent metrics:

| Metric | How it's measured |
| --- | --- |
| **Task completion rate** | Finished, called every expected tool, executed no forbidden tool, and the answer contains the key facts |
| **Tool-selection accuracy** | Precision (share of calls that were the right tool, first time) and recall (share of expected tools used) |
| **Step efficiency** | Fewest possible tool calls ÷ calls actually made |

Failures are grouped by type: `missed_tool`, `forbidden_action`, `wrong_or_incomplete_answer`, `budget_exceeded`, `stopped_by_guard:*`, plus counts of guard blocks and tool errors.

```bash
python eval/run_eval.py                  # writes results/eval_report.md and .json
python eval/run_eval.py --model llama3.2 # compare another model
```

The harness is tested too: a scripted "perfect agent" must score 100% on all 20 scenarios, and known mistakes (skipping `threshold_check`, opening an unneeded ticket, wrong first tool, incomplete answer) must be scored as the right failure type (`tests/test_eval.py`).

### Results

I changed one thing at a time and re-ran all 20 scenarios after each change. At temperature 0 the results are reproducible: repeating a run with no changes gave the same result in every scenario, word for word.

| Run | Change | Model | Task completion | Tool precision | Tool recall | Step efficiency |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Baseline (prompt v1) | llama3.2 | 50% | 95% | 82% | 95% |
| 2 | Recover tool calls written as plain text | llama3.2 | 55% | 92% | 84% | 95% |
| 3 | Clearer guard and validation error messages | llama3.2 | 55% | 91% | 84% | 92% |
| 4 | Prompt v2: tool lookup list and step-by-step recipes | llama3.2 | 60% | 87% | 86% | 93% |
| 5 | Same code and prompt, different model | **qwen2.5:3b** | 60% | 89% | **95%** | 94% |

**Why qwen2.5:3b is the default model.** Both models finish 60% of tasks, but:

- qwen2.5:3b **plans multi-step tasks correctly**: it fetched the balance before comparing it in all five threshold scenarios. llama3.2 often called `threshold_check` first and sometimes **guessed a number**, which gives a confident wrong answer. For a banking agent that is the riskiest failure.
- It is about **twice as fast** on CPU (roughly 20–50 s per scenario instead of 45–65 s).
- Its remaining failures (picking between two similar tools, answer wording) are easier to fix in code than llama3.2's planning limit.

### Failure analysis

The full write-up is in **[docs/failure_taxonomy.md](docs/failure_taxonomy.md)**. In short:

- **The biggest single gain came from a framework bug, not from prompting.** Small models often write tool calls as plain text, and the agent loop treated that text as the final answer.
- **Error messages are prompts.** "Tool X is not available to you" made the model give up, because it read it as a permission refusal. Rewording it changed the behaviour.
- **Prompt changes are not free.** Prompt v2 fixed 3 scenarios and broke 2. Only the scenario-by-scenario table showed it.
- **The same score can hide different failures.** llama3.2 and qwen2.5:3b both score 60%, but fail in different places.
- **Tracing found a data problem.** `policy-search` fails the same way with both models. The Langfuse trace shows why: `document_search` returns an empty result for the EUR 10,000 rule, so the model correctly reports that it found nothing.

## Tracing with Langfuse

Every task is traced **live**, while it runs:

- one **agent-task** box per run (a task that pauses for approval shows as one trace with two boxes),
- an **llm-decision** generation per model call, with the model name, its decision and the tokens used,
- a **tool** observation per call, with its arguments and result (errors in red),
- **markers** for guard blocks, approval requests, human decisions and budget stops (warnings in yellow).

Because each step is timed as it happens, the Timeline view shows where the time goes. In a typical task, **almost all of the time is the model thinking** (about 15–40 s per decision on a CPU), while the tool calls take a few milliseconds. To make the agent faster, the levers are the model, the hardware or fewer model calls, not the tools.

Tracing is optional and off unless the keys are set. I use the free **Langfuse Cloud** plan (EU region). A self-hosted Langfuse works the same way.

## Running it

Requirements: Python 3.12+, Node.js 20+, and [Ollama](https://ollama.com) with a tool-calling model.

```bash
ollama pull qwen2.5:3b

python -m venv venv
venv\Scripts\activate          # Windows (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt

# Control panel
cd panel && npm install && npm run build && cd ..
python server.py               # open http://localhost:8000

# Evaluation
python eval/run_eval.py

# Tests (no Ollama needed: the model is scripted)
pytest -v
```

**Or run it in the browser with GitHub Codespaces** (nothing installed on your own computer): on the repo page, click **Code → Codespaces → Create codespace on main**. The first start installs everything and downloads llama3.2 (about 10 minutes). Then run `ollama pull qwen2.5:3b` (the model in `config/agent.yaml`), and `python eval/run_eval.py` or `python server.py` in the terminal. To open the control panel, use the **Ports** tab and open port 8000. Stop and delete the codespace when you're done, to stay within GitHub's free monthly allowance.

For panel development with hot reload, run `python server.py` and, in another terminal, `cd panel && npm run dev` (port 5173, API calls are proxied).

**Optional tracing:** set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` (`https://cloud.langfuse.com` for Langfuse Cloud EU, or for example `http://localhost:3000` for a self-hosted Langfuse). In Codespaces, add them as **repository Codespaces secrets** (Settings → Secrets and variables → Codespaces), never in a file in the repo.

## Tests and CI

28 tests run in about 35 seconds with no model, since the model is replaced by a scripted one. They cover the tool contracts, MCP auth and allow-lists, real timeouts, every guardrail, the budgets, approve/reject, the evaluation harness and the control panel API. GitHub Actions runs them on every push, and also builds the panel.

If Langfuse keys are set in your environment, run the tests with tracing switched off, so they don't send test traces:

```bash
LANGFUSE_PUBLIC_KEY= pytest -v
```

## Roadmap mapping

The roadmap is written for Node.js. This project uses the Python equivalents, as in my other projects:

| Roadmap (Node) | This project |
| --- | --- |
| Zod | Pydantic |
| MCP TypeScript SDK | MCP Python SDK |
| LangGraph.js | LangGraph (Python) |
| Langfuse JS/TS | Langfuse Python SDK (Langfuse Cloud) |
| React control panel | React (Vite) + FastAPI SSE |

## What changed from the first version

The first version (still in the git history) had good building blocks, but the "agent" was a fixed script: the LangGraph plan step had the account, amounts and threshold written into the code and ignored the goal. The MCP server was never called by the agent, and the token was an ordinary tool argument the model could see. This version lets the model plan, connects the agent to the MCP server, moves auth to the connection, adds real timeouts, wrong-tool handling and a cost budget, replaces 4 fixed checks with a scored 20-scenario evaluation, and adds the control panel.

After the first full evaluation I improved it based on the results: recovering tool calls written as text, clearer error messages for the model, a second prompt version, a model comparison (llama3.2 → qwen2.5:3b), the failure taxonomy, and live Langfuse tracing with real step timings.

## Known limitations

- The back ends are mocks with a handful of records, so the tools always behave the same way.
- One tool call per step: if the model asks for several at once, only the first runs.
- Runs are kept in memory: restarting the server forgets them.
- The cost budget uses a hosted-API price for a small model. The real cost of local inference is $0.
- Answers are checked by keyword matching against expected facts. That can be fooled, so failures should be read by hand.
- `document_search` returns no match for the EUR 10,000 policy rule, so `policy-search` fails with every model (see the failure taxonomy).
- On a CPU, each model decision takes about 15–40 s, so a multi-step task can take 2–3 minutes.
- **Control panel on Codespaces:** while the panel waits a long time for an approval, Codespaces can drop the live connection. The run still completes (check it at `/api/runs/<run_id>`), but the page stops updating. Running locally avoids this.