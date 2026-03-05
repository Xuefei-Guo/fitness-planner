"""
节点: 通过 MCP nutrition_server + LLM ReAct Agent 生成个性化营养计划。

工作流程:
  1. 用 MCP calculator tools 获取精确宏量营养素分配
  2. 用 MCP nutrition tools 获取餐食建议框架 (suggest_meal_plan)
  3. LLM ReAct Agent 调用 MCP tools + 生成详细 JSON 计划

MCP Tools used:
  calculator_server: calculate_macros
  nutrition_server:  suggest_meal_plan, search_food_nutrition, calculate_meal_macros
"""
import os
import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent
from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool
from utils.prompts import NUTRITION_PLAN_SYSTEM_PROMPT


async def _async_build_nutrition(profile: dict, metrics: dict, goal: str) -> dict:
    """
    Step 1: MCP calculate_macros → 精确宏量目标。
    Step 2: MCP suggest_meal_plan → 四餐热量框架。
    Step 3: ReAct agent (nutrition + calculator tools) → 详细餐食计划 JSON。
    """
    # ── Step 1: 从 metrics 获取 MCP 已算好的宏量（或重新计算）────────────
    target_cal = metrics.get("target_calories", 2000)
    protein_g  = metrics.get("protein_g", 120)
    carbs_g    = metrics.get("carbs_g", 200)
    fat_g      = metrics.get("fat_g", 60)

    # ── Step 2: MCP suggest_meal_plan → 四餐框架 ─────────────────────────
    nutr_client = make_client(["nutrition"])
    meal_framework = await call_tool(nutr_client, "suggest_meal_plan", {
        "daily_calories": int(target_cal),
        "protein_g": float(protein_g),
        "carbs_g":   float(carbs_g),
        "fat_g":     float(fat_g),
        "goal":      goal,
    })

    # ── Step 3: ReAct agent 用 nutrition tools 生成完整计划 ───────────────
    all_client = make_client(["nutrition", "calculator"])
    tools = await all_client.get_tools()
    llm   = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.3)
    agent = create_react_agent(llm, tools, prompt=NUTRITION_PLAN_SYSTEM_PROMPT)

    task = f"""请根据以下用户信息和 MCP 工具返回的餐食框架，制定详细的个性化每日营养计划。

用户信息:
- 年龄: {profile.get('age')} 岁 | 性别: {profile.get('gender')}
- 体重: {profile.get('weight_kg')} kg | 身高: {profile.get('height_cm')} cm
- 目标: {goal}
- 日摄入目标: {target_cal} kcal | 蛋白质: {protein_g}g | 碳水: {carbs_g}g | 脂肪: {fat_g}g
- 饮食限制/过敏: {profile.get('health_notes', '无')}

MCP suggest_meal_plan 已返回的四餐框架:
{json.dumps(meal_framework, ensure_ascii=False, indent=2)}

请用 search_food_nutrition 工具查询 2-3 种具体食物的营养数据，
然后输出以下 JSON 格式的完整每日营养计划：
{{
  "daily_calories": {int(target_cal)},
  "daily_macros": {{"protein_g": {protein_g}, "carbs_g": {carbs_g}, "fat_g": {fat_g}}},
  "meals": {{
    "breakfast": {{"calories": 0, "foods": [
      {{"name": "食物名", "amount": "150g", "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}}
    ], "tips": ""}},
    "lunch":   {{"calories": 0, "foods": [], "tips": ""}},
    "dinner":  {{"calories": 0, "foods": [], "tips": ""}},
    "snack":   {{"calories": 0, "foods": [], "tips": ""}}
  }},
  "supplements": ["建议1"],
  "diet_tips": ["注意事项1", "注意事项2"]
}}
只输出 JSON，不要添加任何其他文字。"""

    agent_result = await agent.ainvoke({"messages": [HumanMessage(content=task)]})
    raw_content  = agent_result["messages"][-1].content

    if "```json" in raw_content:
        raw_content = raw_content.split("```json")[1].split("```")[0]
    elif "```" in raw_content:
        raw_content = raw_content.split("```")[1].split("```")[0]

    plan_data = json.loads(raw_content.strip())
    plan_data["_mcp_meal_framework"] = meal_framework   # 保留 MCP 原始数据
    return plan_data


def generate_nutrition_plan(state: FitnessPlannerState) -> FitnessPlannerState:
    """LangGraph 同步节点：MCP nutrition tools + ReAct agent 生成营养计划。"""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    goal    = state.get("fitness_goal", "maintain")

    try:
        plan_data = run_async(_async_build_nutrition(profile, metrics, goal))
    except Exception as e:
        plan_data = {
            "daily_calories": metrics.get("target_calories", 2000),
            "daily_macros": {
                "protein_g": metrics.get("protein_g", 120),
                "carbs_g":   metrics.get("carbs_g", 200),
                "fat_g":     metrics.get("fat_g", 60),
            },
            "error": str(e),
        }

    return {**state, "nutrition_plan": plan_data, "current_step": "nutrition_plan_generated"}
