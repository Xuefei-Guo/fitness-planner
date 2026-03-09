"""
Page 1: User Profile
================================================================================
Summary
-------
Streamlit page for creating and updating the user's fitness profile.

On load, the existing profile is fetched from the database and pre-fills all
form fields.  On submission the profile is upserted (insert or update) via
`db.upsert_profile`, key fields are synced to `st.session_state` for quick
access by other pages within the same session, and a success banner is shown.

Fields collected
----------------
- Basic info  : name, age, gender, height_cm, weight_kg
- Activity    : activity_level (5 options), goal (4 options)
- Training    : days_per_week (slider 1–7)
- Notes       : health_notes (injuries, allergies, contraindications)
"""
import streamlit as st
from database.db import upsert_profile, get_profile

st.set_page_config(page_title="User Profile", page_icon="👤")
st.title("👤 User Profile")
st.markdown("Fill in your basic information, and AI will customize a plan for you.")

# Load existing profile
existing = get_profile()
defaults = {}
if existing:
    defaults = {
        "name": existing.name or "",
        "age": existing.age or 25,
        "gender": existing.gender or "male",
        "height_cm": existing.height_cm or 170.0,
        "weight_kg": existing.weight_kg or 70.0,
        "activity_level": existing.activity_level or "moderate",
        "goal": existing.goal or "lose_fat",
        "days_per_week": existing.days_per_week or 3,
        "health_notes": existing.health_notes or "",
    }
    st.success("✅ Profile loaded. You can update your information and save again.")

with st.form("profile_form"):
    st.subheader("Basic Information")
    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("Name", value=defaults.get("name", ""))
        age = st.number_input("Age", 10, 100, value=defaults.get("age", 25))
        height_cm = st.number_input("Height (cm)", 100.0, 250.0, value=defaults.get("height_cm", 170.0), step=0.5)
    with col2:
        gender = st.selectbox(
            "Gender", ["male", "female"],
            index=0 if defaults.get("gender", "male") == "male" else 1,
            format_func=lambda x: "Male" if x == "male" else "Female"
        )
        weight_kg = st.number_input("Weight (kg)", 30.0, 300.0, value=defaults.get("weight_kg", 70.0), step=0.1)

    st.subheader("Activity Level and Goal")
    col3, col4 = st.columns(2)
    with col3:
        activity_map = {
            "sedentary": "Sedentary (Office work)",
            "light": "Lightly Active (1-3 times per week)",
            "moderate": "Moderately Active (3-5 times per week)",
            "active": "Active (6-7 times per week)",
            "very_active": "Very Active (Physical labor/athlete)",
        }
        activity_options = list(activity_map.keys())
        activity_level = st.selectbox(
            "Daily Activity Level",
            activity_options,
            index=activity_options.index(defaults.get("activity_level", "moderate")),
            format_func=lambda x: activity_map[x]
        )

        goal_map = {
            "lose_fat": "🔥 Lose Fat",
            "gain_muscle": "💪 Gain Muscle",
            "maintain": "⚖️ Maintain Shape",
            "endurance": "🏃 Improve Endurance",
        }
        goal_options = list(goal_map.keys())
        goal = st.selectbox(
            "Fitness Goal",
            goal_options,
            index=goal_options.index(defaults.get("goal", "lose_fat")),
            format_func=lambda x: goal_map[x]
        )
    with col4:
        days_per_week = st.slider("Days Per Week", 1, 6, value=defaults.get("days_per_week", 3))
        health_notes = st.text_area(
            "Health Notes (Injuries/Allergies/Contraindications)",
            value=defaults.get("health_notes", ""),
            height=120,
        )

    submitted = st.form_submit_button("💾 Save Profile", type="primary")

if submitted:
    if not name:
        st.error("Please enter your name")
    else:
        profile_data = {
            "name": name, "age": age, "gender": gender,
            "height_cm": height_cm, "weight_kg": weight_kg,
            "activity_level": activity_level,
            "goal": goal, "days_per_week": days_per_week,
            "health_notes": health_notes,
        }
        upsert_profile(profile_data)
        # Sync to session (for quick access by other pages in the same session)
        st.session_state["current_weight"] = weight_kg
        st.session_state["days_per_week"] = days_per_week
        st.session_state["profile_saved"] = True
        st.success("✅ Profile saved! Please go to the 'Fitness Plan' or 'Nutrition Plan' page to generate an AI plan.")
        st.balloons()
