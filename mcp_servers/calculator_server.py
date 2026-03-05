"""MCP Server: 身体指标计算工具 (BMI / TDEE / 体脂率 / FFMI)"""
import math
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Calculator Server")


@mcp.tool()
def calculate_bmi(weight_kg: float, height_cm: float) -> dict:
    """计算 BMI 指数"""
    height_m = height_cm / 100
    bmi = round(weight_kg / (height_m ** 2), 1)
    if bmi < 18.5:
        category = "偏轻"
    elif bmi < 24:
        category = "正常"
    elif bmi < 28:
        category = "超重"
    else:
        category = "肥胖"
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
    计算每日总能量消耗 (TDEE)。
    activity_level: sedentary | light | moderate | active | very_active
    """
    # Mifflin-St Jeor BMR
    if gender.lower() in ("male", "男"):
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    multipliers = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
    }
    multiplier = multipliers.get(activity_level.lower(), 1.55)
    tdee = round(bmr * multiplier)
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
    """用美国海军公式估算体脂率"""
    if gender.lower() in ("male", "男"):
        bf = 86.010 * math.log10(waist_cm - neck_cm) - 70.041 * math.log10(height_cm) + 36.76
    else:
        if hip_cm is None:
            return {"error": "女性需要提供臀围数据"}
        bf = 163.205 * math.log10(waist_cm + hip_cm - neck_cm) - 97.684 * math.log10(height_cm) - 78.387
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
    根据目标计算宏量营养素分配。
    goal: lose_fat | gain_muscle | maintain
    """
    if goal == "lose_fat":
        calories = tdee - 500
        protein_g = round(weight_kg * 2.2)      # 高蛋白保肌
        fat_g = round(calories * 0.25 / 9)
        carbs_g = round((calories - protein_g * 4 - fat_g * 9) / 4)
    elif goal == "gain_muscle":
        calories = tdee + 300
        protein_g = round(weight_kg * 2.0)
        fat_g = round(calories * 0.25 / 9)
        carbs_g = round((calories - protein_g * 4 - fat_g * 9) / 4)
    else:  # maintain
        calories = tdee
        protein_g = round(weight_kg * 1.8)
        fat_g = round(calories * 0.30 / 9)
        carbs_g = round((calories - protein_g * 4 - fat_g * 9) / 4)

    return {
        "target_calories": calories,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
    }


if __name__ == "__main__":
    mcp.run()
