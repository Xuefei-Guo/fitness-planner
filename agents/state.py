"""LangGraph State 定义"""
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class FitnessPlannerState(TypedDict):
    # 对话消息历史
    messages: Annotated[list, add_messages]
    # 用户基本资料
    user_profile: dict
    # 身体指标计算结果 (BMI, TDEE, 体脂率等)
    health_metrics: dict
    # 用户目标 lose_fat / gain_muscle / maintain / endurance
    fitness_goal: str
    # 生成的健身计划
    fitness_plan: dict
    # 生成的营养计划
    nutrition_plan: dict
    # 当前步骤
    current_step: str
    # Agent 输出的文字说明
    summary: str
    # 错误信息
    error: str
