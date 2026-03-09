"""
Page 6: Progress Report
================================================================================
Summary
-------
Streamlit page that consolidates the user's fitness progress into a single view.

On load (requires ≥1 body record):
- Key metric cards: current weight (delta vs. first record), BMI, body fat %, and
  total record days
- Two tabbed Plotly charts — weight trend over time, and weight + body fat % overlay

AI Evaluation section:
- Triggered by a button; calls `run_plan(..., mode="progress")` from the LangGraph
  progress_graph workflow, passing the last 90 body records and user profile data
- The agent returns a JSON summary with keys: `trend` (positive/negative/stable),
  `assessment`, `trend_detail`, `adjustments` (list), and `motivation`
- The trend drives the Streamlit alert colour (success / error / info)
- Parse errors fall back to rendering the raw summary string

Plan summary section:
- Shows whether an active fitness plan and active nutrition plan exist, with
  key stats (split type, daily calories, macro breakdown P/C/F)
"""
import json
import os
import streamlit as st
from agents.graph import run_plan
from database.db import get_profile, get_body_records, get_active_fitness_plan, get_active_nutrition_plan
from utils.charts import plot_weight_trend, plot_body_composition
from utils.time_utils import format_utc_naive_as_local

st.set_page_config(page_title="Progress Report", page_icon="📈")
st.title("📈 Progress Report")

profile = get_profile()
if not profile:
    st.warning("⚠️ Please fill in basic information on the 'User Profile' page first")
    st.stop()

records = get_body_records(profile.id, limit=90)
if not records:
    st.info("No body data available. Please log data on the 'Body Tracking' page.")
    st.stop()

# ── Key metrics ─────────────────────────────────────────────────────────────────
latest = records[0]
first = records[-1]

st.subheader("📊 Key Metrics")
col1, col2, col3, col4 = st.columns(4)

weight_delta = round((latest.weight_kg or 0) - (first.weight_kg or 0), 1) if len(records) > 1 else 0
# For lose_fat goal, weight decrease is positive progress — invert the delta colour
weight_delta_color = "inverse" if (profile.goal == "lose_fat" and weight_delta != 0) else "normal"
col1.metric("Current Weight", f"{latest.weight_kg} kg",
            delta=f"{weight_delta:+.1f} kg" if weight_delta != 0 else None,
            delta_color=weight_delta_color)
col2.metric("Current BMI", f"{latest.bmi or '-'}")
col3.metric("Body Fat Percentage", f"{latest.body_fat_pct or '-'}%")
col4.metric("Record Days", f"{len(records)} days")

# ── Trend charts ───────────────────────────────────────────────────────────────────
records_dict = [
    {"recorded_at": r.recorded_at, "weight_kg": r.weight_kg,
     "body_fat_pct": r.body_fat_pct, "bmi": r.bmi}
    for r in records
]

tab1, tab2 = st.tabs(["Weight Trend", "Weight + Body Fat Percentage"])
with tab1:
    st.plotly_chart(plot_weight_trend(records_dict), width='stretch')
with tab2:
    st.plotly_chart(plot_body_composition(records_dict), width='stretch')

st.markdown("---")

# ── AI progress evaluation ──────────────────────────────────────────────────────────────
st.subheader("🤖 AI Progress Evaluation")

if st.button("📊 Get AI Evaluation Report", type="primary"):
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.error("❌ ANTHROPIC_API_KEY is not configured.")
    else:
        with st.spinner("AI is analyzing your progress data..."):
            # Serialize ORM objects to plain dicts for the agent
            body_records_data = [
                {
                    "date": str(r.recorded_at),
                    "weight_kg": r.weight_kg,
                    "body_fat_pct": r.body_fat_pct,
                    "muscle_mass_kg": r.muscle_mass_kg,
                    "bmi": r.bmi,
                }
                for r in records
            ]
            user_profile_data = {
                "name": profile.name,
                "age": profile.age,
                "gender": profile.gender,
                "height_cm": profile.height_cm,
                "weight_kg": latest.weight_kg or profile.weight_kg,
                "activity_level": profile.activity_level,
                "days_per_week": profile.days_per_week or 3,
                "health_notes": profile.health_notes or "",
            }

            result = run_plan(
                user_profile_data,
                profile.goal or "maintain",
                mode="progress",
                body_records=body_records_data,
            )

            try:
                eval_data = json.loads(result.get("summary", "{}"))

                trend_color = {"positive": "success", "negative": "error", "stable": "info"}.get(
                    eval_data.get("trend", "stable"), "info"
                )
                st.subheader("Evaluation Results")
                getattr(st, trend_color)(eval_data.get("assessment", ""))

                if eval_data.get("trend_detail"):
                    st.markdown(f"**Trend Analysis**: {eval_data['trend_detail']}")

                adjustments = eval_data.get("adjustments", [])
                if adjustments:
                    st.subheader("💡 Adjustment Suggestions")
                    for adj in adjustments:
                        st.markdown(f"- {adj}")

                if eval_data.get("motivation"):
                    st.info(f"💪 {eval_data['motivation']}")

            except Exception as exc:
                st.error(f"Failed to parse evaluation results: {exc}")
                st.markdown(result.get("summary", ""))

# ── Plan summary ─────────────────────────────────────────────────────────────────
st.markdown("---")
fitness_plan = get_active_fitness_plan(profile.id)
nutrition_plan = get_active_nutrition_plan(profile.id)

col1, col2 = st.columns(2)
with col1:
    if fitness_plan:
        st.success(f"✅ Fitness plan is active | Generated on {format_utc_naive_as_local(fitness_plan.created_at)}")
        plan_data = fitness_plan.plan_data or {}
        st.caption(plan_data.get("split_type", ""))
    else:
        st.warning("⚠️ No active fitness plan generated yet. Please generate one on the 'Fitness Plan' page.")

with col2:
    if nutrition_plan:
        st.success(f"✅ Nutrition plan is active | {nutrition_plan.daily_calories} kcal/day")
        st.caption(f"P:{nutrition_plan.protein_g}g C:{nutrition_plan.carbs_g}g F:{nutrition_plan.fat_g}g")
    else:
        st.warning("⚠️ No active nutrition plan generated yet. Please generate one on the 'Nutrition Plan' page.")
