import asyncio
import os
import streamlit as st
import base64
from pathlib import Path

from agents import Agent, ItemHelpers, MessageOutputItem, ModelSettings, Runner, trace
from dotenv import load_dotenv

from oura_coach.agentloader import load_agent_spec
from oura_coach.oura_client.client import OuraClient
from oura_coach.oura_client.collectors.base import CollectorRegistry
from oura_coach.oura_client.collectors.metrics import (
    SleepPeriodsCollector,
)
from oura_coach.oura_client.dataloader import OuraSnapshotLoader
from oura_coach.oura_client.utils.timewindow import DateWindow

load_dotenv()


def load_agents(agent_slugs):
    agents = {}
    for slug in agent_slugs:
        spec = load_agent_spec(f"configs/agents/{slug}.yaml")
        if spec.name in agents:
            raise ValueError(f"Duplicate agent name: {spec.name}")
        agents[spec.name] = Agent(
            name=f"{spec.name}_agent",
            instructions=spec.instructions,
            handoff_description=getattr(spec, "handoff", None),
            model=getattr(spec, "model", None),
        )
    return agents


def wire_moderator_tools(agents):
    assert "moderator" in agents, "Moderator agent spec is required."
    assert "synthesizer" in agents, "Synthesizer agent spec is required."
    moderator = agents["moderator"]

    moderator.tools = [
        agent.as_tool(
            tool_name=f"call_{agent.name}",
            tool_description=f"Call the {name} agent",
        )
        for name, agent in agents.items()
        if name not in ["moderator", "synthesizer"]
    ]
    moderator.model_settings = ModelSettings(
        parallel_tool_calls=True,
        tool_choice="required",
    )


def fetch_oura_snapshot_last_n_days(n_days: int = 14):
    token = os.getenv("OURA_TOKEN")
    if not token:
        raise RuntimeError("OURA_TOKEN not set")
    client = OuraClient(access_token=token)
    window = DateWindow.last_n_days(n_days)
    registry = CollectorRegistry()
    registry.register(SleepPeriodsCollector())
    snapshot = OuraSnapshotLoader(client, registry).build(window)
    return snapshot


def build_roundtable_prompt(snapshot_json: dict) -> str:
    """What the moderator will receive as the 'query' to route to Attia/Huberman/Walker."""
    header = (
        "Roundtable Topic: Oura sleep analysis and recovery guidance\n"
        "Experts: Dr. Peter Attia (clinical longevity), Dr. Andrew Huberman (neuroscience/circadian), "
        "Dr. Matthew Walker (sleep science)\n\n"
        "Instruction to experts:\n"
        "- Interpret the data succinctly (≤300 words each).\n"
        "- Call out mechanisms (ANS load, circadian, sleep architecture) and give 2–4 actionable steps.\n"
        "- Avoid platitudes; ground claims in patterns seen in HR/HRV/latency/efficiency/deep/REM/temperature.\n\n"
    )
    return f"{header}\n\nRaw JSON data:\n{snapshot_json}\n"


async def run_roundtable(agents, prompt: str):
    with trace("moderator evaluator"):
        moderator_result = await Runner.run(agents["moderator"], prompt)
        synthesizer_result = await Runner.run(
            agents["synthesizer"], moderator_result.to_input_list()
        )
    return synthesizer_result.final_output


@st.cache_resource
def _get_agents(agents: list[str] = None) -> dict[str, Agent]:
    agents = load_agents(["attia", "huberman", "walker", "synthesizer", "moderator"])
    wire_moderator_tools(agents)
    return agents


def main():
    st.set_page_config(page_title="⏾ Boje's Sleep Coach", layout="centered")
    st.title("⏾ Boje's Sleep Coach")
    st.caption("Get insights in your Oura sleep data according to the experts.")
    n_days = st.slider("Days of Oura data to analyze", min_value=3, max_value=15, value=10, step=1)
    agent_map = {
        "Dr. Peter Attia": "attia",
        "Dr. Andrew Huberman": "huberman",
        "Dr. Matthew Walker": "walker",
    }

    st.markdown("### Select your expert panel")
    selected_agents = []
    cols = st.columns(len(agent_map))
    for col, (label, key) in zip(cols, agent_map.items()):
        if col.checkbox(label, value=True):
            selected_agents.append(key)

    # Ensure we always include these core orchestrators
    selected_agents += ["synthesizer", "moderator"]
    assert len(selected_agents) >= 3, "Select at least one expert."

    agents = _get_agents(selected_agents)

    if st.button("Run"):
        try:
            with st.spinner("Talking to experts…"):
                oura_snapshot = fetch_oura_snapshot_last_n_days(n_days)
                oura_snapshot = oura_snapshot.to_json()

                prompt = build_roundtable_prompt(oura_snapshot)
                final_output = asyncio.run(run_roundtable(agents, prompt))

            st.subheader("Synthesis")
            st.markdown(final_output)
        except Exception as e:
            st.error(f"Error: {e}")


if __name__ == "__main__":
    main()
