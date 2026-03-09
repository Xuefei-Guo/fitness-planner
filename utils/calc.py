"""
Metabolic Calculation Utilities
================================================================================
Summary
-------
Pure-Python helper functions for body-composition and nutrition calculations.
Shared by `mcp_servers/calculator_server.py` (MCP tool layer) and
`agents/nodes/profile_analyzer.py` (local fallback) so that formula logic
remains consistent across both paths.

Functions
---------
calc_bmi(weight_kg, height_cm)
    Returns (bmi, category) using WHO/Asian cut-offs (Normal < 24, Overweight < 28).

calc_bmr(weight_kg, height_cm, age, gender)
    Basal Metabolic Rate via Mifflin-St Jeor equation.
    gender must be "male" or "female" (values stored in the database).

calc_tdee(bmr, activity_level)
    Multiplies BMR by the activity factor from ACTIVITY_MULTIPLIERS.
    Defaults to 1.55 (moderate) for unrecognised activity levels.

calc_macros(tdee, goal, weight_kg)
    Derives target calories and macro split (protein / carbs / fat) for the
    given goal: lose_fat | gain_muscle | endurance | maintain.
    Calorie adjustment: lose_fat −500 kcal, gain_muscle +300 kcal, others = TDEE.
    Protein targets range from 1.6 g/kg (endurance) to 2.2 g/kg (lose_fat).
    Fat is fixed at 25 % of target calories; carbs absorb the remainder.
"""

ACTIVITY_MULTIPLIERS: dict[str, float] = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def calc_bmi(weight_kg: float, height_cm: float) -> tuple[float, str]:
    """Return (bmi, category)"""
    if height_cm <= 0 or weight_kg <= 0:
        return 0.0, "Unknown"
    h_m = height_cm / 100
    bmi = round(weight_kg / h_m ** 2, 1)
    if bmi < 18.5:
        category = "Underweight"
    elif bmi < 24:
        category = "Normal"
    elif bmi < 28:
        category = "Overweight"
    else:
        category = "Obese"
    return bmi, category


def calc_bmr(weight_kg: float, height_cm: float, age: int, gender: str) -> float:
    """Calculate Basal Metabolic Rate (BMR) using the Mifflin-St Jeor equation"""
    if weight_kg <= 0 or height_cm <= 0 or age <= 0:
        return 1500.0  # safe default
    if gender.lower() == "male":
        return 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    return 10 * weight_kg + 6.25 * height_cm - 5 * age - 161


def calc_tdee(bmr: float, activity_level: str) -> int:
    """Calculate TDEE by applying an activity multiplier to BMR"""
    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level.lower(), 1.55)
    return round(bmr * multiplier)


def calc_macros(tdee: int, goal: str, weight_kg: float) -> dict:
    """
    Distribute macronutrients according to goal.
    goal: lose_fat | gain_muscle | maintain | endurance
    """
    if goal == "lose_fat":
        calories = tdee - 500
        protein_g = round(weight_kg * 2.2)
    elif goal == "gain_muscle":
        calories = tdee + 300
        protein_g = round(weight_kg * 2.0)
    elif goal == "endurance":
        calories = tdee
        protein_g = round(weight_kg * 1.6)
    else:  # maintain
        calories = tdee
        protein_g = round(weight_kg * 1.8)

    fat_g = round(calories * 0.25 / 9)
    carbs_g = round((calories - protein_g * 4 - fat_g * 9) / 4)
    return {
        "target_calories": calories,
        "protein_g": protein_g,
        "carbs_g": max(carbs_g, 0),
        "fat_g": fat_g,
    }
