"""节点: LLM 评估用户进度并给出建议"""
import os
import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import FitnessPlannerState
from utils.prompts import PROGRESS_EVAL_SYSTEM_PROMPT


def evaluate_progress(state: FitnessPlannerState) -> FitnessPlannerState:
    """分析历史记录，生成进度评估和调整建议"""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    messages_history = state.get("messages", [])

    # 从消息中提取进度数据
    progress_data = None
    for msg in reversed(messages_history):
        content = getattr(msg, "content", "")
        if isinstance(content, str) and "body_records" in content:
            try:
                progress_data = json.loads(content)
                break
            except Exception:
                pass

    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.4,
    )

    user_content = f"""
用户: {profile.get("name", "用户")}
目标: {state.get("fitness_goal", "maintain")}
当前 BMI: {metrics.get("bmi", "未知")}

进度数据: {json.dumps(progress_data or {}, ensure_ascii=False)}

请提供：
1. 进度评估（是否按预期进行）
2. 数据趋势分析
3. 计划调整建议
4. 激励语

返回 JSON：
{{
  "assessment": "评估结论",
  "trend": "positive/negative/stable",
  "trend_detail": "趋势详情",
  "adjustments": ["建议1", "建议2"],
  "motivation": "激励语"
}}
"""

    messages = [
        SystemMessage(content=PROGRESS_EVAL_SYSTEM_PROMPT),
        HumanMessage(content=user_content),
    ]

    try:
        response = llm.invoke(messages)
        content = response.content
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        evaluation = json.loads(content.strip())
    except Exception as e:
        evaluation = {"assessment": "评估暂时不可用", "error": str(e)}

    return {**state, "summary": json.dumps(evaluation, ensure_ascii=False), "current_step": "progress_evaluated"}
