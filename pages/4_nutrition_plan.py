"""页面4: AI 营养计划"""
import streamlit as st
from database.db import get_profile, save_nutrition_plan, get_active_nutrition_plan, get_body_records
from utils.charts import plot_nutrition_macros

st.set_page_config(page_title="营养计划", page_icon="🥗")
st.title("🥗 AI 营养计划")

profile = get_profile()
if not profile:
    st.warning("⚠️ 请先在「用户资料」页面填写基本信息")
    st.stop()

# ── 显示现有计划 ─────────────────────────────────────────────────────────────
existing = get_active_nutrition_plan(profile.id)
if existing:
    st.success(f"✅ 当前营养计划（生成于 {existing.created_at.strftime('%Y-%m-%d')}）")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("每日热量", f"{existing.daily_calories} kcal")
    col2.metric("蛋白质", f"{existing.protein_g} g")
    col3.metric("碳水", f"{existing.carbs_g} g")
    col4.metric("脂肪", f"{existing.fat_g} g")

    if existing.protein_g and existing.carbs_g and existing.fat_g:
        st.plotly_chart(
            plot_nutrition_macros(existing.protein_g, existing.carbs_g, existing.fat_g),
            use_container_width=True
        )

    # 展示餐食详情
    meal_plan = existing.meal_plan or {}
    if meal_plan:
        meal_labels = {
            "breakfast": "🌅 早餐",
            "lunch": "☀️ 午餐",
            "dinner": "🌙 晚餐",
            "snack": "🍎 加餐",
        }
        meal_order = ["breakfast", "lunch", "dinner", "snack"]
        available_meals = [m for m in meal_order if m in meal_plan]
        if available_meals:
            tabs = st.tabs([meal_labels.get(m, m) for m in available_meals])
            for tab, meal_key in zip(tabs, available_meals):
                meal = meal_plan[meal_key]
                with tab:
                    st.markdown(f"**目标热量**: {meal.get('calories', 0)} kcal")
                    foods = meal.get("foods", [])
                    if foods:
                        import pandas as pd
                        df = pd.DataFrame(foods)
                        display_cols = [c for c in ["name", "amount", "calories", "protein_g", "carbs_g", "fat_g"] if c in df.columns]
                        st.dataframe(df[display_cols].rename(columns={
                            "name": "食物", "amount": "份量", "calories": "热量(kcal)",
                            "protein_g": "蛋白质(g)", "carbs_g": "碳水(g)", "fat_g": "脂肪(g)"
                        }), use_container_width=True)
                    if meal.get("tips"):
                        st.caption(f"💡 {meal['tips']}")

        # 饮食建议
        diet_tips = meal_plan.get("diet_tips", [])
        if diet_tips:
            with st.expander("📌 饮食注意事项"):
                for tip in diet_tips:
                    st.markdown(f"- {tip}")

st.markdown("---")

# ── 生成新计划 ───────────────────────────────────────────────────────────────
st.subheader("🤖 生成新营养计划")

records = get_body_records(profile.id, limit=1)
latest_weight = records[0].weight_kg if records else st.session_state.get("current_weight", 70.0)

goal_map = {"lose_fat": "🔥 减脂", "gain_muscle": "💪 增肌", "maintain": "⚖️ 维持", "endurance": "🏃 耐力"}

col1, col2 = st.columns(2)
with col1:
    goal = st.selectbox("目标", list(goal_map.keys()),
                        index=list(goal_map.keys()).index(profile.goal or "lose_fat"),
                        format_func=lambda x: goal_map[x])
with col2:
    weight_kg = st.number_input("当前体重 (kg)", 30.0, 300.0, value=float(latest_weight), step=0.1)

if st.button("🚀 AI 生成营养计划", type="primary"):
    import os
    if not os.getenv("OPENAI_API_KEY"):
        st.error("❌ 未配置 OPENAI_API_KEY")
    else:
        with st.spinner("AI 营养师正在为您定制饮食方案..."):
            from agents.graph import run_planner
            user_profile = {
                "name": profile.name,
                "age": profile.age,
                "gender": profile.gender,
                "height_cm": profile.height_cm,
                "weight_kg": weight_kg,
                "activity_level": profile.activity_level,
                "days_per_week": 3,
                "health_notes": profile.health_notes or "",
            }
            result = run_planner(user_profile, goal)
            nutrition_plan = result.get("nutrition_plan", {})
            metrics = result.get("health_metrics", {})

            if nutrition_plan and "error" not in nutrition_plan:
                plan_data = {
                    "daily_calories": nutrition_plan.get("daily_calories", metrics.get("target_calories")),
                    "protein_g": nutrition_plan.get("daily_macros", {}).get("protein_g"),
                    "carbs_g": nutrition_plan.get("daily_macros", {}).get("carbs_g"),
                    "fat_g": nutrition_plan.get("daily_macros", {}).get("fat_g"),
                    "meal_plan": nutrition_plan,
                }
                save_nutrition_plan(profile.id, plan_data)
                st.success("✅ 营养计划已生成并保存！")
                st.rerun()
            else:
                st.error(f"生成失败: {nutrition_plan.get('error', '未知错误')}")
