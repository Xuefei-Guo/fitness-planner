"""Plotly 图表工具函数"""
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


def plot_weight_trend(records: list[dict]) -> go.Figure:
    """体重趋势折线图"""
    if not records:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(records).sort_values("recorded_at")
    fig = px.line(
        df, x="recorded_at", y="weight_kg",
        title="体重变化趋势",
        labels={"recorded_at": "日期", "weight_kg": "体重 (kg)"},
        markers=True,
    )
    fig.update_traces(line_color="#4CAF50", line_width=2)
    fig.update_layout(hovermode="x unified")
    return fig


def plot_body_composition(records: list[dict]) -> go.Figure:
    """体重 + 体脂率双轴图"""
    if not records:
        return go.Figure().add_annotation(text="暂无数据", showarrow=False)

    df = pd.DataFrame(records).sort_values("recorded_at")
    df = df.dropna(subset=["body_fat_pct"])

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(x=df["recorded_at"], y=df["weight_kg"],
                   name="体重 (kg)", line=dict(color="#4CAF50")),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=df["recorded_at"], y=df["body_fat_pct"],
                   name="体脂率 (%)", line=dict(color="#FF5722", dash="dot")),
        secondary_y=True,
    )
    fig.update_layout(title="体重与体脂率变化", hovermode="x unified")
    fig.update_yaxes(title_text="体重 (kg)", secondary_y=False)
    fig.update_yaxes(title_text="体脂率 (%)", secondary_y=True)
    return fig


def plot_nutrition_macros(protein_g: float, carbs_g: float, fat_g: float) -> go.Figure:
    """宏量营养素饼图"""
    labels = ["蛋白质", "碳水化合物", "脂肪"]
    values = [protein_g * 4, carbs_g * 4, fat_g * 9]  # 转换为热量
    colors = ["#4CAF50", "#2196F3", "#FF9800"]

    fig = go.Figure(data=[go.Pie(
        labels=labels, values=values,
        marker=dict(colors=colors),
        textinfo="label+percent",
        hole=0.4,
    )])
    fig.update_layout(title="每日宏量营养素热量分布 (kcal)")
    return fig


def plot_daily_food_log(food_logs: list[dict], target_calories: int = 0) -> go.Figure:
    """每日饮食热量 vs 目标柱状图"""
    if not food_logs:
        return go.Figure().add_annotation(text="今日暂无饮食记录", showarrow=False)

    meal_order = ["breakfast", "lunch", "dinner", "snack"]
    meal_labels = {"breakfast": "早餐", "lunch": "午餐", "dinner": "晚餐", "snack": "加餐"}

    by_meal: dict[str, float] = {}
    for log in food_logs:
        meal = log.get("meal_type", "snack")
        by_meal[meal] = by_meal.get(meal, 0) + (log.get("calories") or 0)

    meals = [m for m in meal_order if m in by_meal]
    cals = [by_meal[m] for m in meals]
    labels = [meal_labels.get(m, m) for m in meals]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=cals, name="实际摄入", marker_color="#4CAF50"))

    if target_calories:
        total_actual = sum(cals)
        fig.add_hline(
            y=target_calories, line_dash="dash", line_color="#FF5722",
            annotation_text=f"目标 {target_calories} kcal",
        )

    fig.update_layout(
        title="今日各餐热量摄入",
        xaxis_title="餐次",
        yaxis_title="热量 (kcal)",
    )
    return fig


def plot_progress_radar(metrics: dict) -> go.Figure:
    """进度雷达图（指标综合评分）"""
    categories = ["体重管理", "营养均衡", "训练坚持", "睡眠质量", "整体状态"]
    values = [
        metrics.get("weight_score", 60),
        metrics.get("nutrition_score", 60),
        metrics.get("training_score", 60),
        metrics.get("sleep_score", 60),
        metrics.get("overall_score", 60),
    ]
    values += values[:1]  # 闭合雷达图
    categories += categories[:1]

    fig = go.Figure(data=go.Scatterpolar(
        r=values, theta=categories,
        fill="toself", line_color="#4CAF50", fillcolor="rgba(76, 175, 80, 0.2)",
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        title="综合状态评估",
    )
    return fig
