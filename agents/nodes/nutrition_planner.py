"""
Node: Nutrition Planner
================================================================================
Summary
-------
A LangGraph node that generates a personalized daily nutrition plan by combining
MCP tool calls with an LLM ReAct agent loop.

The public entry point is `generate_nutrition_plan(state)`, which reads user
profile / health metrics / goal from the shared `FitnessPlannerState`, delegates
the async work to `_async_build_nutrition`, and writes the resulting plan back
into the state under the `nutrition_plan` key.

Workflow
--------
1. Extract pre-computed macro targets (target_calories, protein_g, carbs_g,
   fat_g) from `health_metrics`; fall back to safe defaults if missing.
2. Call MCP `suggest_meal_plan` to obtain a four-meal calorie/macro framework
   (breakfast / lunch / dinner / snack split).
3. Validate the MCP response; raise RuntimeError early on tool failure.
4. Instantiate a `create_agent` ReAct agent (langchain.agents) backed by the
   nutrition + calculator MCP server tools and `NUTRITION_PLAN_SYSTEM_PROMPT`.
5. The agent autonomously calls `search_food_nutrition` for 2-3 key foods to
   retrieve real nutritional data before composing the plan.
6. The agent returns a strict JSON plan with keys: daily_calories, daily_macros,
   meals (breakfast/lunch/dinner/snack), supplements, and diet_tips.
7. `extract_json` parses the raw LLM output; any parse failure raises a
   descriptive RuntimeError.
8. On any exception the sync wrapper logs the error and returns a safe fallback
   dict containing the macro targets and an `error` key.

MCP Tools used
--------------
- nutrition_server  : suggest_meal_plan, search_food_nutrition,
                      calculate_meal_macros
- calculator_server : calculate_macros

State keys consumed
-------------------
- user_profile   : age, gender, height_cm, weight_kg, health_notes
- health_metrics : target_calories, protein_g, carbs_g, fat_g
- fitness_goal   : lose_fat | gain_muscle | maintain | endurance

State keys produced
-------------------
- nutrition_plan : structured JSON plan dict
- current_step   : "nutrition_plan_generated"
"""
import json
import logging
from functools import lru_cache

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langchain.agents import create_agent

from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool
from utils.prompts import NUTRITION_PLAN_SYSTEM_PROMPT
from utils.json_utils import extract_json
from utils.config import ANTHROPIC_MODEL, LLM_TIMEOUT, LLM_TEMPERATURE_PLAN


@lru_cache(maxsize=1)
def _get_llm() -> ChatAnthropic:
    """Return a cached ChatAnthropic instance (one per process)."""
    return ChatAnthropic(model=ANTHROPIC_MODEL, temperature=LLM_TEMPERATURE_PLAN, timeout=LLM_TIMEOUT)

_logger = logging.getLogger(__name__)


async def _async_build_nutrition(profile: dict, metrics: dict, goal: str) -> dict:
    """
    Step 1: MCP calculate_macros → precise macronutrient targets.
    Step 2: MCP suggest_meal_plan → four-meal calorie framework.
    Step 3: ReAct agent (nutrition + calculator tools) → detailed meal plan JSON.
    """
    # ── Step 1: Get pre-calculated macros from metrics (or recalculate) ──────
    target_cal = metrics.get("target_calories", 2000)
    protein_g  = metrics.get("protein_g", 120)
    carbs_g    = metrics.get("carbs_g", 200)
    fat_g      = metrics.get("fat_g", 60)

    # ── Step 2: MCP suggest_meal_plan → four-meal framework ─────────────────
    client = make_client(["nutrition", "calculator"])
    # Fetch tools once; reuse for both call_tool and the ReAct agent to avoid a duplicate get_tools() round-trip.
    tools = await client.get_tools()
    meal_framework = await call_tool(client, "suggest_meal_plan", {
        "daily_calories": int(target_cal),
        "protein_g": float(protein_g),
        "carbs_g":   float(carbs_g),
        "fat_g":     float(fat_g),
        "goal":      goal,
    }, tools=tools)

    if isinstance(meal_framework, dict) and "error" in meal_framework:
        raise RuntimeError(f"MCP suggest_meal_plan failed: {meal_framework['error']}")

    # ── Step 3: ReAct agent uses nutrition tools to generate full plan ───────
    agent = create_agent(_get_llm(), tools, system_prompt=NUTRITION_PLAN_SYSTEM_PROMPT)

    task = f"""Based on the user information and the meal framework returned by the MCP tool below, create a detailed personalized daily nutrition plan.

User Information:
- Age: {profile.get('age')} | Gender: {profile.get('gender')}
- Weight: {profile.get('weight_kg')} kg | Height: {profile.get('height_cm')} cm
- Goal: {goal}
- Daily targets: {target_cal} kcal | Protein: {protein_g}g | Carbs: {carbs_g}g | Fat: {fat_g}g
- Dietary restrictions/allergies: {profile.get('health_notes', 'None')}

Four-meal framework returned by MCP suggest_meal_plan:
{json.dumps(meal_framework, ensure_ascii=False, indent=2)}

Use the search_food_nutrition tool to look up nutrition data for 2-3 specific foods,
then output a complete daily nutrition plan in the following JSON format:
{{
  "daily_calories": {int(target_cal)},
  "daily_macros": {{"protein_g": {protein_g}, "carbs_g": {carbs_g}, "fat_g": {fat_g}}},
  "meals": {{
    "breakfast": {{"calories": 0, "foods": [
      {{"name": "food name", "amount": "150g", "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}}
    ], "tips": ""}},
    "lunch":   {{"calories": 0, "foods": [], "tips": ""}},
    "dinner":  {{"calories": 0, "foods": [], "tips": ""}},
    "snack":   {{"calories": 0, "foods": [], "tips": ""}}
  }},
  "supplements": ["suggestion 1"],
  "diet_tips": ["tip 1", "tip 2"]
}}
Output JSON only, do not add any other text."""

    _logger.info("nutrition_planner: calling LLM (ReAct agent)")
    agent_result = await agent.ainvoke({"messages": [HumanMessage(content=task)]})
    raw_content  = agent_result["messages"][-1].content
    _logger.info(
        "nutrition_planner: call succeeded, response length=%s chars, preview=%r",
        len(raw_content),
        raw_content[:100],
    )

    try:
        plan_data = extract_json(raw_content)
    except ValueError as exc:
        raise RuntimeError(f"Nutrition plan JSON parsing failed: {exc}") from exc

    return plan_data


def generate_nutrition_plan(state: FitnessPlannerState) -> FitnessPlannerState:
    """LangGraph sync node: generate nutrition plan using MCP nutrition tools + ReAct agent."""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    goal    = state.get("fitness_goal", "maintain")

    try:
        plan_data = run_async(_async_build_nutrition(profile, metrics, goal))
        return {**state, "nutrition_plan": plan_data, "current_step": "nutrition_plan_generated", "error": ""}
    except Exception as e:
        _logger.error("Nutrition plan generation failed", exc_info=True)
        plan_data = {
            "daily_calories": metrics.get("target_calories", 2000),
            "daily_macros": {
                "protein_g": metrics.get("protein_g", 120),
                "carbs_g":   metrics.get("carbs_g", 200),
                "fat_g":     metrics.get("fat_g", 60),
            },
            "error": str(e),
        }
        return {**state, "nutrition_plan": plan_data, "current_step": "nutrition_plan_generated", "error": str(e)}
