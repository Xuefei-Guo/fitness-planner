"""页面7: AI 对话助手"""
import os
import streamlit as st
from database.db import get_profile, get_active_fitness_plan, get_active_nutrition_plan

st.set_page_config(page_title="AI 助手", page_icon="💬")
st.title("💬 AI 健身营养助手")
st.caption("随时向 AI 提问关于健身、营养、计划调整的任何问题")

if not os.getenv("OPENAI_API_KEY"):
    st.error("❌ 未配置 OPENAI_API_KEY，请在 .env 文件中配置后重启应用")
    st.stop()

profile = get_profile()

# ── 构建系统上下文 ────────────────────────────────────────────────────────────
def build_system_context() -> str:
    from utils.prompts import CHAT_SYSTEM_PROMPT
    context = CHAT_SYSTEM_PROMPT

    if profile:
        context += f"""

用户资料：
- 姓名: {profile.name}，{profile.age}岁，{'男' if profile.gender == 'male' else '女'}
- 身高: {profile.height_cm}cm，活动水平: {profile.activity_level}
- 健身目标: {profile.goal}
- 健康备注: {profile.health_notes or '无'}
"""
        fitness_plan = get_active_fitness_plan(profile.id)
        if fitness_plan and fitness_plan.plan_data:
            plan = fitness_plan.plan_data
            context += f"\n当前健身计划: {plan.get('split_type', '')} — {plan.get('weekly_summary', '')}"

        nutrition_plan = get_active_nutrition_plan(profile.id)
        if nutrition_plan:
            context += f"\n当前营养目标: {nutrition_plan.daily_calories}kcal/天，蛋白质{nutrition_plan.protein_g}g, 碳水{nutrition_plan.carbs_g}g, 脂肪{nutrition_plan.fat_g}g"

    return context


# ── 初始化消息历史 ────────────────────────────────────────────────────────────
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
    welcome = "你好！我是你的 AI 健身营养助手 💪\n\n我已了解你的基本资料和当前计划，可以帮你：\n- 解答健身和营养问题\n- 解释当前计划的细节\n- 提供饮食和训练建议\n- 分析你的进度数据\n\n有什么想问的吗？"
    st.session_state.chat_messages.append({"role": "assistant", "content": welcome})

# ── 显示历史消息 ──────────────────────────────────────────────────────────────
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ── 用户输入 ─────────────────────────────────────────────────────────────────
if prompt := st.chat_input("输入你的问题..."):
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 调用 LLM
    with st.chat_message("assistant"):
        with st.spinner("思考中..."):
            from langchain_openai import ChatOpenAI
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

            llm = ChatOpenAI(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0.5,
                streaming=True,
            )

            # 构建消息列表
            lc_messages = [SystemMessage(content=build_system_context())]
            for m in st.session_state.chat_messages[:-1]:  # 排除最新的用户消息
                if m["role"] == "user":
                    lc_messages.append(HumanMessage(content=m["content"]))
                else:
                    lc_messages.append(AIMessage(content=m["content"]))
            lc_messages.append(HumanMessage(content=prompt))

            response = st.write_stream(llm.stream(lc_messages))

    st.session_state.chat_messages.append({"role": "assistant", "content": response})

# ── 清除历史 ──────────────────────────────────────────────────────────────────
if st.sidebar.button("🗑️ 清除对话历史"):
    st.session_state.chat_messages = []
    st.rerun()
