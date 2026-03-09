"""
Page 4: AI Nutrition Plan
================================================================================
Summary
-------
Streamlit page for viewing and regenerating the user's AI-generated daily
nutrition plan.

On load, the active nutrition plan is fetched from the database and displayed:
- Macro summary metric cards (calories, protein, carbs, fat)
- Macro distribution pie chart (Plotly)
- Per-meal tabs (breakfast / lunch / dinner / snack) each showing a food
  dataframe with amount, calories, and macro columns
- A "Diet Tips" expander with plan-level dietary guidance

The "Generate New Plan" section lets the user adjust goal and current weight
before triggering the nutrition-only LangGraph pipeline:

    run_plan(user_profile, goal, mode="nutrition")
        └─ analyze_profile         (MCP calculator_server)
        └─ generate_nutrition_plan (MCP nutrition_server + ReAct agent)

The `nutrition_plan` dict from the result is unpacked and persisted via
`save_nutrition_plan` (macro columns + full JSON in `meal_plan`), then the
page re-runs to display the new plan immediately.

Generating state is tracked in `st.session_state["generating_nutrition"]` to
disable the button and prevent duplicate submissions.
"""
import os
import pandas as pd
import streamlit as st
from database.db import get_profile, save_nutrition_plan, get_active_nutrition_plan, get_body_records
from utils.charts import plot_nutrition_macros
from utils.time_utils import format_utc_naive_as_local
from agents.graph import run_plan

st.set_page_config(page_title="AI Nutrition Plan", page_icon="🥗")
st.title("🥗 AI Nutrition Plan")

profile = get_profile()
if not profile:
    st.warning("⚠️ Please fill in basic information on the 'User Profile' page first")
    st.stop()

# ── Display existing plan ──────────────────────────────────────────────────────
existing = get_active_nutrition_plan(profile.id)
if existing:
    st.success(f"✅ Current Nutrition Plan (Generated on {format_utc_naive_as_local(existing.created_at)})")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Daily Calories", f"{existing.daily_calories} kcal")
    col2.metric("Protein", f"{existing.protein_g} g")
    col3.metric("Carbohydrates", f"{existing.carbs_g} g")
    col4.metric("Fat", f"{existing.fat_g} g")

    if existing.protein_g and existing.carbs_g and existing.fat_g:
        st.plotly_chart(
            plot_nutrition_macros(existing.protein_g, existing.carbs_g, existing.fat_g),
            width='stretch'
        )

    # Display meal details
    meal_plan = existing.meal_plan or {}
    # LLM returns meals nested under "meals" key; fall back to top-level for legacy data
    meals_data = meal_plan.get("meals", meal_plan)
    if meals_data:
        meal_labels = {
            "breakfast": "🌅 Breakfast",
            "lunch": "☀️ Lunch",
            "dinner": "🌙 Dinner",
            "snack": "🍎 Snack",
        }
        meal_order = ["breakfast", "lunch", "dinner", "snack"]
        available_meals = [m for m in meal_order if m in meals_data]
        if available_meals:
            tabs = st.tabs([meal_labels.get(m, m) for m in available_meals])
            for tab, meal_key in zip(tabs, available_meals):
                meal = meals_data[meal_key]
                with tab:
                    st.markdown(f"**Target Calories**: {meal.get('calories', 0)} kcal")
                    foods = meal.get("foods", [])
                    if foods:
                        df = pd.DataFrame(foods)
                        display_cols = [c for c in ["name", "amount", "calories", "protein_g", "carbs_g", "fat_g"] if c in df.columns]
                        st.dataframe(df[display_cols].rename(columns={
                            "name": "Food", "amount": "Amount", "calories": "Calories (kcal)",
                            "protein_g": "Protein (g)", "carbs_g": "Carbohydrates (g)", "fat_g": "Fat (g)"
                        }), width='stretch')
                    if meal.get("tips"):
                        st.caption(f"💡 {meal['tips']}")

        # Diet tips
        diet_tips = meal_plan.get("diet_tips", [])
        if diet_tips:
            with st.expander("📌 Diet Tips"):
                for tip in diet_tips:
                    st.markdown(f"- {tip}")

st.markdown("---")

# ── Generate new plan ───────────────────────────────────────────────────────────
st.subheader("🤖 Generate New Nutrition Plan")

records = get_body_records(profile.id, limit=1)
latest_weight = records[0].weight_kg if records else st.session_state.get("current_weight", 70.0)

goal_map = {"lose_fat": "🔥 Lose Fat", "gain_muscle": "💪 Gain Muscle", "maintain": "⚖️ Maintain", "endurance": "🏃 Build Endurance"}

col1, col2 = st.columns(2)
with col1:
    goal = st.selectbox("Goal", list(goal_map.keys()),
                        index=list(goal_map.keys()).index(profile.goal or "lose_fat"),
                        format_func=lambda x: goal_map[x])
with col2:
    weight_kg = st.number_input("Current Weight (kg)", 30.0, 300.0, value=float(latest_weight), step=0.1)

generating = st.session_state.get("generating_nutrition", False)

if st.button("🚀 AI Generate Nutrition Plan", type="primary", disabled=generating):
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.error("❌ ANTHROPIC_API_KEY is not configured")
    else:
        st.session_state["generating_nutrition"] = True
        with st.spinner("AI is generating your personalized nutrition plan..."):
            try:
                user_profile = {
                    "name": profile.name,
                    "age": profile.age,
                    "gender": profile.gender,
                    "height_cm": profile.height_cm,
                    "weight_kg": weight_kg,
                    "activity_level": profile.activity_level,
                    "days_per_week": profile.days_per_week or 3,
                    "health_notes": profile.health_notes or "",
                }
                result = run_plan(user_profile, goal, mode="nutrition")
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
                    st.success("✅ Nutrition plan generated and saved!")
                    st.rerun()
                else:
                    st.error(f"Generation failed: {nutrition_plan.get('error', 'Unknown error')}")
            finally:
                st.session_state["generating_nutrition"] = False
