"""
Plotly Chart Utility Functions
================================================================================
Summary
-------
Reusable Plotly figure factories called by the Streamlit pages.

Functions
---------
plot_weight_trend(records)
    Line chart of weight (kg) over time.  Used on page 6.

plot_body_composition(records)
    Dual-axis line chart: weight (kg) on the primary Y-axis, body fat percentage
    on the secondary Y-axis.  Rows missing body_fat_pct are dropped.
    Used on page 6.

plot_nutrition_macros(protein_g, carbs_g, fat_g)
    Donut pie chart of macro calorie contributions (protein ×4, carbs ×4, fat ×9).
    Used on page 4.

plot_daily_food_log(food_logs, target_calories)
    Grouped bar chart of calorie intake by meal type for a single day.
    When target_calories > 0 a dashed horizontal reference line is added.
    Used on page 5.

plot_progress_radar(metrics)
    Radar (spider) chart of five composite scores (0–100): weight management,
    nutrition balance, training consistency, sleep quality, overall status.
    Defaults missing scores to 60.
"""
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


def plot_weight_trend(records: list[dict]) -> go.Figure:
    """Weight trend line chart"""
    if not records:
        return go.Figure().add_annotation(text="No data available", showarrow=False)

    df = pd.DataFrame(records).sort_values("recorded_at")
    fig = px.line(
        df, x="recorded_at", y="weight_kg",
        title="Weight Trend",
        labels={"recorded_at": "Date", "weight_kg": "Weight (kg)"},
        markers=True,
    )
    fig.update_traces(line_color="#4CAF50", line_width=2)
    fig.update_layout(hovermode="x unified")
    return fig


def plot_body_composition(records: list[dict]) -> go.Figure:
    """Weight + body fat percentage dual-axis chart"""
    if not records:
        return go.Figure().add_annotation(text="No data available", showarrow=False)

    df = pd.DataFrame(records).sort_values("recorded_at")
    df = df.dropna(subset=["body_fat_pct"])

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(x=df["recorded_at"], y=df["weight_kg"],
                   name="Weight (kg)", line=dict(color="#4CAF50")),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=df["recorded_at"], y=df["body_fat_pct"],
                   name="Body Fat (%)", line=dict(color="#FF5722", dash="dot")),
        secondary_y=True,
    )
    fig.update_layout(title="Weight & Body Fat Trend", hovermode="x unified")
    fig.update_yaxes(title_text="Weight (kg)", secondary_y=False)
    fig.update_yaxes(title_text="Body Fat (%)", secondary_y=True)
    return fig


def plot_nutrition_macros(protein_g: float, carbs_g: float, fat_g: float) -> go.Figure:
    """Macronutrient pie chart"""
    labels = ["Protein", "Carbohydrates", "Fat"]
    values = [protein_g * 4, carbs_g * 4, fat_g * 9]  # Convert to calories
    colors = ["#4CAF50", "#2196F3", "#FF9800"]

    fig = go.Figure(data=[go.Pie(
        labels=labels, values=values,
        marker=dict(colors=colors),
        textinfo="label+percent",
        hole=0.4,
    )])
    fig.update_layout(title="Daily Macronutrient Calorie Distribution (kcal)")
    return fig


def plot_daily_food_log(food_logs: list[dict], target_calories: int = 0) -> go.Figure:
    """Daily food intake calories vs. target bar chart"""
    if not food_logs:
        return go.Figure().add_annotation(text="No food logs for today", showarrow=False)

    meal_order = ["breakfast", "lunch", "dinner", "snack"]
    meal_labels = {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner", "snack": "Snack"}

    by_meal: dict[str, float] = {}
    for log in food_logs:
        meal = log.get("meal_type", "snack")
        by_meal[meal] = by_meal.get(meal, 0) + (log.get("calories") or 0)

    meals = [m for m in meal_order if m in by_meal]
    cals = [by_meal[m] for m in meals]
    labels = [meal_labels.get(m, m) for m in meals]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=cals, name="Actual Intake", marker_color="#4CAF50"))

    if target_calories:
        fig.add_hline(
            y=target_calories, line_dash="dash", line_color="#FF5722",
            annotation_text=f"Target {target_calories} kcal",
        )

    fig.update_layout(
        title="Today's Calorie Intake by Meal",
        xaxis_title="Meal",
        yaxis_title="Calories (kcal)",
    )
    return fig


def plot_progress_radar(metrics: dict) -> go.Figure:
    """Progress radar chart (composite metric scores)"""
    categories = ["Weight Management", "Nutrition Balance", "Training Consistency", "Sleep Quality", "Overall Status"]
    values = [
        metrics.get("weight_score", 60),
        metrics.get("nutrition_score", 60),
        metrics.get("training_score", 60),
        metrics.get("sleep_score", 60),
        metrics.get("overall_score", 60),
    ]
    values += values[:1]  # close the radar polygon
    categories += categories[:1]

    fig = go.Figure(data=go.Scatterpolar(
        r=values, theta=categories,
        fill="toself", line_color="#4CAF50", fillcolor="rgba(76, 175, 80, 0.2)",
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        title="Overall Status Assessment",
    )
    return fig
