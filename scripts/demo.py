"""Non-interactive smoke demo used for local verification."""

from pathlib import Path

from agent_harness import AgentHarness

db = Path("data/demo.sqlite")
harness = AgentHarness(db_path=db)
paused = harness.start("Analyze synthetic sales, find anomalies, and prepare a report.")
print(f"paused={paused.status} thread_id={paused.thread_id}")
completed = harness.resume(paused.thread_id, approved=True, feedback="Verified for demo")
print(f"completed={completed.status}")
print(completed.state["final_output"])
print(harness.evaluate(completed))

