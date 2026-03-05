"""页面3: AI 健身计划"""
import json
import streamlit as st
from database.db import get_profile, save_fitness_plan, get_active_fitness_plan, get_body_records

st.set_page_config(page_title="健身计划", page_icon="🏋️")
st.title("🏋️ AI 健身计划")

profile = get_profile()
if not profile:
    st.warning("⚠️ 请先在「用户资料」页面填写基本信息")
    st.stop()

# ── 显示现有计划 ─────────────────────────────────────────────────────────────
existing_plan = get_active_fitness_plan(profile.id)
if existing_plan and existing_plan.plan_data:
    st.success(f"✅ 当前有效计划（生成于 {existing_plan.created_at.strftime('%Y-%m-%d')}）")

    plan = existing_plan.plan_data
    if "error" not in plan:
        st.info(f"**训练方式**: {plan.get('split_type', '')}  \n{plan.get('weekly_summary', '')}")

        schedule = plan.get("schedule", {})
        if schedule:
            tabs = st.tabs(list(schedule.keys()))
            for tab, (day, day_plan) in zip(tabs, schedule.items()):
                with tab:
                    if day_plan.get("type") == "rest":
                        st.markdown("🛌 **休息日** — 适当拉伸或轻度活动")
                    else:
                        muscles = ", ".join(day_plan.get("muscle_groups", []))
                        st.markdown(f"**训练部位**: {muscles}")
                        exercises = day_plan.get("exercises", [])
                        if exercises:
                            for ex in exercises:
                                with st.container():
                                    st.markdown(f"**{ex.get('name')}** — {ex.get('sets')} 组 × {ex.get('reps')} 次 | 休息 {ex.get('rest_sec', 60)}秒")
                                    if ex.get("tips"):
                                        st.caption(f"💡 {ex.get('tips')}")

        tips = plan.get("progression_tips", [])
        if tips:
            with st.expander("📌 进阶建议"):
                for tip in tips:
                    st.markdown(f"- {tip}")
    else:
        st.json(plan)

st.markdown("---")

# ── 生成新计划 ───────────────────────────────────────────────────────────────
st.subheader("🤖 生成新计划")

records = get_body_records(profile.id, limit=1)
latest_weight = records[0].weight_kg if records else st.session_state.get("current_weight", 70.0)

goal_map = {
    "lose_fat": "🔥 减脂",
    "gain_muscle": "💪 增肌",
    "maintain": "⚖️ 维持",
    "endurance": "🏃 耐力",
}

col1, col2 = st.columns(2)
with col1:
    goal = st.selectbox(
        "本次目标",
        list(goal_map.keys()),
        index=list(goal_map.keys()).index(profile.goal or "lose_fat"),
        format_func=lambda x: goal_map[x],
    )
    days_per_week = st.slider("每周训练天数", 1, 7, value=3)
with col2:
    weight_kg = st.number_input("当前体重 (kg)", 30.0, 300.0, value=float(latest_weight), step=0.1)
    st.info(f"身高: {profile.height_cm} cm | 年龄: {profile.age} 岁 | 性别: {'男' if profile.gender == 'male' else '女'}")

if st.button("🚀 AI 生成健身计划", type="primary"):
    import os
    if not os.getenv("OPENAI_API_KEY"):
        st.error("❌ 未配置 OPENAI_API_KEY，无法使用 AI 生成功能")
    else:
        with st.spinner("AI 正在为您设计专属健身计划..."):
            from agents.graph import run_planner
            user_profile = {
                "name": profile.name,
                "age": profile.age,
                "gender": profile.gender,
                "height_cm": profile.height_cm,
                "weight_kg": weight_kg,
                "activity_level": profile.activity_level,
                "days_per_week": days_per_week,
                "health_notes": profile.health_notes or "",
            }
            result = run_planner(user_profile, goal)
            fitness_plan = result.get("fitness_plan", {})

            if "error" not in fitness_plan:
                save_fitness_plan(profile.id, fitness_plan)
                st.success("✅ 健身计划已生成并保存！")
                st.rerun()
            else:
                st.error(f"生成失败: {fitness_plan.get('error')}")
                st.json(fitness_plan)
