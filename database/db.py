"""数据库连接与 CRUD 操作"""
import os
from pathlib import Path
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from database.models import Base, UserProfile, BodyRecord, FitnessPlan, NutritionPlan, FoodLog

# 数据库文件路径
DB_DIR = Path(__file__).parent
DB_PATH = DB_DIR / "fitness.db"

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db():
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(engine)


@contextmanager
def get_session():
    """数据库 Session 上下文管理器"""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ─── UserProfile ──────────────────────────────────────────────────────────────

def upsert_profile(data: dict) -> UserProfile:
    with get_session() as s:
        profile = s.query(UserProfile).first()
        if profile:
            for k, v in data.items():
                setattr(profile, k, v)
        else:
            profile = UserProfile(**data)
            s.add(profile)
        s.flush()
        s.refresh(profile)
        return profile


def get_profile() -> UserProfile | None:
    with get_session() as s:
        return s.query(UserProfile).first()


# ─── BodyRecord ───────────────────────────────────────────────────────────────

def add_body_record(user_id: int, data: dict) -> BodyRecord:
    with get_session() as s:
        record = BodyRecord(user_id=user_id, **data)
        s.add(record)
        s.flush()
        s.refresh(record)
        return record


def get_body_records(user_id: int, limit: int = 90) -> list[BodyRecord]:
    with get_session() as s:
        return (
            s.query(BodyRecord)
            .filter(BodyRecord.user_id == user_id)
            .order_by(BodyRecord.recorded_at.desc())
            .limit(limit)
            .all()
        )


# ─── FitnessPlan ──────────────────────────────────────────────────────────────

def save_fitness_plan(user_id: int, plan_data: dict, notes: str = "") -> FitnessPlan:
    with get_session() as s:
        # 将旧计划标记为非活跃
        s.query(FitnessPlan).filter(FitnessPlan.user_id == user_id).update({"is_active": 0})
        plan = FitnessPlan(user_id=user_id, plan_data=plan_data, notes=notes)
        s.add(plan)
        s.flush()
        s.refresh(plan)
        return plan


def get_active_fitness_plan(user_id: int) -> FitnessPlan | None:
    with get_session() as s:
        return (
            s.query(FitnessPlan)
            .filter(FitnessPlan.user_id == user_id, FitnessPlan.is_active == 1)
            .order_by(FitnessPlan.created_at.desc())
            .first()
        )


# ─── NutritionPlan ────────────────────────────────────────────────────────────

def save_nutrition_plan(user_id: int, data: dict) -> NutritionPlan:
    with get_session() as s:
        s.query(NutritionPlan).filter(NutritionPlan.user_id == user_id).update({"is_active": 0})
        plan = NutritionPlan(user_id=user_id, **data)
        s.add(plan)
        s.flush()
        s.refresh(plan)
        return plan


def get_active_nutrition_plan(user_id: int) -> NutritionPlan | None:
    with get_session() as s:
        return (
            s.query(NutritionPlan)
            .filter(NutritionPlan.user_id == user_id, NutritionPlan.is_active == 1)
            .order_by(NutritionPlan.created_at.desc())
            .first()
        )


# ─── FoodLog ──────────────────────────────────────────────────────────────────

def add_food_log(user_id: int, data: dict) -> FoodLog:
    with get_session() as s:
        log = FoodLog(user_id=user_id, **data)
        s.add(log)
        s.flush()
        s.refresh(log)
        return log


def get_food_logs(user_id: int, date_str: str) -> list[FoodLog]:
    """获取某天的饮食记录（date_str: YYYY-MM-DD）"""
    from datetime import datetime as dt
    start_dt = dt.fromisoformat(f"{date_str} 00:00:00")
    end_dt   = dt.fromisoformat(f"{date_str} 23:59:59")
    with get_session() as s:
        return (
            s.query(FoodLog)
            .filter(
                FoodLog.user_id == user_id,
                FoodLog.logged_at >= start_dt,
                FoodLog.logged_at <= end_dt,
            )
            .order_by(FoodLog.logged_at)
            .all()
        )
