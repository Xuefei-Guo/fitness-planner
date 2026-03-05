"""MCP Server: 运动动作库工具"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Exercise Server")

# 内置运动动作数据库（可扩展接入 ExerciseDB API）
EXERCISE_DB: list[dict] = [
    # 胸部
    {"id": 1, "name": "卧推", "muscle": "chest", "equipment": "barbell", "level": "intermediate",
     "description": "平板哑铃/杠铃卧推，重点训练胸大肌中部", "sets": "4x8-12", "rest_sec": 90},
    {"id": 2, "name": "上斜哑铃飞鸟", "muscle": "chest", "equipment": "dumbbell", "level": "intermediate",
     "description": "上斜卧推凳，训练胸大肌上部", "sets": "3x12-15", "rest_sec": 60},
    {"id": 3, "name": "俯卧撑", "muscle": "chest", "equipment": "bodyweight", "level": "beginner",
     "description": "标准俯卧撑，综合胸肌训练", "sets": "3x15-20", "rest_sec": 60},
    # 背部
    {"id": 4, "name": "引体向上", "muscle": "back", "equipment": "bodyweight", "level": "intermediate",
     "description": "宽握引体向上，训练背阔肌", "sets": "4x6-10", "rest_sec": 90},
    {"id": 5, "name": "坐姿划船", "muscle": "back", "equipment": "cable", "level": "beginner",
     "description": "绳索坐姿划船，训练背部中部", "sets": "4x10-12", "rest_sec": 60},
    {"id": 6, "name": "硬拉", "muscle": "back", "equipment": "barbell", "level": "advanced",
     "description": "传统硬拉，全身复合动作", "sets": "4x5-8", "rest_sec": 120},
    # 腿部
    {"id": 7, "name": "深蹲", "muscle": "legs", "equipment": "barbell", "level": "intermediate",
     "description": "杠铃深蹲，腿部力量核心动作", "sets": "4x8-12", "rest_sec": 120},
    {"id": 8, "name": "腿举", "muscle": "legs", "equipment": "machine", "level": "beginner",
     "description": "器械腿举，安全有效的股四头肌训练", "sets": "4x10-15", "rest_sec": 90},
    {"id": 9, "name": "罗马尼亚硬拉", "muscle": "legs", "equipment": "dumbbell", "level": "intermediate",
     "description": "哑铃罗马尼亚硬拉，训练腘绳肌和臀部", "sets": "3x10-12", "rest_sec": 90},
    {"id": 10, "name": "保加利亚分腿蹲", "muscle": "legs", "equipment": "dumbbell", "level": "intermediate",
     "description": "单腿深蹲变式，提升平衡与腿部力量", "sets": "3x10-12/腿", "rest_sec": 60},
    # 肩部
    {"id": 11, "name": "哑铃肩推", "muscle": "shoulders", "equipment": "dumbbell", "level": "beginner",
     "description": "坐姿哑铃肩推，训练三角肌前束和中束", "sets": "4x10-12", "rest_sec": 60},
    {"id": 12, "name": "侧平举", "muscle": "shoulders", "equipment": "dumbbell", "level": "beginner",
     "description": "哑铃侧平举，强化三角肌中束", "sets": "3x15-20", "rest_sec": 45},
    # 手臂
    {"id": 13, "name": "哑铃弯举", "muscle": "biceps", "equipment": "dumbbell", "level": "beginner",
     "description": "交替哑铃弯举，训练肱二头肌", "sets": "3x12-15", "rest_sec": 45},
    {"id": 14, "name": "绳索下压", "muscle": "triceps", "equipment": "cable", "level": "beginner",
     "description": "绳索下压，训练肱三头肌", "sets": "3x12-15", "rest_sec": 45},
    # 核心
    {"id": 15, "name": "平板支撑", "muscle": "core", "equipment": "bodyweight", "level": "beginner",
     "description": "标准平板支撑，锻炼核心稳定性", "sets": "3x30-60秒", "rest_sec": 45},
    {"id": 16, "name": "卷腹", "muscle": "core", "equipment": "bodyweight", "level": "beginner",
     "description": "标准卷腹，强化腹直肌", "sets": "3x20-25", "rest_sec": 45},
    # 有氧
    {"id": 17, "name": "跑步", "muscle": "cardio", "equipment": "treadmill", "level": "beginner",
     "description": "跑步机有氧，提升心肺功能", "sets": "20-40分钟", "rest_sec": 0},
    {"id": 18, "name": "跳绳", "muscle": "cardio", "equipment": "bodyweight", "level": "beginner",
     "description": "高效有氧跳绳训练", "sets": "15-30分钟", "rest_sec": 0},
]


@mcp.tool()
def search_exercises_by_muscle(muscle_group: str, level: str = "") -> list[dict]:
    """
    按肌肉群搜索运动动作。
    muscle_group: chest | back | legs | shoulders | biceps | triceps | core | cardio
    level: beginner | intermediate | advanced (可选)
    """
    results = [e for e in EXERCISE_DB if muscle_group.lower() in e["muscle"]]
    if level:
        results = [e for e in results if e["level"] == level.lower()]
    return results


@mcp.tool()
def get_exercise_detail(exercise_id: int) -> dict:
    """获取运动动作详情"""
    for e in EXERCISE_DB:
        if e["id"] == exercise_id:
            return e
    return {"error": f"未找到 ID={exercise_id} 的动作"}


@mcp.tool()
def build_weekly_workout(
    goal: str,
    days_per_week: int,
    level: str = "beginner",
) -> dict:
    """
    生成一周训练计划框架。
    goal: lose_fat | gain_muscle | maintain | endurance
    days_per_week: 3 | 4 | 5 | 6
    """
    # 根据目标和天数决定分化方式
    if days_per_week <= 3:
        split = "全身训练 (Full Body)"
        schedule = {
            "周一": ["chest", "back", "legs", "core"],
            "周三": ["shoulders", "biceps", "triceps", "core"],
            "周五": ["legs", "back", "chest", "core"],
        }
    elif days_per_week == 4:
        split = "上下肢分化 (Upper/Lower)"
        schedule = {
            "周一": ["chest", "back", "shoulders"],
            "周二": ["legs", "core"],
            "周四": ["chest", "biceps", "triceps"],
            "周五": ["legs", "core"],
        }
    else:
        split = "推拉腿分化 (PPL)"
        schedule = {
            "周一": ["chest", "shoulders", "triceps"],
            "周二": ["back", "biceps", "core"],
            "周三": ["legs"],
            "周四": ["chest", "shoulders", "triceps"],
            "周五": ["back", "biceps", "core"],
            "周六": ["legs", "cardio"],
        }

    # 为每天选择动作
    weekly_plan = {}
    for day, muscles in schedule.items():
        day_exercises = []
        for muscle in muscles:
            exs = [e for e in EXERCISE_DB if e["muscle"] == muscle and
                   (level == "advanced" or e["level"] in ("beginner", "intermediate"))]
            day_exercises.extend(exs[:2])  # 每个肌群最多2个动作
        weekly_plan[day] = day_exercises

    # 有氧安排
    if goal in ("lose_fat", "endurance"):
        for day in list(weekly_plan.keys())[:3]:
            cardio = [e for e in EXERCISE_DB if e["muscle"] == "cardio"][:1]
            weekly_plan[day].extend(cardio)

    return {"split": split, "days_per_week": days_per_week, "goal": goal, "weekly_plan": weekly_plan}


if __name__ == "__main__":
    mcp.run()
