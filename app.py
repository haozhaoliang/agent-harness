"""Streamlit demo for the offline Agent Harness workflow."""

from __future__ import annotations

import streamlit as st

from agent_harness import AgentHarness

st.set_page_config(page_title="Agent Harness", page_icon="🧭", layout="wide")
st.title("Agent Harness")
st.caption("Model-agnostic execution framework · deterministic Mock mode · no external model calls")

if "harness" not in st.session_state:
    st.session_state.harness = AgentHarness()
if "result" not in st.session_state:
    st.session_state.result = None

task = st.text_area(
    "Task",
    "Analyze the synthetic sales data, calculate business metrics, identify anomalies, and prepare a report for human approval.",
    height=90,
)
if st.button("Run until approval", type="primary", disabled=not task.strip()):
    with st.spinner("Running deterministic workflow and local tools..."):
        st.session_state.result = st.session_state.harness.start(task)

result = st.session_state.result
if result:
    state = result.state
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Status", result.status)
    c2.metric("Tool steps", len(state.get("tool_calls", [])))
    c3.metric("Model calls", state.get("model_calls", 0))
    c4.metric("Mock tokens", state.get("input_tokens", 0) + state.get("output_tokens", 0))

    st.subheader("Simulated plan")
    st.info(state.get("plan_summary", ""))
    st.dataframe(state.get("plan", []), use_container_width=True)

    st.subheader("Execution trace")
    st.json(state.get("tool_calls", []), expanded=False)

    st.subheader("Reviewer draft")
    st.write(state.get("draft_report", "Not available yet."))

    if result.status == "awaiting_approval":
        st.warning("Human approval is required before final delivery. The graph is checkpointed and paused.")
        feedback = st.text_input("Reviewer feedback (optional)")
        approve, reject = st.columns(2)
        if approve.button("Approve final delivery", type="primary"):
            st.session_state.result = st.session_state.harness.resume(result.thread_id, approved=True, feedback=feedback)
            st.rerun()
        if reject.button("Reject"):
            st.session_state.result = st.session_state.harness.resume(result.thread_id, approved=False, feedback=feedback)
            st.rerun()
    else:
        st.subheader("Final output")
        st.success(state.get("final_output", "")) if result.status == "completed" else st.error(state.get("final_output", ""))
        st.subheader("Deterministic evaluation")
        st.json(st.session_state.harness.evaluate(result))

    with st.expander("Raw state / recovery information"):
        st.code(result.thread_id, language=None)
        st.json(state)

