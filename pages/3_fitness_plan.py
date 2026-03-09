"""
Page 3: AI Fitness Plan
================================================================================
Summary
-------
Streamlit page for viewing and regenerating the user's AI-generated weekly
fitness plan.

On load, the active plan is fetched from the database and displayed with a
tab-per-weekday layout.  Each training-day tab lists exercises with sets, reps,
rest time, and coaching tips.  Rest days show a recovery reminder.  A
"Progression Tips" expander shows the plan-level guidance.

The "Generate New Plan" section lets the user adjust goal, training days, and
current weight before triggering the LangGraph planner pipeline:

    run_plan(user_profile, goal, mode="full")
    └─ analyze_profile  (MCP calculator_server)
    └─ generate_fitness_plan (MCP exercise_server + ReAct agent)
    └─ generate_nutrition_plan (MCP nutrition_server + ReAct agent)

The resulting `fitness_plan` dict is persisted via `save_fitness_plan` and the
page is re-run to display the new plan immediately.

Generating state is tracked in `st.session_state["generating_fitness"]` to
disable the button and prevent duplicate submissions.
"""
import os
import streamlit as st
from database.db import get_profile, save_fitness_plan, get_active_fitness_plan, get_body_records
from agents.graph import run_plan
from utils.time_utils import format_utc_naive_as_local

st.set_page_config(page_title="AI Fitness Plan", page_icon="🏋️")
st.title("🏋️ AI Fitness Plan")

profile = get_profile()
if not profile:
    st.warning("⚠️ Please fill in basic information on the 'User Profile' page first")
    st.stop()

# ── Display existing plan ──────────────────────────────────────────────────────
existing_plan = get_active_fitness_plan(profile.id)
if existing_plan and existing_plan.plan_data:
    st.success(f"✅ Current Active Plan (Generated on {format_utc_naive_as_local(existing_plan.created_at)})")

    plan = existing_plan.plan_data
    if "error" not in plan:
        st.info(f"**Training Style**: {plan.get('split_type', '')}  \n{plan.get('weekly_summary', '')}")

        schedule = plan.get("schedule", {})
        if schedule:
            tabs = st.tabs(list(schedule.keys()))
            for tab, (day, day_plan) in zip(tabs, schedule.items()):
                with tab:
                    if day_plan.get("type") == "rest":
                        st.markdown("🛌 **Rest Day** — Appropriate stretching or light activity")
                    else:
                        muscles = ", ".join(day_plan.get("muscle_groups", []))
                        st.markdown(f"**Training Areas**: {muscles}")
                        exercises = day_plan.get("exercises", [])
                        if exercises:
                            for ex in exercises:
                                with st.container():
                                    st.markdown(f"**{ex.get('name')}** — {ex.get('sets')} sets × {ex.get('reps')} reps | Rest {ex.get('rest_sec', 60)} sec")
                                    if ex.get("tips"):
                                        st.caption(f"💡 {ex.get('tips')}")

        tips = plan.get("progression_tips", [])
        if tips:
            with st.expander("📌 Progression Tips"):
                for tip in tips:
                    st.markdown(f"- {tip}")
    else:
        st.json(plan)

st.markdown("---")

# ── Generate new plan ───────────────────────────────────────────────────────────
st.subheader("🤖 Generate New Plan")

records = get_body_records(profile.id, limit=1)
latest_weight = records[0].weight_kg if records else st.session_state.get("current_weight", 70.0)

goal_map = {
    "lose_fat": "🔥 Lose Fat",
    "gain_muscle": "💪 Gain Muscle",
    "maintain": "⚖️ Maintain",
    "endurance": "🏃 Build Endurance",
}

col1, col2 = st.columns(2)
with col1:
    goal = st.selectbox(
        "Fitness Goal",
        list(goal_map.keys()),
        index=list(goal_map.keys()).index(profile.goal or "lose_fat"),
        format_func=lambda x: goal_map[x],
    )
    days_per_week = st.slider("Days per Week", 1, 6, value=min(profile.days_per_week or 3, 6))
with col2:
    weight_kg = st.number_input("Current Weight (kg)", 30.0, 300.0, value=float(latest_weight), step=0.1)
    st.info(f"Height: {profile.height_cm} cm | Age: {profile.age} | Gender: {'Male' if profile.gender == 'male' else 'Female'}")

generating = st.session_state.get("generating_fitness", False)

if st.button("🚀 Generate Fitness Plan", type="primary", disabled=generating):
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.error("❌ ANTHROPIC_API_KEY is not configured, cannot use AI to generate fitness plan")
    else:
        st.session_state["generating_fitness"] = True
        with st.spinner("AI is generating your personalized fitness plan..."):
            try:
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
                result = run_plan(user_profile, goal, mode="full")
                fitness_plan = result.get("fitness_plan", {})

                if "error" not in fitness_plan:
                    save_fitness_plan(profile.id, fitness_plan)
                    st.success("✅ Fitness plan generated and saved!")
                    st.rerun()
                else:
                    st.error(f"Generation failed: {fitness_plan.get('error')}")
                    st.json(fitness_plan)
            finally:
                st.session_state["generating_fitness"] = False
