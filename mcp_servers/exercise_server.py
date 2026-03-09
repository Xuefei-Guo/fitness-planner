"""
MCP Server: Exercise Library
================================================================================
Summary
-------
A FastMCP stdio server exposing three exercise-related tools used by the
`fitness_planner` LangGraph node (via `call_tool` in `mcp_client.py`).

The built-in `EXERCISE_DB` is a static list of 18 exercises covering 8 muscle
groups.  It is designed to be replaced by a real external API (e.g., ExerciseDB)
without changing any node code — only this server needs to be updated.

Tools
-----
- search_exercises_by_muscle(muscle_group, level?)
    Returns all exercises matching the given muscle group (exact match).
    Optionally filtered by difficulty level.
    muscle_group: chest | back | legs | shoulders | biceps | triceps | core | cardio
    level       : beginner | intermediate | advanced (optional)

- get_exercise_detail(exercise_id)
    Returns the full record for a single exercise by numeric ID.
    Returns `{"error": ...}` if the ID is not found.

- build_weekly_workout(goal, days_per_week, level?)
    Generates a weekly split framework with a pre-selected exercise list per day.
    Split type is chosen by training frequency:
      1 day  → Full Body (single session)
      2 days → Full Body (two sessions)
      3 days → Full Body
       4 days → Upper/Lower Split
      ≥5 days → Push/Pull/Legs (PPL)
    Cardio is appended to the first 3 days for `lose_fat` / `endurance` goals.
    goal: lose_fat | gain_muscle | maintain | endurance
"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Exercise Server")

# Built-in exercise database (extensible to the ExerciseDB API)
EXERCISE_DB: list[dict] = [
    # Chest
    {"id": 1, "name": "Bench Press", "muscle": "chest", "equipment": "barbell", "level": "intermediate",
     "description": "Flat barbell/dumbbell bench press, targets mid chest", "sets": "4x8-12", "rest_sec": 90},
    {"id": 2, "name": "Incline Dumbbell Fly", "muscle": "chest", "equipment": "dumbbell", "level": "intermediate",
     "description": "Incline bench, targets upper chest", "sets": "3x12-15", "rest_sec": 60},
    {"id": 3, "name": "Push-up", "muscle": "chest", "equipment": "bodyweight", "level": "beginner",
     "description": "Standard push-up, comprehensive chest training", "sets": "3x15-20", "rest_sec": 60},
    # Back
    {"id": 4, "name": "Pull-up", "muscle": "back", "equipment": "bodyweight", "level": "intermediate",
     "description": "Wide-grip pull-up, targets latissimus dorsi", "sets": "4x6-10", "rest_sec": 90},
    {"id": 5, "name": "Seated Cable Row", "muscle": "back", "equipment": "cable", "level": "beginner",
     "description": "Cable seated row, targets mid back", "sets": "4x10-12", "rest_sec": 60},
    {"id": 6, "name": "Deadlift", "muscle": "back", "equipment": "barbell", "level": "advanced",
     "description": "Conventional deadlift, full-body compound movement", "sets": "4x5-8", "rest_sec": 120},
    # Legs
    {"id": 7, "name": "Squat", "muscle": "legs", "equipment": "barbell", "level": "intermediate",
     "description": "Barbell squat, core leg strength movement", "sets": "4x8-12", "rest_sec": 120},
    {"id": 8, "name": "Leg Press", "muscle": "legs", "equipment": "machine", "level": "beginner",
     "description": "Machine leg press, safe and effective quad training", "sets": "4x10-15", "rest_sec": 90},
    {"id": 9, "name": "Romanian Deadlift", "muscle": "legs", "equipment": "dumbbell", "level": "intermediate",
     "description": "Dumbbell Romanian deadlift, targets hamstrings and glutes", "sets": "3x10-12", "rest_sec": 90},
    {"id": 10, "name": "Bulgarian Split Squat", "muscle": "legs", "equipment": "dumbbell", "level": "intermediate",
     "description": "Single-leg squat variation, improves balance and leg strength", "sets": "3x10-12/leg", "rest_sec": 60},
    # Shoulders
    {"id": 11, "name": "Dumbbell Shoulder Press", "muscle": "shoulders", "equipment": "dumbbell", "level": "beginner",
     "description": "Seated dumbbell shoulder press, targets anterior and lateral deltoids", "sets": "4x10-12", "rest_sec": 60},
    {"id": 12, "name": "Lateral Raise", "muscle": "shoulders", "equipment": "dumbbell", "level": "beginner",
     "description": "Dumbbell lateral raise, strengthens lateral deltoids", "sets": "3x15-20", "rest_sec": 45},
    # Arms
    {"id": 13, "name": "Dumbbell Curl", "muscle": "biceps", "equipment": "dumbbell", "level": "beginner",
     "description": "Alternating dumbbell curl, targets biceps", "sets": "3x12-15", "rest_sec": 45},
    {"id": 14, "name": "Cable Pushdown", "muscle": "triceps", "equipment": "cable", "level": "beginner",
     "description": "Cable pushdown, targets triceps", "sets": "3x12-15", "rest_sec": 45},
    # Core
    {"id": 15, "name": "Plank", "muscle": "core", "equipment": "bodyweight", "level": "beginner",
     "description": "Standard plank, develops core stability", "sets": "3x30-60s", "rest_sec": 45},
    {"id": 16, "name": "Crunch", "muscle": "core", "equipment": "bodyweight", "level": "beginner",
     "description": "Standard crunch, strengthens rectus abdominis", "sets": "3x20-25", "rest_sec": 45},
    # Cardio
    {"id": 17, "name": "Running", "muscle": "cardio", "equipment": "treadmill", "level": "beginner",
     "description": "Treadmill cardio, improves cardiovascular fitness", "sets": "20-40 min", "rest_sec": 0},
    {"id": 18, "name": "Jump Rope", "muscle": "cardio", "equipment": "bodyweight", "level": "beginner",
     "description": "Efficient cardio jump rope training", "sets": "15-30 min", "rest_sec": 0},
]


@mcp.tool()
def search_exercises_by_muscle(muscle_group: str, level: str = "") -> list[dict]:
    """
    Search exercises by muscle group.
    muscle_group: chest | back | legs | shoulders | biceps | triceps | core | cardio
    level: maximum difficulty — beginner (only beginner), intermediate (beginner+intermediate),
           advanced (all levels).  Omit to return all exercises regardless of difficulty.
    """
    results = [e for e in EXERCISE_DB if e["muscle"] == muscle_group.lower()]
    if level:
        lv = level.lower()
        if lv == "advanced":
            pass  # all levels included
        elif lv == "intermediate":
            results = [e for e in results if e["level"] in ("beginner", "intermediate")]
        else:
            results = [e for e in results if e["level"] == "beginner"]
    return results


@mcp.tool()
def get_exercise_detail(exercise_id: int) -> dict:
    """Get details for a specific exercise."""
    for e in EXERCISE_DB:
        if e["id"] == exercise_id:
            return e
    return {"error": f"No exercise found with ID={exercise_id}"}


@mcp.tool()
def build_weekly_workout(
    goal: str,
    days_per_week: int,
    level: str = "beginner",
) -> dict:
    """
    Generate a weekly workout plan framework.
    goal: lose_fat | gain_muscle | maintain | endurance
    days_per_week: 3 | 4 | 5 | 6
    """
    # Choose split based on goal and training days
    if days_per_week <= 1:
        split = "Full Body"
        schedule = {
            "Monday": ["chest", "back", "legs", "shoulders", "core"],
        }
    elif days_per_week == 2:
        split = "Full Body"
        schedule = {
            "Monday": ["chest", "back", "legs", "core"],
            "Thursday": ["shoulders", "biceps", "triceps", "core"],
        }
    elif days_per_week == 3:
        split = "Full Body"
        schedule = {
            "Monday": ["chest", "back", "legs", "core"],
            "Wednesday": ["shoulders", "biceps", "triceps", "core"],
            "Friday": ["legs", "back", "chest", "core"],
        }
    elif days_per_week == 4:
        split = "Upper/Lower Split"
        schedule = {
            "Monday": ["chest", "back", "shoulders"],
            "Tuesday": ["legs", "core"],
            "Thursday": ["chest", "biceps", "triceps"],
            "Friday": ["legs", "core"],
        }
    else:
        split = "Push/Pull/Legs (PPL)"
        schedule = {
            "Monday": ["chest", "shoulders", "triceps"],
            "Tuesday": ["back", "biceps", "core"],
            "Wednesday": ["legs"],
            "Thursday": ["chest", "shoulders", "triceps"],
            "Friday": ["back", "biceps", "core"],
            "Saturday": ["legs", "cardio"],
        }

    # Select exercises for each day
    weekly_plan = {}
    for day, muscles in schedule.items():
        day_exercises = []
        for muscle in muscles:
            if level == "advanced":
                # advanced users get all levels
                exs = [e for e in EXERCISE_DB if e["muscle"] == muscle]
            elif level == "intermediate":
                exs = [e for e in EXERCISE_DB if e["muscle"] == muscle
                       and e["level"] in ("beginner", "intermediate")]
            else:
                exs = [e for e in EXERCISE_DB if e["muscle"] == muscle
                       and e["level"] == "beginner"]
            day_exercises.extend(exs[:2])  # up to 2 exercises per muscle group
        weekly_plan[day] = day_exercises

    # Cardio schedule
    if goal in ("lose_fat", "endurance"):
        cardio = [e for e in EXERCISE_DB if e["muscle"] == "cardio"][:1]
        for day in list(weekly_plan.keys())[:3]:
            weekly_plan[day].extend(cardio)

    return {"split": split, "days_per_week": days_per_week, "goal": goal, "weekly_plan": weekly_plan}


if __name__ == "__main__":
    mcp.run()
