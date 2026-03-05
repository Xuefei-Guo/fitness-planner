"""页面1: 用户资料"""
import streamlit as st
from database.db import upsert_profile, get_profile

st.set_page_config(page_title="用户资料", page_icon="👤")
st.title("👤 用户资料")
st.markdown("填写您的基本信息，AI 将据此为您定制专属计划。")

# 加载已有资料
existing = get_profile()
defaults = {}
if existing:
    defaults = {
        "name": existing.name or "",
        "age": existing.age or 25,
        "gender": existing.gender or "male",
        "height_cm": existing.height_cm or 170.0,
        "weight_kg": 70.0,
        "activity_level": existing.activity_level or "moderate",
        "goal": existing.goal or "lose_fat",
        "days_per_week": 3,
        "health_notes": existing.health_notes or "",
    }
    st.success("✅ 已加载您的资料")

with st.form("profile_form"):
    st.subheader("基本信息")
    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("姓名", value=defaults.get("name", ""))
        age = st.number_input("年龄", 10, 100, value=defaults.get("age", 25))
        height_cm = st.number_input("身高 (cm)", 100.0, 250.0, value=defaults.get("height_cm", 170.0), step=0.5)
    with col2:
        gender = st.selectbox(
            "性别", ["male", "female"],
            index=0 if defaults.get("gender", "male") == "male" else 1,
            format_func=lambda x: "男" if x == "male" else "女"
        )
        weight_kg = st.number_input("体重 (kg)", 30.0, 300.0, value=defaults.get("weight_kg", 70.0), step=0.1)

    st.subheader("活动水平与目标")
    col3, col4 = st.columns(2)
    with col3:
        activity_map = {
            "sedentary": "久坐不动（办公室工作）",
            "light": "轻度活动（每周 1-3 次轻运动）",
            "moderate": "中度活动（每周 3-5 次运动）",
            "active": "高度活跃（每周 6-7 次运动）",
            "very_active": "极度活跃（体力劳动/运动员）",
        }
        activity_options = list(activity_map.keys())
        activity_level = st.selectbox(
            "日常活动水平",
            activity_options,
            index=activity_options.index(defaults.get("activity_level", "moderate")),
            format_func=lambda x: activity_map[x]
        )

        goal_map = {
            "lose_fat": "🔥 减脂",
            "gain_muscle": "💪 增肌",
            "maintain": "⚖️ 维持体型",
            "endurance": "🏃 提升耐力",
        }
        goal_options = list(goal_map.keys())
        goal = st.selectbox(
            "健身目标",
            goal_options,
            index=goal_options.index(defaults.get("goal", "lose_fat")),
            format_func=lambda x: goal_map[x]
        )
    with col4:
        days_per_week = st.slider("每周可训练天数", 1, 7, value=defaults.get("days_per_week", 3))
        health_notes = st.text_area(
            "健康备注（伤病/食物过敏/禁忌等）",
            value=defaults.get("health_notes", ""),
            height=120,
        )

    submitted = st.form_submit_button("💾 保存资料", type="primary")

if submitted:
    if not name:
        st.error("请输入姓名")
    else:
        profile_data = {
            "name": name, "age": age, "gender": gender,
            "height_cm": height_cm, "activity_level": activity_level,
            "goal": goal, "health_notes": health_notes,
        }
        upsert_profile(profile_data)
        # 保存体重到 session
        st.session_state["current_weight"] = weight_kg
        st.session_state["days_per_week"] = days_per_week
        st.session_state["profile_saved"] = True
        st.success("✅ 资料已保存！请前往「健身计划」或「营养计划」页面生成 AI 计划。")
        st.balloons()
