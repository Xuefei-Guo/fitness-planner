"""LangGraph State definitions"""
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class UserProfileData(TypedDict, total=False):
    """User profile dict structure, used as input for run_planner / run_progress_evaluation."""
    name: str
    age: int
    gender: str           # "male" / "female"
    height_cm: float
    weight_kg: float
    activity_level: str   # sedentary / light / moderate / active / very_active
    goal: str             # lose_fat / gain_muscle / maintain / endurance
    days_per_week: int
    health_notes: str


class FitnessPlannerState(TypedDict):
    """Shared state passed between every LangGraph node in both the planner and progress graphs.

    Note: `fitness_goal` mirrors `UserProfileData.goal` but is kept as a
    top-level key so all nodes can access it directly without unpacking
    `user_profile`.
    """
    # Conversation message history (append-only via add_messages reducer)
    messages: Annotated[list, add_messages]
    # Basic user profile (see UserProfileData for field definitions)
    user_profile: UserProfileData
    # Computed body metrics (BMI, TDEE, body fat %, etc.)
    health_metrics: dict
    # User goal: lose_fat / gain_muscle / maintain / endurance
    fitness_goal: str
    # Generated fitness plan (structured JSON from fitness_planner node)
    fitness_plan: dict
    # Generated nutrition plan (structured JSON from nutrition_planner node)
    nutrition_plan: dict
    # Historical body measurement records (used by progress_evaluator node)
    body_records: list[dict]
    # Current workflow step identifier (set by each node on completion)
    current_step: str
    # Textual / JSON summary produced by the progress_evaluator node
    summary: str
    # Error message; non-empty value causes conditional edges to route to END
    error: str
