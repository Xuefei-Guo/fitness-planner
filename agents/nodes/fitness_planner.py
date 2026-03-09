"""
Node: Fitness Planner
================================================================================
Summary
-------
A LangGraph node that generates a personalized weekly fitness plan by combining
MCP tool calls with an LLM agent loop.

The public entry point is `generate_fitness_plan(state)`, which reads user
profile / health metrics / goal from the shared `FitnessPlannerState`, delegates
the async work to `_async_build_plan`, and writes the resulting plan back into
the state under the `fitness_plan` key.

Workflow
--------
1. Determine training level (beginner / intermediate) from BMI and weekly
   frequency, then cap days_per_week at 6.
2. Call MCP `build_weekly_workout` to obtain a structured weekly split
   framework (days, muscle groups, session types).
3. Validate the MCP response; raise RuntimeError early on tool failure.
4. Instantiate a `create_agent` ReAct agent (langchain.agents) backed by the
   exercise MCP server tools and `FITNESS_PLAN_SYSTEM_PROMPT`.
5. The agent autonomously calls `search_exercises_by_muscle` for each key
   muscle group to retrieve real exercise data.
6. The agent returns a strict JSON plan with keys: split_type, weekly_summary,
   schedule (keyed by weekday), and progression_tips.
7. `extract_json` parses the raw LLM output; any parse failure raises a
   descriptive RuntimeError.

MCP Tools used (exercise_server)
---------------------------------
- build_weekly_workout        → Weekly split framework (goal / days / level)
- search_exercises_by_muscle  → Exercise catalogue by muscle group

State keys consumed
-------------------
- user_profile   : age, gender, height_cm, weight_kg, days_per_week,
                   health_notes
- health_metrics : bmi, bmi_category, tdee
- fitness_goal   : lose_fat | gain_muscle | maintain | endurance

State keys produced
-------------------
- fitness_plan   : structured JSON plan dict
- current_step   : "fitness_plan_generated"
"""
import json
import logging
from functools import lru_cache
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langchain.agents import create_agent
from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool
from utils.prompts import FITNESS_PLAN_SYSTEM_PROMPT
from utils.json_utils import extract_json
from utils.config import ANTHROPIC_MODEL, LLM_TIMEOUT, LLM_TEMPERATURE_PLAN


@lru_cache(maxsize=1)
def _get_llm() -> ChatAnthropic:
    """Return a cached ChatAnthropic instance (one per process)."""
    return ChatAnthropic(model=ANTHROPIC_MODEL, temperature=LLM_TEMPERATURE_PLAN, timeout=LLM_TIMEOUT)

_logger = logging.getLogger(__name__)


async def _async_build_plan(profile: dict, metrics: dict, goal: str) -> dict:
    """
    Build a personalized weekly fitness plan using MCP exercise tools and a ReAct agent.
    """
    client = make_client(["exercise"])

    # Step 1: Generate a weekly workout framework using MCP tool
    days = profile.get("days_per_week", 3)
    level = "beginner" if (metrics.get("bmi", 22) > 30 or days <= 3) else "intermediate"

    capped_days = min(days, 6)
    # Fetch tools once; reuse for both call_tool and the ReAct agent to avoid a duplicate get_tools() round-trip.
    tools = await client.get_tools()
    weekly_framework = await call_tool(client, "build_weekly_workout", {
        "goal": goal,
        "days_per_week": capped_days,
        "level": level,
    }, tools=tools)

    if isinstance(weekly_framework, dict) and "error" in weekly_framework:
        raise RuntimeError(f"MCP build_weekly_workout failed: {weekly_framework['error']}")

    # Step 2: Use LLM ReAct agent to generate a detailed plan based on the framework and real exercise data
    agent = create_agent(_get_llm(), tools, system_prompt=FITNESS_PLAN_SYSTEM_PROMPT)

    task = f"""Please generate a detailed personalized weekly fitness plan based on the following user information and the workout framework returned by the MCP tools.

User Information:
- Age: {profile.get('age')} years | Gender: {profile.get('gender')}
- Height: {profile.get('height_cm')} cm | Weight: {profile.get('weight_kg')} kg
- BMI: {metrics.get('bmi')} ({metrics.get('bmi_category')}) | TDEE: {metrics.get('tdee')} kcal/day
- Goal: {goal} | Days per Week: {capped_days} | Level: {level}
- Health Notes: {profile.get('health_notes', 'None')}

MCP build_weekly_workout has returned the following framework for the user's weekly workout schedule:
{json.dumps(weekly_framework, ensure_ascii=False, indent=2)}

Please use the search_exercises_by_muscle tool to query the specific exercise details for several key muscle groups,
then output the following JSON format for the complete weekly plan:
{{
  "split_type": "Name of the workout split, e.g. 'Upper/Lower' or 'Push/Pull/Legs'",
  "weekly_summary": "Use one sentence to summarize the weekly plan",
  "schedule": {{
    "Monday": {{"type": "training", "muscle_groups": ["chest"], "exercises": [
      {{"name": "Bench Press", "sets": 4, "reps": "8-12", "rest_sec": 90, "tips": "Keep shoulders retracted"}}
    ]}},
    "Tuesday": {{"type": "rest"}},
    ...
  }},
  "progression_tips": ["Tip 1", "Tip 2"]
}}
Only output the JSON, do not add any other text."""

    _logger.info("fitness_planner: calling LLM (ReAct agent)")
    agent_result = await agent.ainvoke({"messages": [HumanMessage(content=task)]})
    raw_content = agent_result["messages"][-1].content
    _logger.info(
        "fitness_planner: call succeeded, response length=%s chars, preview=%r",
        len(raw_content),
        raw_content[:100],
    )

    try:
        plan_data = extract_json(raw_content)
    except ValueError as exc:
        raise RuntimeError(f"Fitness plan JSON parsing failed: {exc}") from exc

    return plan_data


def generate_fitness_plan(state: FitnessPlannerState) -> FitnessPlannerState:
    """LangGraph：MCP exercise tools + ReAct agent Generate a personalized weekly fitness plan"""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    goal = state.get("fitness_goal", "maintain")

    try:
        plan_data = run_async(_async_build_plan(profile, metrics, goal))
        return {**state, "fitness_plan": plan_data, "current_step": "fitness_plan_generated"}
    except Exception as e:
        _logger.error("fitness_planner: call failed", exc_info=True)
        return {**state, "fitness_plan": {"error": str(e)}, "error": str(e), "current_step": "fitness_plan_generated"}
