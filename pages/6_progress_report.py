"""页面6: 进度报告"""
import json
import streamlit as st
from database.db import get_profile, get_body_records, get_active_fitness_plan, get_active_nutrition_plan
from utils.charts import plot_weight_trend, plot_body_composition

st.set_page_config(page_title="进度报告", page_icon="📈")
st.title("📈 进度报告")

profile = get_profile()
if not profile:
    st.warning("⚠️ 请先在「用户资料」页面填写基本信息")
    st.stop()

records = get_body_records(profile.id, limit=90)
if not records:
    st.info("暂无身体数据，请先在「身体追踪」页面录入数据。")
    st.stop()

# ── 关键指标 ─────────────────────────────────────────────────────────────────
latest = records[0]
first = records[-1]

st.subheader("📊 关键指标变化")
col1, col2, col3, col4 = st.columns(4)

weight_delta = round((latest.weight_kg or 0) - (first.weight_kg or 0), 1) if len(records) > 1 else 0
col1.metric("当前体重", f"{latest.weight_kg} kg", delta=f"{weight_delta:+.1f} kg" if weight_delta != 0 else None)
col2.metric("当前 BMI", f"{latest.bmi or '-'}")
col3.metric("体脂率", f"{latest.body_fat_pct or '-'}%")
col4.metric("记录天数", f"{len(records)} 天")

# ── 趋势图 ───────────────────────────────────────────────────────────────────
records_dict = [
    {"recorded_at": r.recorded_at, "weight_kg": r.weight_kg,
     "body_fat_pct": r.body_fat_pct, "bmi": r.bmi}
    for r in records
]

tab1, tab2 = st.tabs(["体重趋势", "体重 + 体脂率"])
with tab1:
    st.plotly_chart(plot_weight_trend(records_dict), use_container_width=True)
with tab2:
    st.plotly_chart(plot_body_composition(records_dict), use_container_width=True)

st.markdown("---")

# ── AI 进度评估 ──────────────────────────────────────────────────────────────
st.subheader("🤖 AI 进度评估")

if st.button("📊 获取 AI 评估报告", type="primary"):
    import os
    if not os.getenv("OPENAI_API_KEY"):
        st.error("❌ 未配置 OPENAI_API_KEY")
    else:
        with st.spinner("AI 正在分析您的进度数据..."):
            from langchain_openai import ChatOpenAI
            from langchain_core.messages import HumanMessage, SystemMessage
            from utils.prompts import PROGRESS_EVAL_SYSTEM_PROMPT

            llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.4)

            # 构造进度摘要
            progress_summary = {
                "user": profile.name,
                "goal": profile.goal,
                "days_tracked": len(records),
                "first_record": {"date": str(first.recorded_at), "weight": first.weight_kg, "bmi": first.bmi},
                "latest_record": {"date": str(latest.recorded_at), "weight": latest.weight_kg, "bmi": latest.bmi,
                                   "body_fat_pct": latest.body_fat_pct},
                "weight_change": weight_delta,
            }

            messages = [
                SystemMessage(content=PROGRESS_EVAL_SYSTEM_PROMPT),
                HumanMessage(content=f"请评估以下用户的健身进度：\n{json.dumps(progress_summary, ensure_ascii=False, indent=2)}"),
            ]
            response = llm.invoke(messages)
            content = response.content

            try:
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0]
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0]
                eval_data = json.loads(content.strip())

                trend_color = {"positive": "success", "negative": "error", "stable": "info"}.get(
                    eval_data.get("trend", "stable"), "info"
                )
                st.subheader("评估结果")
                getattr(st, trend_color)(eval_data.get("assessment", ""))

                if eval_data.get("trend_detail"):
                    st.markdown(f"**趋势分析**: {eval_data['trend_detail']}")

                adjustments = eval_data.get("adjustments", [])
                if adjustments:
                    st.subheader("💡 调整建议")
                    for adj in adjustments:
                        st.markdown(f"- {adj}")

                if eval_data.get("motivation"):
                    st.info(f"💪 {eval_data['motivation']}")

            except Exception:
                st.markdown(response.content)

# ── 计划摘要 ─────────────────────────────────────────────────────────────────
st.markdown("---")
fitness_plan = get_active_fitness_plan(profile.id)
nutrition_plan = get_active_nutrition_plan(profile.id)

col1, col2 = st.columns(2)
with col1:
    if fitness_plan:
        st.success(f"✅ 健身计划有效 | 生成于 {fitness_plan.created_at.strftime('%Y-%m-%d')}")
        plan_data = fitness_plan.plan_data or {}
        st.caption(plan_data.get("split_type", ""))
    else:
        st.warning("⚠️ 尚未生成健身计划")

with col2:
    if nutrition_plan:
        st.success(f"✅ 营养计划有效 | {nutrition_plan.daily_calories} kcal/天")
        st.caption(f"P:{nutrition_plan.protein_g}g C:{nutrition_plan.carbs_g}g F:{nutrition_plan.fat_g}g")
    else:
        st.warning("⚠️ 尚未生成营养计划")
