"""
节点: 分析用户资料，通过 MCP calculator_server 计算健康指标。

调用的 MCP Tools:
  - calculate_bmi      → BMI 指数与分类
  - calculate_tdee     → 基础代谢率 + 每日总消耗
  - calculate_macros   → 按目标分配宏量营养素
"""
from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool


async def _async_analyze(profile: dict, goal: str) -> dict:
    """通过 MCP calculator server 计算所有健康指标，返回 metrics dict。"""
    client = make_client(["calculator"])

    weight = profile.get("weight_kg", 70)
    height = profile.get("height_cm", 170)
    age = profile.get("age", 25)
    gender = profile.get("gender", "male")
    activity = profile.get("activity_level", "moderate")

    # ── 并发调用 BMI + TDEE ────────────────────────────────────────────────
    import asyncio
    bmi_result, tdee_result = await asyncio.gather(
        call_tool(client, "calculate_bmi", {"weight_kg": weight, "height_cm": height}),
        call_tool(client, "calculate_tdee", {
            "weight_kg": weight, "height_cm": height,
            "age": age, "gender": gender, "activity_level": activity,
        }),
    )

    # ── 按目标计算宏量营养素 ───────────────────────────────────────────────
    macros_result = await call_tool(client, "calculate_macros", {
        "tdee": tdee_result["tdee"],
        "goal": goal,
        "weight_kg": weight,
    })

    # ── 理想体重范围 ──────────────────────────────────────────────────────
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
    """LangGraph 同步节点：调用 MCP calculator server 计算健康指标。"""
    profile = state.get("user_profile", {})
    goal = state.get("fitness_goal", "maintain")

    try:
        metrics = run_async(_async_analyze(profile, goal))
    except Exception as e:
        # MCP 调用失败时回退到内联计算
        metrics = _fallback_calculate(profile, goal)
        metrics["_mcp_error"] = str(e)

    return {**state, "health_metrics": metrics, "current_step": "profile_analyzed"}


def _fallback_calculate(profile: dict, goal: str) -> dict:
    """MCP 不可用时的内联兜底计算。"""
    weight = profile.get("weight_kg", 70)
    height = profile.get("height_cm", 170)
    age = profile.get("age", 25)
    gender = profile.get("gender", "male")
    activity = profile.get("activity_level", "moderate")

    h_m = height / 100
    bmi = round(weight / h_m ** 2, 1)
    bmi_cat = "偏轻" if bmi < 18.5 else "正常" if bmi < 24 else "超重" if bmi < 28 else "肥胖"

    if gender.lower() in ("male", "男"):
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    mult = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "very_active": 1.9}
    tdee = round(bmr * mult.get(activity, 1.55))

    if goal == "lose_fat":
        target_cal = tdee - 500
        protein_g = round(weight * 2.2)
    elif goal == "gain_muscle":
        target_cal = tdee + 300
        protein_g = round(weight * 2.0)
    else:
        target_cal = tdee
        protein_g = round(weight * 1.8)

    fat_g = round(target_cal * 0.25 / 9)
    carbs_g = round((target_cal - protein_g * 4 - fat_g * 9) / 4)

    return {
        "bmi": bmi, "bmi_category": bmi_cat,
        "bmr": round(bmr), "tdee": tdee,
        "target_calories": target_cal,
        "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g,
        "ideal_weight_min": round(18.5 * h_m ** 2, 1),
        "ideal_weight_max": round(23.9 * h_m ** 2, 1),
    }
