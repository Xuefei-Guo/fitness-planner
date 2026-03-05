"""页面5: 饮食日志"""
import streamlit as st
from datetime import date
from database.db import get_profile, add_food_log, get_food_logs, get_active_nutrition_plan
from utils.charts import plot_daily_food_log

st.set_page_config(page_title="饮食日志", page_icon="🍽️")
st.title("🍽️ 饮食日志")

profile = get_profile()
if not profile:
    st.warning("⚠️ 请先在「用户资料」页面填写基本信息")
    st.stop()

nutrition_plan = get_active_nutrition_plan(profile.id)
target_calories = nutrition_plan.daily_calories if nutrition_plan else 0

# ── 日期选择 ─────────────────────────────────────────────────────────────────
selected_date = st.date_input("选择日期", value=date.today())
date_str = selected_date.strftime("%Y-%m-%d")

# ── 今日摘要 ─────────────────────────────────────────────────────────────────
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
col1.metric("今日热量", f"{total_cal:.0f} kcal",
            delta=f"{total_cal - target_calories:.0f} vs 目标" if target_calories else None)
col2.metric("蛋白质", f"{total_protein:.1f} g")
col3.metric("碳水", f"{total_carbs:.1f} g")
col4.metric("脂肪", f"{total_fat:.1f} g")

if today_logs:
    st.plotly_chart(
        plot_daily_food_log(logs_dict, target_calories),
        use_container_width=True
    )

st.markdown("---")

# ── 录入新食物 ────────────────────────────────────────────────────────────────
st.subheader("➕ 添加食物记录")

with st.form("food_log_form"):
    col1, col2 = st.columns(2)
    with col1:
        meal_type = st.selectbox(
            "餐次",
            ["breakfast", "lunch", "dinner", "snack"],
            format_func=lambda x: {"breakfast": "🌅 早餐", "lunch": "☀️ 午餐",
                                    "dinner": "🌙 晚餐", "snack": "🍎 加餐"}[x]
        )
        food_name = st.text_input("食物名称", placeholder="例如: 鸡胸肉")
        amount_g = st.number_input("份量 (g)", 1.0, 2000.0, value=100.0, step=5.0)
    with col2:
        calories = st.number_input("热量 (kcal)", 0.0, 2000.0, value=0.0, step=1.0)
        protein_g = st.number_input("蛋白质 (g)", 0.0, 200.0, value=0.0, step=0.1)
        carbs_g = st.number_input("碳水 (g)", 0.0, 300.0, value=0.0, step=0.1)
        fat_g = st.number_input("脂肪 (g)", 0.0, 100.0, value=0.0, step=0.1)

    submitted = st.form_submit_button("💾 记录", type="primary")

if submitted:
    if not food_name:
        st.error("请输入食物名称")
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
        from datetime import datetime, timezone
        # Store as UTC-naive datetime to match database defaults
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        log_data["logged_at"] = datetime(
            selected_date.year, selected_date.month, selected_date.day,
            now_utc.hour, now_utc.minute, now_utc.second,
        )
        add_food_log(profile.id, log_data)
        st.success(f"✅ 已记录 {food_name} ({amount_g}g, {calories:.0f}kcal)")
        st.rerun()

# ── 今日记录列表 ──────────────────────────────────────────────────────────────
if today_logs:
    st.markdown("---")
    st.subheader(f"📋 {date_str} 饮食记录")
    import pandas as pd
    df = pd.DataFrame(logs_dict)
    df["meal_type"] = df["meal_type"].map(
        {"breakfast": "早餐", "lunch": "午餐", "dinner": "晚餐", "snack": "加餐"}
    )
    st.dataframe(df.rename(columns={
        "meal_type": "餐次", "food_name": "食物", "amount_g": "份量(g)",
        "calories": "热量(kcal)", "protein_g": "蛋白质(g)", "carbs_g": "碳水(g)", "fat_g": "脂肪(g)"
    }), use_container_width=True)
