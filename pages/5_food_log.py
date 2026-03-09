"""
Page 5: Food Log
================================================================================
Summary
-------
Streamlit page for logging individual food entries and reviewing daily intake.

On load, all food entries for the selected date are fetched and summarised:
- Macro metric cards (calories vs. plan target, protein, carbs, fat)
- Daily food log bar chart (Plotly), only shown when entries exist

The "Add Food Entry" form collects meal type, food name, amount (g), and
manual macro values (calories, protein, carbs, fat).  On submission the entry
is written to the database with a `logged_at` timestamp that combines the
selected date with the current UTC wall-clock time, so entries always appear
under the correct calendar day regardless of timezone.

A full food log table is shown below the form when entries exist for the
selected date, with meal-type labels localised to English display names.

Target calories are read from the active nutrition plan (0 if none exists) and
used to show a delta on the calorie metric card.
"""
import pandas as pd
import streamlit as st
from datetime import date, datetime, timezone
from database.db import get_profile, add_food_log, get_food_logs, get_active_nutrition_plan
from utils.charts import plot_daily_food_log

st.set_page_config(page_title="Food Log", page_icon="🍽️")
st.title("🍽️ Food Log")

profile = get_profile()
if not profile:
    st.warning("⚠️ Please fill in your basic information on the 'User Profile' page")
    st.stop()

nutrition_plan = get_active_nutrition_plan(profile.id)
target_calories = nutrition_plan.daily_calories if nutrition_plan else 0

# ── Date selection ──────────────────────────────────────────────────────────────
selected_date = st.date_input("Select Date", value=date.today())
date_str = selected_date.strftime("%Y-%m-%d")

# ── Today's summary ─────────────────────────────────────────────────────────────
today_logs = get_food_logs(profile.id, date_str)
logs_dict = [
    {
        "meal_type": l.meal_type,
        "food_name": l.food_name,
        "amount_g": l.amount_g,
        "calories": l.calories or 0,
        "protein_g": l.protein_g or 0,
        "carbs_g": l.carbs_g or 0,
        "fat_g": l.fat_g or 0,
    }
    for l in today_logs
]

total_cal = sum(l["calories"] for l in logs_dict)
total_protein = sum(l["protein_g"] for l in logs_dict)
total_carbs = sum(l["carbs_g"] for l in logs_dict)
total_fat = sum(l["fat_g"] for l in logs_dict)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Today's Calories", f"{total_cal:.0f} kcal",
            delta=f"{total_cal - target_calories:.0f} vs Target" if target_calories else None)
col2.metric("Protein", f"{total_protein:.1f} g")
col3.metric("Carbohydrates", f"{total_carbs:.1f} g")
col4.metric("Fat", f"{total_fat:.1f} g")

if today_logs:
    st.plotly_chart(
        plot_daily_food_log(logs_dict, target_calories),
        width='stretch'
    )

st.markdown("---")

# ── Add new food entry ────────────────────────────────────────────────────────────
st.subheader("➕ Add Food Entry")

with st.form("food_log_form"):
    col1, col2 = st.columns(2)
    with col1:
        meal_type = st.selectbox(
            "Meal Type",
            ["breakfast", "lunch", "dinner", "snack"],
            format_func=lambda x: {"breakfast": "🌅 Breakfast", "lunch": "☀️ Lunch",
                                    "dinner": "🌙 Dinner", "snack": "🍎 Snack"}[x]
        )
        food_name = st.text_input("Food Name", placeholder="e.g., Chicken Breast")
        amount_g = st.number_input("Amount (g)", 1.0, 2000.0, value=100.0, step=5.0)
    with col2:
        calories = st.number_input("Calories (kcal)", 0.0, 2000.0, value=0.0, step=1.0)
        protein_g = st.number_input("Protein (g)", 0.0, 200.0, value=0.0, step=0.1)
        carbs_g = st.number_input("Carbohydrates (g)", 0.0, 300.0, value=0.0, step=0.1)
        fat_g = st.number_input("Fat (g)", 0.0, 100.0, value=0.0, step=0.1)

    submitted = st.form_submit_button("💾 Save", type="primary")

if submitted:
    if not food_name:
        st.error("Please enter a food name")
    else:
        log_data = {
            "meal_type": meal_type,
            "food_name": food_name,
            "amount_g": amount_g,
            "calories": calories,
            "protein_g": protein_g,
            "carbs_g": carbs_g,
            "fat_g": fat_g,
        }
        # Store as UTC-naive datetime to match database defaults
        now_utc = datetime.now(timezone.utc)
        log_data["logged_at"] = datetime.combine(selected_date, now_utc.time()).replace(tzinfo=None)
        add_food_log(profile.id, log_data)
        st.success(f"✅ Successfully logged {food_name} ({amount_g}g, {calories:.0f}kcal)")
        st.rerun()

# ── Today's food log list ─────────────────────────────────────────────────────────
if today_logs:
    st.markdown("---")
    st.subheader(f"📋 {date_str} Food Log")
    df = pd.DataFrame(logs_dict)
    df["meal_type"] = df["meal_type"].map(
        {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner", "snack": "Snack"}
    )
    st.dataframe(df.rename(columns={
        "meal_type": "Meal Type", "food_name": "Food", "amount_g": "Amount (g)",
        "calories": "Calories (kcal)", "protein_g": "Protein (g)", "carbs_g": "Carbohydrates (g)", "fat_g": "Fat (g)"
    }), width='stretch')
