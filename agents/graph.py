"""
LangGraph Workflow Definitions
================================================================================
Summary
-------
Defines and exposes compiled LangGraph workflows used by the application,
along with their public Python API entry points.

Workflows
---------
1. **Planner graph** (`build_planner_graph` / `get_planner_graph` / `run_planner`)
   Sequential pipeline that produces a complete fitness + nutrition plan:

   analyze_profile
     └─(error?) END
     └─ generate_fitness_plan
          └─(error?) END
          └─ generate_nutrition_plan → END

   - analyze_profile      : calls MCP calculator_server → BMI / TDEE / macros
   - generate_fitness_plan: calls MCP exercise_server + ReAct agent → weekly plan
   - generate_nutrition_plan: calls MCP nutrition_server + ReAct agent → meal plan

2. **Progress graph** (`build_progress_graph` / `get_progress_graph` /
   `run_progress_evaluation`)
   Two-node pipeline for evaluating body-record history:

   analyze_profile → evaluate_progress → END

   - analyze_profile : same MCP calculator node as above
   - evaluate_progress: pure LLM eval of historical body records

3. **Nutrition graph** (`build_nutrition_graph` / `get_nutrition_graph` /
    `run_nutrition_planner`)
    Two-node pipeline optimized for nutrition-only refresh:

    analyze_profile → generate_nutrition_plan → END

Singleton graphs
----------------
All compiled graphs are lazily initialised and cached at module level behind a
`threading.Lock` to guarantee safe concurrent first-access (e.g., multiple
Streamlit user sessions starting simultaneously).

Public API
----------
- `run_planner(user_profile, fitness_goal)` → FitnessPlannerState
- `run_progress_evaluation(user_profile, fitness_goal, body_records)` → FitnessPlannerState
- `run_nutrition_planner(user_profile, fitness_goal)` → FitnessPlannerState
- `run_plan(user_profile, fitness_goal, mode, body_records)` → FitnessPlannerState
"""
import threading
from typing import Literal, cast

from langgraph.graph import StateGraph, END
from agents.state import FitnessPlannerState, UserProfileData
from agents.nodes.profile_analyzer import analyze_profile
from agents.nodes.fitness_planner import generate_fitness_plan
from agents.nodes.nutrition_planner import generate_nutrition_plan
from agents.nodes.progress_evaluator import evaluate_progress

PlanMode = Literal["full", "nutrition", "progress"]


def _route_if_error(state: FitnessPlannerState, next_step: str) -> str:
    """Route to END on error, otherwise continue to the given next step."""
    return END if state.get("error") else next_step


def route_after_profile(state: FitnessPlannerState) -> str:
    """Decide the next step after profile analysis."""
    return _route_if_error(state, "generate_fitness_plan")


def route_after_fitness(state: FitnessPlannerState) -> str:
    """Decide the next step after fitness plan generation."""
    return _route_if_error(state, "generate_nutrition_plan")


def build_planner_graph():
    """Build the plan-generation workflow (profile → fitness_plan → nutrition_plan)."""
    builder = StateGraph(FitnessPlannerState)

    builder.add_node("analyze_profile", analyze_profile)
    builder.add_node("generate_fitness_plan", generate_fitness_plan)
    builder.add_node("generate_nutrition_plan", generate_nutrition_plan)

    builder.set_entry_point("analyze_profile")
    builder.add_conditional_edges("analyze_profile", route_after_profile)
    builder.add_conditional_edges("generate_fitness_plan", route_after_fitness)
    builder.add_edge("generate_nutrition_plan", END)

    return builder.compile()


def route_after_profile_progress(state: FitnessPlannerState) -> str:
    """Decide the next step after profile analysis in the progress workflow."""
    return _route_if_error(state, "evaluate_progress")


def route_after_profile_nutrition(state: FitnessPlannerState) -> str:
    """Decide the next step after profile analysis in the nutrition workflow."""
    return _route_if_error(state, "generate_nutrition_plan")


def build_progress_graph():
    """Build the progress-evaluation workflow (analyze_profile → evaluate_progress)."""
    builder = StateGraph(FitnessPlannerState)

    builder.add_node("analyze_profile", analyze_profile)
    builder.add_node("evaluate_progress", evaluate_progress)

    builder.set_entry_point("analyze_profile")
    builder.add_conditional_edges("analyze_profile", route_after_profile_progress)
    builder.add_edge("evaluate_progress", END)

    return builder.compile()


# Singleton graphs (lazy initialisation, protected by a lock for thread safety)
_graph = None
_progress_graph = None
_nutrition_graph = None
# One lock is sufficient — graph builds are fast and happen at most once each.
_graph_lock = threading.Lock()


def get_planner_graph():
    global _graph
    if _graph is None:
        with _graph_lock:
            if _graph is None:
                _graph = build_planner_graph()
    return _graph


def get_progress_graph():
    global _progress_graph
    if _progress_graph is None:
        with _graph_lock:
            if _progress_graph is None:
                _progress_graph = build_progress_graph()
    return _progress_graph


def build_nutrition_graph():
    """Build the nutrition-only workflow (analyze_profile → generate_nutrition_plan)."""
    builder = StateGraph(FitnessPlannerState)

    builder.add_node("analyze_profile", analyze_profile)
    builder.add_node("generate_nutrition_plan", generate_nutrition_plan)

    builder.set_entry_point("analyze_profile")
    builder.add_conditional_edges("analyze_profile", route_after_profile_nutrition)
    builder.add_edge("generate_nutrition_plan", END)
    return builder.compile()


def get_nutrition_graph():
    global _nutrition_graph
    if _nutrition_graph is None:
        with _graph_lock:
            if _nutrition_graph is None:
                _nutrition_graph = build_nutrition_graph()
    return _nutrition_graph


def _build_initial_state(
    user_profile: UserProfileData,
    fitness_goal: str,
    *,
    body_records: list[dict] | None = None,
) -> FitnessPlannerState:
    """Construct a canonical initial state shared by all workflows."""
    return {
        "messages": [],
        "user_profile": user_profile,
        "health_metrics": {},
        "fitness_goal": fitness_goal,
        "fitness_plan": {},
        "nutrition_plan": {},
        "body_records": body_records or [],
        "current_step": "start",
        "summary": "",
        "error": "",
    }


def run_plan(
    user_profile: UserProfileData,
    fitness_goal: str,
    *,
    mode: PlanMode = "full",
    body_records: list[dict] | None = None,
) -> FitnessPlannerState:
    """Unified planner entrypoint.

    mode:
    - "full"      -> analyze_profile -> generate_fitness_plan -> generate_nutrition_plan
    - "nutrition" -> analyze_profile -> generate_nutrition_plan
    - "progress"  -> analyze_profile -> evaluate_progress (requires body_records)
    """
    if mode == "full":
        graph = get_planner_graph()
    elif mode == "nutrition":
        graph = get_nutrition_graph()
    elif mode == "progress":
        graph = get_progress_graph()
    else:
        raise ValueError(f"Unknown mode: {mode}")

    if mode == "progress" and body_records is None:
        raise ValueError("body_records is required when mode='progress'")

    initial_state = _build_initial_state(
        user_profile,
        fitness_goal,
        body_records=body_records if mode == "progress" else None,
    )
    return cast(FitnessPlannerState, graph.invoke(initial_state))


def run_planner(user_profile: UserProfileData, fitness_goal: str) -> FitnessPlannerState:
    """Public API: accepts user profile and returns a complete plan State."""
    return run_plan(user_profile, fitness_goal, mode="full")


def run_progress_evaluation(
    user_profile: UserProfileData,
    fitness_goal: str,
    body_records: list,
) -> FitnessPlannerState:
    """Public API: accepts user profile + body records and returns a progress evaluation State."""
    return run_plan(user_profile, fitness_goal, mode="progress", body_records=body_records)


def run_nutrition_planner(user_profile: UserProfileData, fitness_goal: str) -> FitnessPlannerState:
    """Public API: accepts user profile and returns only nutrition-related State updates."""
    return run_plan(user_profile, fitness_goal, mode="nutrition")
