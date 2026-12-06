"""A data-changing tool (ticket, email) may run only once per task.

Found in manual testing: the model opened a ticket, wrote "I will now open a ticket", and asked
for ticket_creation again with slightly different wording, creating a duplicate ticket."""

import asyncio
from dataclasses import dataclass

from agent import Agent
from llm import ScriptedLLM, answer, call


@dataclass
class Outcome:
    ok: bool
    result: dict
    error_type: str | None = None


class FakeHost:
    """Stands in for the MCP host: two read-only tools and one tool that needs approval."""
    tool_names = {"database_query", "ticket_creation"}
    tool_definitions: list = []

    def __init__(self):
        self.calls = []

    def needs_approval(self, name):
        return name == "ticket_creation"

    async def call(self, name, args):
        self.calls.append(name)
        if name == "ticket_creation":
            return Outcome(True, {"ticket_id": f"TKT-{2000 + self.calls.count(name)}", "status": "open"})
        return Outcome(True, {"account_id": args.get("account_id"), "balance_eur": 25000})


CONFIG = {
    "model": "scripted",
    "budgets": {"max_steps": 8, "max_llm_calls": 12, "max_cost_usd": 1.0, "max_guard_failures": 3},
    "pricing": {"usd_per_million_input_tokens": 0.0, "usd_per_million_output_tokens": 0.0},
}
PROMPT = {"template": "Today is {today}.", "version": "test"}


def test_second_ticket_in_one_task_is_blocked(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    host = FakeHost()
    llm = ScriptedLLM([
        call("ticket_creation", title="High balance alert for ACC-102", priority="high", account_id="ACC-102"),
        call("ticket_creation", title="High balance alert for ACC-102", priority="high",
             description="Balance is over the limit.", account_id="ACC-102"),   # same job, new wording
        answer("Opened TKT-2001 for ACC-102."),
    ])
    agent = Agent(host, llm, CONFIG, PROMPT)

    async def go():
        paused = await agent.run("t", goal="ACC-102 is over the limit. Open a high-priority ticket.")
        assert paused["status"] == "awaiting_approval"
        return await agent.run("t", decision={"approved": True})

    state = asyncio.run(go())

    assert state["status"] == "completed"
    assert host.calls.count("ticket_creation") == 1          # only one ticket was created
    guards = [e for e in state["trajectory"] if e["type"] == "guard"]
    assert [g["error_type"] for g in guards] == ["duplicate_action"]
    assert "TKT-2001" in state["final_answer"]
