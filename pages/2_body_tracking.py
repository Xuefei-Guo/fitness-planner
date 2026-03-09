"""
Page 2: Body Data Tracking
================================================================================
Summary
-------
Streamlit page for logging body measurements and visualising historical trends.

On load, the existing user profile is fetched to gate access and seed the
default weight field.  The page has two sections:

1. **Add New Record** (collapsible form)
   Collects weight, body fat %, muscle mass, waist/hip/chest circumferences,
   and a free-text notes field.  Computes BMI from height and weight before
   saving.  All optional numeric fields default to 0 in the UI and are stored
   as `None` in the DB when 0 is submitted.  Business-layer validation guards
   against physiologically implausible values before writing to the database.

2. **Historical Trends** (charts + latest record summary)
   Loads the most recent 90 records and renders:
   - Weight trend chart (Plotly)
   - Weight + body fat percentage chart (Plotly)
   - Latest record metric cards (weight, BMI, body fat %, recorded time)

Validation rules
----------------
- Body fat %   : 3 %–50 % (if provided)
- Muscle mass  : must be < body weight (if provided)
- Waist/hip/chest: 40–200 cm (if provided)
"""
import streamlit as st
from database.db import get_profile, add_body_record, get_body_records
from utils.charts import plot_weight_trend, plot_body_composition
from utils.time_utils import format_utc_naive_as_local

st.set_page_config(page_title="Body Tracking", page_icon="📊")
st.title("📊 Body Data Tracking")

profile = get_profile()
if not profile:
    st.warning("⚠️ Please fill in basic information on the 'User Profile' page first")
    st.stop()

# ── Add new record ──────────────────────────────────────────────────────────
with st.expander("➕ Add New Record", expanded=True):
    with st.form("body_record_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            weight_kg = st.number_input("Weight (kg)", 30.0, 300.0,
                                        value=st.session_state.get("current_weight", 70.0), step=0.1)
            body_fat_pct = st.number_input("Body Fat Percentage (%, 0 for not filled)", 0.0, 60.0, value=0.0, step=0.1)
            muscle_mass_kg = st.number_input("Muscle Mass (kg, optional)", 0.0, 150.0, value=0.0, step=0.1)
        with col2:
            waist_cm = st.number_input("Waist Circumference (cm, optional)", 0.0, 200.0, value=0.0, step=0.5)
            hip_cm = st.number_input("Hip Circumference (cm, optional)", 0.0, 200.0, value=0.0, step=0.5)
            chest_cm = st.number_input("Chest Circumference (cm, optional)", 0.0, 200.0, value=0.0, step=0.5)
        with col3:
            notes = st.text_area("Notes", height=120)

        submitted = st.form_submit_button("💾 Save Record", type="primary")

    if submitted:
        h = profile.height_cm or 170
        bmi = round(weight_kg / (h / 100) ** 2, 1)

        # ── Business-layer validation ───────────────────────────────────────────────
        errors = []
        if body_fat_pct > 0 and not (3.0 <= body_fat_pct <= 50.0):
            errors.append("Body fat percentage is out of the normal range (3%–50%). Please check the data.")
        if muscle_mass_kg > 0 and muscle_mass_kg >= weight_kg:
            errors.append("Muscle mass cannot be greater than or equal to weight. Please check the data.")
        if waist_cm > 0 and not (40.0 <= waist_cm <= 200.0):
            errors.append("Waist circumference is out of the normal range (40–200 cm). Please check the data.")
        if hip_cm > 0 and not (40.0 <= hip_cm <= 200.0):
            errors.append("Hip circumference is out of the normal range (40–200 cm). Please check the data.")
        if chest_cm > 0 and not (40.0 <= chest_cm <= 200.0):
            errors.append("Chest circumference is out of the normal range (40–200 cm). Please check the data.")

        if errors:
            for e in errors:
                st.error(e)
        else:
            record_data = {
                "weight_kg": weight_kg,
                "body_fat_pct": body_fat_pct if body_fat_pct > 0 else None,
                "muscle_mass_kg": muscle_mass_kg if muscle_mass_kg > 0 else None,
                "waist_cm": waist_cm if waist_cm > 0 else None,
                "hip_cm": hip_cm if hip_cm > 0 else None,
                "chest_cm": chest_cm if chest_cm > 0 else None,
                "bmi": bmi,
                "notes": notes,
            }
            add_body_record(profile.id, record_data)
            st.session_state["current_weight"] = weight_kg
            st.success(f"✅ Record saved! Current BMI: **{bmi}**")

# ── Historical charts ────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("📈 Historical Trends")

records = get_body_records(profile.id, limit=90)
if not records:
    st.info("No historical records found. Please enter data first.")
else:
    # Convert to list of dicts
    records_dict = [
        {
            "recorded_at": r.recorded_at,
            "weight_kg": r.weight_kg,
            "body_fat_pct": r.body_fat_pct,
            "muscle_mass_kg": r.muscle_mass_kg,
            "waist_cm": r.waist_cm,
            "hip_cm": r.hip_cm,
            "chest_cm": r.chest_cm,
            "bmi": r.bmi,
        }
        for r in records
    ]

    tab1, tab2 = st.tabs(["Weight Trend", "Weight + Body Fat Percentage"])
    with tab1:
        st.plotly_chart(plot_weight_trend(records_dict), width='stretch')
    with tab2:
        st.plotly_chart(plot_body_composition(records_dict), width='stretch')

    # Latest data summary
    st.markdown("---")
    st.subheader("📋 Latest Record")
    latest = records[0]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Weight", f"{latest.weight_kg} kg")
    col2.metric("BMI", f"{latest.bmi}")
    col3.metric("Body Fat Percentage", f"{latest.body_fat_pct or '-'}%")
    col4.metric("Recorded At", format_utc_naive_as_local(latest.recorded_at, "%m-%d %H:%M"))
