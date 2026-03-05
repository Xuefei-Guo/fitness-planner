"""
节点: 通过 MCP exercise_server + LLM ReAct Agent 生成个性化健身计划。

工作流程:
  1. 用 MCP exercise tools 搜索各肌群动作 + 生成一周框架 (build_weekly_workout)
  2. 将 MCP 返回的真实动作数据注入 prompt
  3. LLM 基于真实数据生成结构化 JSON 计划

MCP Tools used (exercise_server):
  - build_weekly_workout   → 按目标/天数生成周计划框架
  - search_exercises_by_muscle → 按肌肉群搜索动作
"""
import os
import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent
from agents.state import FitnessPlannerState
from agents.mcp_client import make_client, run_async, call_tool
from utils.prompts import FITNESS_PLAN_SYSTEM_PROMPT


async def _async_build_plan(profile: dict, metrics: dict, goal: str) -> dict:
    """
    Step 1: 通过 MCP exercise tools 收集动作数据。
    Step 2: LLM ReAct agent 调用 MCP tools 并生成结构化计划。
    """
    client = make_client(["exercise"])

    # ── Step 1: 用 MCP 生成周计划框架 ────────────────────────────────────
    days = profile.get("days_per_week", 3)
    level = "beginner" if (metrics.get("bmi", 22) > 30 or days <= 3) else "intermediate"

    weekly_framework = await call_tool(client, "build_weekly_workout", {
        "goal": goal,
        "days_per_week": min(days, 6),
        "level": level,
    })

    # ── Step 2: 用 ReAct Agent + MCP tools 精化计划 ───────────────────────
    tools = await client.get_tools()
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.3)
    agent = create_react_agent(llm, tools, prompt=FITNESS_PLAN_SYSTEM_PROMPT)

    task = f"""请根据以下用户信息和 MCP 工具返回的运动框架，生成详细的个性化一周健身计划。

用户信息:
- 年龄: {profile.get('age')} 岁 | 性别: {profile.get('gender')}
- 身高: {profile.get('height_cm')} cm | 体重: {profile.get('weight_kg')} kg
- BMI: {metrics.get('bmi')} ({metrics.get('bmi_category')}) | TDEE: {metrics.get('tdee')} kcal/天
- 目标: {goal} | 每周训练天数: {days} | 水平: {level}
- 健康备注: {profile.get('health_notes', '无')}

MCP build_weekly_workout 已返回的框架:
{json.dumps(weekly_framework, ensure_ascii=False, indent=2)}

请用 search_exercises_by_muscle 工具查询几个关键肌群的具体动作细节，
然后输出以下 JSON 格式的完整一周计划：
{{
  "split_type": "分化方式名称",
  "weekly_summary": "一句话概述",
  "schedule": {{
    "周一": {{"type": "training", "muscle_groups": ["chest"], "exercises": [
      {{"name": "卧推", "sets": 4, "reps": "8-12", "rest_sec": 90, "tips": "保持肩胛收紧"}}
    ]}},
    "周二": {{"type": "rest"}},
    ...
  }},
  "progression_tips": ["建议1", "建议2"]
}}
只输出 JSON，不要添加任何其他文字。"""

    agent_result = await agent.ainvoke({"messages": [HumanMessage(content=task)]})
    raw_content = agent_result["messages"][-1].content

    # 提取 JSON 块
    if "```json" in raw_content:
        raw_content = raw_content.split("```json")[1].split("```")[0]
    elif "```" in raw_content:
        raw_content = raw_content.split("```")[1].split("```")[0]

    plan_data = json.loads(raw_content.strip())
    plan_data["_mcp_framework"] = weekly_framework   # 保留 MCP 原始数据供调试
    return plan_data


def generate_fitness_plan(state: FitnessPlannerState) -> FitnessPlannerState:
    """LangGraph 同步节点：MCP exercise tools + ReAct agent 生成健身计划。"""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    goal = state.get("fitness_goal", "maintain")

    try:
        plan_data = run_async(_async_build_plan(profile, metrics, goal))
    except Exception as e:
        plan_data = {"error": str(e)}

    return {**state, "fitness_plan": plan_data, "current_step": "fitness_plan_generated"}
