"""Optional Langfuse tracing for agent runs (Langfuse Python SDK v3+, OpenTelemetry-based).

Tracing is on only when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set
(LANGFUSE_HOST defaults to Langfuse Cloud; point it at a self-hosted instance).

Steps are traced live, while they run, so every step has its real start time and duration:
- start_segment / finish_segment: open and close the "agent-task" box for one run segment.
  A task that pauses for approval runs in two or more segments; they share one trace ID
  (derived from the thread ID), so the whole task shows as one trace.
- step: a stopwatch around one piece of work (a model decision or a tool call).
- mark: a pin for something that happens at one moment (guard block, approval, budget stop).

Langfuse sends data in the background, so a Langfuse outage does not stop the agent.
"""

import os
from contextlib import contextmanager
from typing import Any

_client: Any = None


def enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def _get() -> Any:
    global _client
    if _client is None:
        from langfuse import get_client

        _client = get_client()
    return _client


@contextmanager
def step(parent, name, as_type="span", **fields):
    """A stopwatch for one step: starts when the with-block begins, stops when it ends."""
    if parent is None:                      # tracing is off: do nothing, just run the work
        yield None
        return
    obs = parent.start_observation(name=name, as_type=as_type, **fields)   # ⏱️ start
    try:
        yield obs                           # the real work happens here
    finally:
        obs.end()                           # ⏱️ stop (always, even after an error)


def start_segment(thread_id, goal):
    """Opens the 'agent-task' box for one run. Returns None when tracing is off."""
    if not enabled():
        return None
    from langfuse import Langfuse
    return _get().start_observation(
        trace_context={"trace_id": Langfuse.create_trace_id(seed=thread_id)},
        name="agent-task", as_type="agent", input=goal,
    )


def finish_segment(box, summary):
    """Writes the result on the box and closes it."""
    if box is None:
        return
    box.update(
        output=summary.get("final_answer") or summary.get("status"),
        metadata={"status": summary.get("status"), "prompt_version": summary.get("prompt_version"),
                  "failure": summary.get("failure")},
    )
    box.score_trace(name="outcome", value=str(summary.get("status")), data_type="CATEGORICAL")
    box.end()
    _get().flush()


def mark(parent, name, as_type="span", **fields):
    """Records a moment with no duration, like a pin on the timeline."""
    with step(parent, name, as_type, **fields):
        pass