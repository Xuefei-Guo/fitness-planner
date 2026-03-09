"""
MCP Server: Nutrition Database
================================================================================
Summary
-------
A FastMCP stdio server exposing three nutrition-related tools used by the
`nutrition_planner` LangGraph node (via `call_tool` in `mcp_client.py`).

Food data is sourced from the **Open Food Facts** public API (no API key
required).  A built-in `_fallback_nutrition` dict covers five common foods
(chicken breast, rice, egg, milk, oats) when the API is unavailable or returns
no results.

Tools
-----
- search_food_nutrition(food_name, limit=5)  [async]
    Queries Open Food Facts and returns up to `limit` foods with per-100g
    macros (calories, protein, carbs, fat, fiber).  Falls back to the built-in
    dict on network failure or empty results.

- calculate_meal_macros(foods)
    Scales per-100g values by each food's `amount_g`, sums the meal totals, and
    returns a `{"total": {...}, "breakdown": [...]}` dict.  Missing numeric
    fields default to 0 rather than raising KeyError.

- suggest_meal_plan(daily_calories, protein_g, carbs_g, fat_g, goal)
    Splits daily targets across four meals using fixed ratios
    (breakfast 25 % / lunch 35 % / dinner 30 % / snack 10 %) and attaches
    example food suggestions per meal.
    goal: lose_fat | gain_muscle | maintain | endurance
"""
import math
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Nutrition Server")

OPENFOODFACTS_URL = "https://world.openfoodfacts.org/cgi/search.pl"


def _safe_float(val, default: float = 0.0) -> float:
    """Safely convert a nutrition value to a non-negative finite float, filtering out NaN / Inf / negatives."""
    try:
        v = float(val)
        if math.isnan(v) or math.isinf(v) or v < 0:
            return default
        return round(v, 1)
    except (TypeError, ValueError):
        return default


@mcp.tool()
async def search_food_nutrition(food_name: str, limit: int = 5) -> list[dict]:
    """Search food nutrition information (per 100g)."""
    params = {
        "search_terms": food_name,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": limit,
        "fields": "product_name,nutriments,serving_size",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(OPENFOODFACTS_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return _fallback_nutrition(food_name)

    results = []
    for p in data.get("products", [])[:limit]:
        n = p.get("nutriments", {})
        name = (p.get("product_name") or food_name).strip() or food_name
        results.append({
            "name": name,
            "calories_per_100g": _safe_float(n.get("energy-kcal_100g")),
            "protein_per_100g":  _safe_float(n.get("proteins_100g")),
            "carbs_per_100g":    _safe_float(n.get("carbohydrates_100g")),
            "fat_per_100g":      _safe_float(n.get("fat_100g")),
            "fiber_per_100g":    _safe_float(n.get("fiber_100g")),
        })
    return results if results else _fallback_nutrition(food_name)


@mcp.tool()
def calculate_meal_macros(foods: list[dict]) -> dict:
    """
    Calculate total macronutrients for a meal.
    foods: [{"name": "chicken breast", "amount_g": 150, "calories_per_100g": 165,
              "protein_per_100g": 31, "carbs_per_100g": 0, "fat_per_100g": 3.6}]
    """
    total = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
    breakdown = []
    for f in foods:
        amount_g = f.get("amount_g", 0)
        ratio = amount_g / 100
        item = {
            "name": f.get("name", "unknown"),
            "amount_g": amount_g,
            "calories": round(f.get("calories_per_100g", 0) * ratio, 1),
            "protein_g": round(f.get("protein_per_100g", 0) * ratio, 1),
            "carbs_g": round(f.get("carbs_per_100g", 0) * ratio, 1),
            "fat_g": round(f.get("fat_per_100g", 0) * ratio, 1),
        }
        breakdown.append(item)
        for key in ["calories", "protein_g", "carbs_g", "fat_g"]:
            total[key] += item[key]
    total = {k: round(v, 1) for k, v in total.items()}
    return {"total": total, "breakdown": breakdown}


@mcp.tool()
def suggest_meal_plan(
    daily_calories: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    goal: str = "maintain",
) -> dict:
    """Generate daily meal suggestions (breakfast / lunch / dinner / snack)."""
    # Goal-specific food suggestions
    suggestions_by_goal = {
        "lose_fat": {
            "breakfast": ["Egg whites + Oatmeal + Berries", "Greek yogurt + Protein powder + Apple"],
            "lunch": ["Grilled chicken breast + Salad + Olive oil", "Tuna + Brown rice + Steamed broccoli"],
            "dinner": ["Lean beef + Cauliflower rice + Green vegetables", "Baked salmon + Zucchini + Asparagus"],
            "snack": ["Cottage cheese + Cucumber", "Hard-boiled egg + Celery"],
        },
        "gain_muscle": {
            "breakfast": ["Whole eggs + Oatmeal + Banana + Milk", "Whole wheat bread + Peanut butter + Protein shake"],
            "lunch": ["Chicken breast + White rice + Vegetables + Avocado", "Beef steak + Pasta + Salad"],
            "dinner": ["Salmon + Sweet potato + Broccoli", "Ground beef + Brown rice + Mixed vegetables"],
            "snack": ["Protein shake + Banana + Peanut butter", "Greek yogurt + Granola + Honey"],
        },
        "endurance": {
            "breakfast": ["Oatmeal + Banana + Honey + Milk", "Whole grain bread + Eggs + Orange juice"],
            "lunch": ["Pasta + Chicken + Tomato sauce", "Brown rice + Salmon + Vegetables"],
            "dinner": ["Quinoa + Lean protein + Root vegetables", "Sweet potato + Turkey + Green salad"],
            "snack": ["Energy bar + Sports drink", "Banana + Dates + Nuts"],
        },
        "maintain": {
            "breakfast": ["Oatmeal + Eggs + Milk", "Whole wheat bread + Greek yogurt + Fruit"],
            "lunch": ["Chicken breast + Brown rice + Vegetables", "Salmon + Quinoa + Salad"],
            "dinner": ["Beef + Sweet potato + Green vegetables", "Tofu + Brown rice + Steamed vegetables"],
            "snack": ["Protein shake + Banana", "Nuts + Apple", "Greek yogurt"],
        },
    }
    meal_ratios = {
        "breakfast": 0.25,
        "lunch": 0.35,
        "dinner": 0.30,
        "snack": 0.10,
    }
    suggestions = suggestions_by_goal.get(goal, suggestions_by_goal["maintain"])
    plan = {}
    for meal, r in meal_ratios.items():
        plan[meal] = {
            "calories": round(daily_calories * r),
            "protein_g": round(protein_g * r, 1),
            "carbs_g": round(carbs_g * r, 1),
            "fat_g": round(fat_g * r, 1),
            "suggestions": suggestions[meal],
        }
    return plan


def _fallback_nutrition(food_name: str) -> list[dict]:
    """Fallback nutrition data for common foods when the API is unavailable."""
    fallback = {
        "chicken breast": dict(calories_per_100g=165, protein_per_100g=31, carbs_per_100g=0, fat_per_100g=3.6),
        "chicken": dict(calories_per_100g=165, protein_per_100g=31, carbs_per_100g=0, fat_per_100g=3.6),
        "rice": dict(calories_per_100g=130, protein_per_100g=2.7, carbs_per_100g=28, fat_per_100g=0.3),
        "egg": dict(calories_per_100g=155, protein_per_100g=13, carbs_per_100g=1.1, fat_per_100g=11),
        "milk": dict(calories_per_100g=61, protein_per_100g=3.2, carbs_per_100g=4.8, fat_per_100g=3.3),
        "oats": dict(calories_per_100g=389, protein_per_100g=17, carbs_per_100g=66, fat_per_100g=7),
        "salmon": dict(calories_per_100g=208, protein_per_100g=20, carbs_per_100g=0, fat_per_100g=13),
        "beef": dict(calories_per_100g=250, protein_per_100g=26, carbs_per_100g=0, fat_per_100g=15),
        "banana": dict(calories_per_100g=89, protein_per_100g=1.1, carbs_per_100g=23, fat_per_100g=0.3),
        "bread": dict(calories_per_100g=265, protein_per_100g=9, carbs_per_100g=49, fat_per_100g=3.2),
        "yogurt": dict(calories_per_100g=59, protein_per_100g=10, carbs_per_100g=3.6, fat_per_100g=0.4),
        "tofu": dict(calories_per_100g=76, protein_per_100g=8, carbs_per_100g=1.9, fat_per_100g=4.8),
        "potato": dict(calories_per_100g=77, protein_per_100g=2, carbs_per_100g=17, fat_per_100g=0.1),
        "broccoli": dict(calories_per_100g=34, protein_per_100g=2.8, carbs_per_100g=7, fat_per_100g=0.4),
    }
    food_lower = food_name.lower()
    for key, val in fallback.items():
        if key in food_lower or food_lower in key:
            return [{"name": key, "fiber_per_100g": 0.0, **val}]
    # Return estimated generic data instead of zeros
    return [{"name": food_name, "calories_per_100g": 100.0, "protein_per_100g": 5.0,
             "carbs_per_100g": 15.0, "fat_per_100g": 3.0, "fiber_per_100g": 1.0,
             "note": "estimated values, actual data unavailable"}]


if __name__ == "__main__":
    mcp.run()
