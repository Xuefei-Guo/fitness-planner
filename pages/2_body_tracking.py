"""页面2: 身体数据追踪"""
import streamlit as st
from datetime import datetime
from database.db import get_profile, add_body_record, get_body_records
from utils.charts import plot_weight_trend, plot_body_composition

st.set_page_config(page_title="身体追踪", page_icon="📊")
st.title("📊 身体数据追踪")

profile = get_profile()
if not profile:
    st.warning("⚠️ 请先在「用户资料」页面填写基本信息")
    st.stop()

# ── 录入新记录 ──────────────────────────────────────────────────────────────
with st.expander("➕ 录入今日数据", expanded=True):
    with st.form("body_record_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            weight_kg = st.number_input("体重 (kg)", 30.0, 300.0,
                                        value=st.session_state.get("current_weight", 70.0), step=0.1)
            body_fat_pct = st.number_input("体脂率 (%, 0 表示未填写)", 0.0, 60.0, value=0.0, step=0.1)
            muscle_mass_kg = st.number_input("肌肉量 (kg，可选)", 0.0, 150.0, value=0.0, step=0.1)
        with col2:
            waist_cm = st.number_input("腰围 (cm，可选)", 0.0, 200.0, value=0.0, step=0.5)
            hip_cm = st.number_input("臀围 (cm，可选)", 0.0, 200.0, value=0.0, step=0.5)
            chest_cm = st.number_input("胸围 (cm，可选)", 0.0, 200.0, value=0.0, step=0.5)
        with col3:
            notes = st.text_area("备注", height=120)

        submitted = st.form_submit_button("💾 保存记录", type="primary")

    if submitted:
        h = profile.height_cm or 170
        bmi = round(weight_kg / (h / 100) ** 2, 1)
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
        st.success(f"✅ 已记录！当前 BMI: **{bmi}**")

# ── 历史图表 ────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("📈 历史趋势")

records = get_body_records(profile.id, limit=90)
if not records:
    st.info("暂无历史记录，请先录入数据。")
else:
    # 转换为 dict 列表
    records_dict = [
        {
            "recorded_at": r.recorded_at,
            "weight_kg": r.weight_kg,
            "body_fat_pct": r.body_fat_pct,
            "bmi": r.bmi,
        }
        for r in records
    ]

    tab1, tab2 = st.tabs(["体重趋势", "体重 + 体脂率"])
    with tab1:
        st.plotly_chart(plot_weight_trend(records_dict), use_container_width=True)
    with tab2:
        st.plotly_chart(plot_body_composition(records_dict), use_container_width=True)

    # 最新数据摘要
    st.markdown("---")
    st.subheader("📋 最新记录")
    latest = records[0]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("体重", f"{latest.weight_kg} kg")
    col2.metric("BMI", f"{latest.bmi}")
    col3.metric("体脂率", f"{latest.body_fat_pct or '-'}%")
    col4.metric("记录时间", latest.recorded_at.strftime("%m-%d %H:%M") if latest.recorded_at else "-")
