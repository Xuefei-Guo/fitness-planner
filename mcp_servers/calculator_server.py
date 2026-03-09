"""
MCP Server: Body Metrics Calculator
================================================================================
Summary
-------
A FastMCP stdio server exposing four body-metrics calculation tools used by the
`profile_analyzer` LangGraph node (via `call_tool` in `mcp_client.py`).

All heavy lifting is delegated to `utils.calc` so the formulas are shared with
the `_fallback_calculate` path in `profile_analyzer.py`.

Tools
-----
- calculate_bmi(weight_kg, height_cm)
    Returns `bmi` (float, 1 dp) and `bmi_category` (str).

- calculate_tdee(weight_kg, height_cm, age, gender, activity_level)
    Returns `bmr`, `tdee`, `lose_fat_calories` (TDEE − 500), and
    `gain_muscle_calories` (TDEE + 300).
    activity_level: sedentary | light | moderate | active | very_active

- calculate_body_fat(weight_kg, height_cm, age, gender, waist_cm, neck_cm, hip_cm?)
    Estimates body fat % using the U.S. Navy circumference formula.
    gender: male | female
    hip_cm is required for female calculations.
    Returns `body_fat_pct`, `fat_mass_kg`, `lean_mass_kg`.
    Returns `{"error": ...}` for invalid or missing inputs.

- calculate_macros(tdee, goal, weight_kg)
    Returns daily macro targets via `utils.calc.calc_macros`.
    goal: lose_fat | gain_muscle | maintain | endurance
"""
import math
from mcp.server.fastmcp import FastMCP
from utils.calc import calc_bmi, calc_bmr, calc_tdee, calc_macros

mcp = FastMCP("Calculator Server")


@mcp.tool()
def calculate_bmi(weight_kg: float, height_cm: float) -> dict:
    """Calculate BMI."""
    bmi, category = calc_bmi(weight_kg, height_cm)
    return {"bmi": bmi, "bmi_category": category}


@mcp.tool()
def calculate_tdee(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    activity_level: str,
) -> dict:
    """
    Calculate total daily energy expenditure (TDEE).
    activity_level: sedentary | light | moderate | active | very_active
    """
    bmr = calc_bmr(weight_kg, height_cm, age, gender)
    tdee = calc_tdee(bmr, activity_level)
    return {
        "bmr": round(bmr),
        "tdee": tdee,
        "lose_fat_calories": tdee - 500,
        "gain_muscle_calories": tdee + 300,
    }


@mcp.tool()
def calculate_body_fat(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    waist_cm: float,
    neck_cm: float,
    hip_cm: float | None = None,
) -> dict:
    """Estimate body fat percentage using the U.S. Navy formula."""
    normalized_gender = gender.strip().lower()
    if normalized_gender not in ("male", "female"):
        return {"error": f"Invalid gender '{gender}'. Expected 'male' or 'female'."}

    if normalized_gender == "male":
        diff = waist_cm - neck_cm
        if diff <= 0:
            return {"error": "waist_cm must be greater than neck_cm for male calculations."}
        bf = 86.010 * math.log10(diff) - 70.041 * math.log10(height_cm) + 36.76
    else:
        if hip_cm is None:
            return {"error": "Hip circumference is required for female calculations."}
        diff = waist_cm + hip_cm - neck_cm
        if diff <= 0:
            return {"error": "waist_cm + hip_cm must be greater than neck_cm for female calculations."}
        bf = 163.205 * math.log10(diff) - 97.684 * math.log10(height_cm) - 78.387
    bf = round(max(3.0, bf), 1)
    fat_mass = round(weight_kg * bf / 100, 1)
    lean_mass = round(weight_kg - fat_mass, 1)
    return {"body_fat_pct": bf, "fat_mass_kg": fat_mass, "lean_mass_kg": lean_mass}


@mcp.tool()
def calculate_macros(
    tdee: int,
    goal: str,
    weight_kg: float,
) -> dict:
    """
    Calculate macronutrient targets based on goal.
    goal: lose_fat | gain_muscle | maintain | endurance
    """
    return calc_macros(tdee, goal, weight_kg)


if __name__ == "__main__":
    mcp.run()
