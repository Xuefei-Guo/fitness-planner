"""
LangGraph 主工作流

数据流转：
  analyze_profile  → (MCP calculator_server) 计算 BMI/TDEE/宏量
  generate_fitness_plan → (MCP exercise_server + ReAct Agent) 生成训练计划
  generate_nutrition_plan → (MCP nutrition_server + ReAct Agent) 生成营养计划
"""
import os
from langgraph.graph import StateGraph, END
from agents.state import FitnessPlannerState
from agents.nodes.profile_analyzer import analyze_profile
from agents.nodes.fitness_planner import generate_fitness_plan
from agents.nodes.nutrition_planner import generate_nutrition_plan


def route_after_profile(state: FitnessPlannerState) -> str:
    """分析完 profile 后决定下一步"""
    if state.get("error"):
        return END
    return "generate_fitness_plan"


def route_after_fitness(state: FitnessPlannerState) -> str:
    if state.get("error"):
        return END
    return "generate_nutrition_plan"


def build_planner_graph() -> StateGraph:
    """构建计划生成工作流 (profile → fitness_plan → nutrition_plan)"""
    builder = StateGraph(FitnessPlannerState)

    builder.add_node("analyze_profile", analyze_profile)
    builder.add_node("generate_fitness_plan", generate_fitness_plan)
    builder.add_node("generate_nutrition_plan", generate_nutrition_plan)

    builder.set_entry_point("analyze_profile")
    builder.add_conditional_edges("analyze_profile", route_after_profile)
    builder.add_conditional_edges("generate_fitness_plan", route_after_fitness)
    builder.add_edge("generate_nutrition_plan", END)

    return builder.compile()


# 单例 graph（延迟初始化）
_graph = None


def get_planner_graph():
    global _graph
    if _graph is None:
        _graph = build_planner_graph()
    return _graph


def run_planner(user_profile: dict, fitness_goal: str) -> FitnessPlannerState:
    """对外接口：输入用户资料，返回完整计划 State"""
    graph = get_planner_graph()
    initial_state: FitnessPlannerState = {
        "messages": [],
        "user_profile": user_profile,
        "health_metrics": {},
        "fitness_goal": fitness_goal,
        "fitness_plan": {},
        "nutrition_plan": {},
        "current_step": "start",
        "summary": "",
        "error": "",
    }
    result = graph.invoke(initial_state)
    return result
