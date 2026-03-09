"""
Seed script — populate the database with realistic test data for manual testing.

Covers all 5 tables so every page of the app has something to display:
  - UserProfile  : one test user (Alex, 28yo male, lose_fat goal)
  - BodyRecord   : 12 weekly measurements over the past 3 months
  - FitnessPlan  : one active Upper/Lower split plan
  - NutritionPlan: one active 2000 kcal/day meal plan
  - FoodLog      : three days of meal entries (today -2, -1, 0)

Run from the project root:
    python seed_data.py

Re-running is safe: existing data is wiped and re-seeded.
"""
from datetime import datetime, timezone, timedelta
from database.db import init_db, get_write_session
from database.models import UserProfile, BodyRecord, FitnessPlan, NutritionPlan, FoodLog


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _days_ago(n: int) -> datetime:
    return _utcnow() - timedelta(days=n)


def seed():
    init_db()

    with get_write_session() as s:
        # ── Wipe existing data ──────────────────────────────────────────────
        s.query(FoodLog).delete()
        s.query(NutritionPlan).delete()
        s.query(FitnessPlan).delete()
        s.query(BodyRecord).delete()
        s.query(UserProfile).delete()

        # ── UserProfile ─────────────────────────────────────────────────────
        user = UserProfile(
            name="Alex",
            age=28,
            gender="male",
            height_cm=175.0,
            weight_kg=82.0,
            activity_level="moderate",
            goal="lose_fat",
            days_per_week=4,
            health_notes="Mild lower-back sensitivity; avoid heavy deadlifts.",
        )
        s.add(user)
        s.flush()  # get user.id

        # ── BodyRecord — 12 weekly entries, gradual weight loss ─────────────
        records = [
            # (weeks_ago, weight_kg, body_fat_pct, muscle_mass_kg, waist_cm, hip_cm, chest_cm, bmi)
            (12, 86.0, 24.5, 62.0, 92.0, 100.0, 98.0, 28.1),
            (11, 85.5, 24.2, 62.1, 91.5, 99.5, 97.5, 27.9),
            (10, 85.0, 24.0, 62.2, 91.0, 99.0, 97.0, 27.8),
            (9,  84.5, 23.8, 62.3, 90.5, 98.5, 96.5, 27.6),
            (8,  84.0, 23.5, 62.4, 90.0, 98.0, 96.0, 27.4),
            (7,  83.5, 23.2, 62.5, 89.5, 97.5, 95.5, 27.3),
            (6,  83.0, 23.0, 62.6, 89.0, 97.0, 95.0, 27.1),
            (5,  83.2, 23.1, 62.5, 89.2, 97.2, 95.2, 27.2),  # small plateau
            (4,  82.8, 22.8, 62.7, 88.8, 96.8, 94.8, 27.0),
            (3,  82.5, 22.5, 62.8, 88.5, 96.5, 94.5, 26.9),
            (2,  82.2, 22.3, 62.9, 88.2, 96.2, 94.2, 26.8),
            (0,  82.0, 22.0, 63.0, 88.0, 96.0, 94.0, 26.7),  # latest
        ]
        for (weeks_ago, wt, bf, mm, wst, hip, ch, bmi) in records:
            s.add(BodyRecord(
                user_id=user.id,
                recorded_at=_days_ago(weeks_ago * 7),
                weight_kg=wt,
                body_fat_pct=bf,
                muscle_mass_kg=mm,
                waist_cm=wst,
                hip_cm=hip,
                chest_cm=ch,
                bmi=bmi,
            ))

        # ── FitnessPlan — Upper/Lower Split ─────────────────────────────────
        fitness_plan_data = {
            "split_type": "Upper/Lower Split",
            "weekly_summary": "4-day Upper/Lower split targeting fat loss with moderate intensity and cardio finishers.",
            "schedule": {
                "Monday": {
                    "type": "training",
                    "muscle_groups": ["chest", "back", "shoulders"],
                    "exercises": [
                        {"name": "Bench Press",            "sets": 4, "reps": "8-12",  "rest_sec": 90,  "tips": "Keep shoulder blades retracted"},
                        {"name": "Seated Cable Row",        "sets": 4, "reps": "10-12", "rest_sec": 60,  "tips": "Drive elbows back, squeeze at peak"},
                        {"name": "Dumbbell Shoulder Press", "sets": 3, "reps": "10-12", "rest_sec": 60,  "tips": "Control the descent"},
                        {"name": "Running",                 "sets": "1", "reps": "20 min", "rest_sec": 0, "tips": "Moderate pace, zone 2 cardio"},
                    ],
                },
                "Tuesday": {
                    "type": "training",
                    "muscle_groups": ["legs", "core"],
                    "exercises": [
                        {"name": "Leg Press",            "sets": 4, "reps": "10-15", "rest_sec": 90,  "tips": "Full range of motion"},
                        {"name": "Romanian Deadlift",    "sets": 3, "reps": "10-12", "rest_sec": 90,  "tips": "Hinge at hips, keep back neutral"},
                        {"name": "Bulgarian Split Squat","sets": 3, "reps": "10-12", "rest_sec": 60,  "tips": "Keep front knee tracking over toes"},
                        {"name": "Plank",                "sets": 3, "reps": "45s",   "rest_sec": 45,  "tips": "Brace core, don't let hips sag"},
                    ],
                },
                "Wednesday": {"type": "rest"},
                "Thursday": {
                    "type": "training",
                    "muscle_groups": ["chest", "biceps", "triceps"],
                    "exercises": [
                        {"name": "Incline Dumbbell Fly", "sets": 3, "reps": "12-15", "rest_sec": 60, "tips": "Slight bend in elbows, feel the stretch"},
                        {"name": "Push-up",              "sets": 3, "reps": "15-20", "rest_sec": 60, "tips": "Chest to floor; scale with incline if needed"},
                        {"name": "Dumbbell Curl",        "sets": 3, "reps": "12-15", "rest_sec": 45, "tips": "Supinate at top"},
                        {"name": "Cable Pushdown",       "sets": 3, "reps": "12-15", "rest_sec": 45, "tips": "Keep elbows pinned to sides"},
                    ],
                },
                "Friday": {
                    "type": "training",
                    "muscle_groups": ["legs", "core", "cardio"],
                    "exercises": [
                        {"name": "Squat",        "sets": 4, "reps": "8-12",  "rest_sec": 120, "tips": "Depth to parallel; knees out"},
                        {"name": "Leg Press",    "sets": 3, "reps": "12-15", "rest_sec": 90,  "tips": "Feet shoulder-width, full ROM"},
                        {"name": "Crunch",       "sets": 3, "reps": "20-25", "rest_sec": 45,  "tips": "Exhale on the way up"},
                        {"name": "Jump Rope",    "sets": "1", "reps": "15 min", "rest_sec": 0, "tips": "Alternate 30s on / 15s rest"},
                    ],
                },
                "Saturday": {"type": "rest"},
                "Sunday":   {"type": "rest"},
            },
            "progression_tips": [
                "Increase weight by 2.5 kg when you can complete all sets at the top of the rep range for two consecutive sessions.",
                "Track weekly bodyweight (same time, same conditions) to monitor fat loss progress.",
                "Aim for 7–9 hours of sleep — recovery is where adaptation happens.",
                "Keep protein intake at ≥1.8 g/kg bodyweight to preserve muscle during the cut.",
            ],
        }
        s.add(FitnessPlan(
            user_id=user.id,
            plan_data=fitness_plan_data,
            is_active=True,
            week_start=_days_ago(7),
            notes="AI-generated Upper/Lower split for fat loss",
        ))

        # ── NutritionPlan — 2000 kcal, moderate protein ─────────────────────
        meal_plan_data = {
            "daily_calories": 2000,
            "daily_macros": {"protein_g": 165, "carbs_g": 195, "fat_g": 56},
            "meals": {
                "breakfast": {
                    "calories": 500,
                    "foods": [
                        {"name": "Oats", "amount_g": 80, "calories": 304, "protein_g": 11, "carbs_g": 54, "fat_g": 5},
                        {"name": "Egg (boiled)", "amount_g": 100, "calories": 155, "protein_g": 13, "carbs_g": 1, "fat_g": 11},
                        {"name": "Milk (low-fat)", "amount_g": 200, "calories": 86, "protein_g": 7, "carbs_g": 10, "fat_g": 2},
                    ],
                },
                "lunch": {
                    "calories": 700,
                    "foods": [
                        {"name": "Chicken Breast", "amount_g": 200, "calories": 330, "protein_g": 62, "carbs_g": 0, "fat_g": 7},
                        {"name": "Rice (cooked)", "amount_g": 200, "calories": 260, "protein_g": 5, "carbs_g": 57, "fat_g": 1},
                        {"name": "Broccoli", "amount_g": 150, "calories": 51, "protein_g": 4, "carbs_g": 10, "fat_g": 1},
                    ],
                },
                "dinner": {
                    "calories": 600,
                    "foods": [
                        {"name": "Salmon", "amount_g": 150, "calories": 311, "protein_g": 31, "carbs_g": 0, "fat_g": 20},
                        {"name": "Sweet Potato", "amount_g": 200, "calories": 172, "protein_g": 3, "carbs_g": 40, "fat_g": 0},
                        {"name": "Spinach (sautéed)", "amount_g": 100, "calories": 23, "protein_g": 3, "carbs_g": 4, "fat_g": 0},
                    ],
                },
                "snack": {
                    "calories": 200,
                    "foods": [
                        {"name": "Greek Yogurt (0%)", "amount_g": 200, "calories": 118, "protein_g": 20, "carbs_g": 9, "fat_g": 0},
                        {"name": "Banana", "amount_g": 100, "calories": 89, "protein_g": 1, "carbs_g": 23, "fat_g": 0},
                    ],
                },
            },
            "supplements": ["Whey protein post-workout if daily protein target is hard to hit from food alone", "Vitamin D3 1000 IU / day"],
            "diet_tips": [
                "Eat protein with every meal to support muscle retention during the cut.",
                "Drink 2–3 L of water daily; hunger can mask thirst.",
                "Prioritise whole foods; keep ultra-processed foods below 20% of total intake.",
            ],
        }
        s.add(NutritionPlan(
            user_id=user.id,
            daily_calories=2000,
            protein_g=165,
            carbs_g=195,
            fat_g=56,
            meal_plan=meal_plan_data,
            is_active=True,
            notes="AI-generated 2000 kcal fat-loss plan",
        ))

        # ── FoodLog — 3 days of meal entries ────────────────────────────────
        food_entries = [
            # (days_ago, meal_type, food_name, amount_g, calories, protein_g, carbs_g, fat_g)
            # Day -2
            (2, "breakfast", "Oats",          80,  304, 11, 54,  5),
            (2, "breakfast", "Egg (boiled)", 100,  155, 13,  1, 11),
            (2, "lunch",     "Chicken Breast",200,  330, 62,  0,  7),
            (2, "lunch",     "Rice (cooked)", 200,  260,  5, 57,  1),
            (2, "dinner",    "Salmon",         150, 311, 31,  0, 20),
            (2, "dinner",    "Sweet Potato",   200, 172,  3, 40,  0),
            (2, "snack",     "Greek Yogurt",   200, 118, 20,  9,  0),
            # Day -1
            (1, "breakfast", "Oats",           80, 304, 11, 54,  5),
            (1, "breakfast", "Milk (low-fat)", 200,  86,  7, 10,  2),
            (1, "lunch",     "Chicken Breast", 180, 297, 56,  0,  6),
            (1, "lunch",     "Rice (cooked)",  150, 195,  4, 43,  1),
            (1, "lunch",     "Broccoli",       150,  51,  4, 10,  1),
            (1, "dinner",    "Salmon",         150, 311, 31,  0, 20),
            (1, "dinner",    "Spinach",        100,  23,  3,  4,  0),
            (1, "snack",     "Banana",         120, 107,  1, 27,  0),
            (1, "snack",     "Greek Yogurt",   150,  89, 15,  7,  0),
            # Today
            (0, "breakfast", "Oats",           80, 304, 11, 54,  5),
            (0, "breakfast", "Egg (boiled)",  100, 155, 13,  1, 11),
            (0, "lunch",     "Chicken Breast",200, 330, 62,  0,  7),
            (0, "lunch",     "Rice (cooked)", 200, 260,  5, 57,  1),
            (0, "snack",     "Greek Yogurt",  200, 118, 20,  9,  0),
            (0, "snack",     "Banana",        100,  89,  1, 23,  0),
        ]
        for (days_ago, meal, name, amt, cal, pro, carb, fat) in food_entries:
            log_time = _days_ago(days_ago).replace(
                hour={"breakfast": 8, "lunch": 12, "dinner": 18, "snack": 15}[meal],
                minute=0, second=0, microsecond=0,
            )
            s.add(FoodLog(
                user_id=user.id,
                logged_at=log_time,
                meal_type=meal,
                food_name=name,
                amount_g=amt,
                calories=cal,
                protein_g=pro,
                carbs_g=carb,
                fat_g=fat,
            ))

        print("✅ Seed data inserted successfully.")
        print(f"   User     : {user.name}, {user.age}yo {user.gender}, {user.weight_kg}kg, goal={user.goal}")
        print(f"   Body recs : {len(records)} weekly entries (12 weeks)")
        print(f"   Fitness  : Upper/Lower Split (4 days)")
        print(f"   Nutrition: 2000 kcal/day  P:{165}g  C:{195}g  F:{56}g")
        print(f"   Food logs: {len(food_entries)} entries across 3 days")


if __name__ == "__main__":
    seed()
