"""
Node: Profile Analyzer
================================================================================
Summary
-------
A LangGraph node that computes all health metrics for a user by calling the MCP
calculator server, then writes the results into the shared `FitnessPlannerState`.

The public entry point is `analyze_profile(state)`, which reads `user_profile`
and `fitness_goal` from state, delegates async work to `_async_analyze`, and
writes the resulting metrics dict back under the `health_metrics` key.

Workflow
--------
1. Concurrently call MCP `calculate_bmi` and `calculate_tdee` via
   `asyncio.gather` to minimize latency.
2. Call MCP `calculate_macros` with the TDEE value from step 1 to obtain
   goal-adjusted daily macro targets.
3. Compute ideal weight range inline from height (BMI 18.5–23.9 band).
4. Merge all results into a single flat metrics dict and return.
5. If any MCP call raises, fall back to `_fallback_calculate`, which replicates
   the same formulas using local `utils.calc` functions.  The original exception
   message is logged and stored under `health_metrics["_mcp_error"]` so
   downstream nodes can detect degraded-mode operation.

MCP Tools used (calculator_server)
-----------------------------------
- calculate_bmi    → bmi, bmi_category
- calculate_tdee   → bmr, tdee, lose_fat_calories, gain_muscle_calories
- calculate_macros → target_calories, protein_g, carbs_g, fat_g

State keys consumed
-------------------
- user_profile : weight_kg, height_cm, age, gender, activity_level
- fitness_goal : lose_fat | gain_muscle | maintain | endurance

State keys produced
-------------------
- health_metrics : flat dict with all computed values (see above)
- current_step   : "profile_analyzed"
"""
import asyncio
import logging

from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool
from utils.calc import calc_bmi, calc_bmr, calc_tdee, calc_macros

_logger = logging.getLogger(__name__)


async def _async_analyze(profile: dict, goal: str) -> dict:
    """Calculate all health metrics via MCP calculator server, returns a metrics dict."""
    client = make_client(["calculator"])
    tools = await client.get_tools()

    weight = profile.get("weight_kg", 70)
    height = profile.get("height_cm", 170)
    age = profile.get("age", 25)
    gender = profile.get("gender", "male")
    activity = profile.get("activity_level", "moderate")

    # ── Concurrently call BMI + TDEE ─────────────────────────────────────
    bmi_result, tdee_result = await asyncio.gather(
        call_tool(client, "calculate_bmi", {"weight_kg": weight, "height_cm": height}, tools=tools),
        call_tool(client, "calculate_tdee", {
            "weight_kg": weight, "height_cm": height,
            "age": age, "gender": gender, "activity_level": activity,
        }, tools=tools),
    )

    # ── Calculate macronutrients based on goal ───────────────────────────
    macros_result = await call_tool(client, "calculate_macros", {
        "tdee": tdee_result["tdee"],
        "goal": goal,
        "weight_kg": weight,
    }, tools=tools)

    # ── Ideal weight range ────────────────────────────────────────────────
    h_m = height / 100
    ideal_min = round(18.5 * h_m ** 2, 1)
    ideal_max = round(23.9 * h_m ** 2, 1)

    return {
        **bmi_result,           # bmi, bmi_category
        **tdee_result,          # bmr, tdee, lose_fat_calories, gain_muscle_calories
        **macros_result,        # target_calories, protein_g, carbs_g, fat_g
        "ideal_weight_min": ideal_min,
        "ideal_weight_max": ideal_max,
    }


def analyze_profile(state: FitnessPlannerState) -> FitnessPlannerState:
    """LangGraph sync node: call MCP calculator server to compute health metrics."""
    profile = state.get("user_profile", {})
    goal = state.get("fitness_goal", "maintain")

    # Guard: weight and height are required for all downstream calculations
    if not profile.get("weight_kg") or not profile.get("height_cm"):
        error_msg = "Profile is missing required fields: weight_kg and height_cm must be provided."
        _logger.error(error_msg)
        return {**state, "health_metrics": {}, "current_step": "profile_analyzed", "error": error_msg}

    try:
        metrics = run_async(_async_analyze(profile, goal))
    except Exception as e:
        _logger.error("MCP profile analysis failed, using fallback calculation", exc_info=True)
        # Fall back to inline calculation if MCP call fails
        metrics = _fallback_calculate(profile, goal)
        metrics["_mcp_error"] = str(e)

    return {**state, "health_metrics": metrics, "current_step": "profile_analyzed"}


def _fallback_calculate(profile: dict, goal: str) -> dict:
    """Inline fallback calculation when MCP is unavailable (uses the same utils.calc formulas as the MCP server)."""
    weight = profile.get("weight_kg", 70)
    height = profile.get("height_cm", 170)
    age = profile.get("age", 25)
    gender = profile.get("gender", "male")
    activity = profile.get("activity_level", "moderate")

    bmi, bmi_cat = calc_bmi(weight, height)
    bmr = calc_bmr(weight, height, age, gender)
    tdee = calc_tdee(bmr, activity)
    macros = calc_macros(tdee, goal, weight)

    h_m = height / 100
    return {
        "bmi": bmi, "bmi_category": bmi_cat,
        "bmr": round(bmr), "tdee": tdee,
        "lose_fat_calories": tdee - 500,
        "gain_muscle_calories": tdee + 300,
        **macros,
        "ideal_weight_min": round(18.5 * h_m ** 2, 1),
        "ideal_weight_max": round(23.9 * h_m ** 2, 1),
    }
