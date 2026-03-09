"""
Database layer — connection, session management, and CRUD operations
================================================================================
Summary
-------
Provides the SQLAlchemy engine, session factory, and all CRUD helpers used by
the Streamlit pages and agent nodes.  The database is a local SQLite file
stored alongside this module (`fitness.db`).

Session management
------------------
Two context managers are provided:
- `get_write_session()`: commits on clean exit, rolls back on exception.
- `get_read_session()`: no commit, closes immediately after reads.
All CRUD helpers use one of these internally — callers never manage sessions directly.

Single-user design
------------------
`upsert_profile` / `get_profile` treat the database as single-user: the first
`UserProfile` row is always used.  All other tables use `user_id` FK so the
schema is ready for multi-user if needed.

CRUD helpers
------------
- UserProfile  : upsert_profile, get_profile
- BodyRecord   : add_body_record, get_body_records (latest N, default 90)
- FitnessPlan  : save_fitness_plan (deactivates prior plans), get_active_fitness_plan
- NutritionPlan: save_nutrition_plan (deactivates prior plans), get_active_nutrition_plan
- FoodLog      : add_food_log, get_food_logs (filtered by calendar date)

Initialisation
--------------
`init_db()` creates all tables via `Base.metadata.create_all` and is called
both explicitly from `app.py` and automatically on module import so that every
Streamlit page can access the DB regardless of execution order.
"""
from datetime import datetime as dt, date, time
from pathlib import Path
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from database.models import Base, UserProfile, BodyRecord, FitnessPlan, NutritionPlan, FoodLog

# Database file path
DB_DIR = Path(__file__).parent
DB_PATH = DB_DIR / "fitness.db"

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db():
    """Initialize the database and create all tables."""
    Base.metadata.create_all(engine)


@contextmanager
def get_write_session():
    """Write session context manager (commit/rollback/close)."""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def get_read_session():
    """Read-only session context manager (close only, no commit)."""
    session: Session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# ─── UserProfile ──────────────────────────────────────────────────────────────

def upsert_profile(data: dict) -> UserProfile:
    with get_write_session() as s:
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
    with get_read_session() as s:
        return s.query(UserProfile).first()


# ─── BodyRecord ───────────────────────────────────────────────────────────────

def add_body_record(user_id: int, data: dict) -> BodyRecord:
    with get_write_session() as s:
        record = BodyRecord(user_id=user_id, **data)
        s.add(record)
        s.flush()
        s.refresh(record)
        return record


def get_body_records(user_id: int, limit: int = 90) -> list[BodyRecord]:
    with get_read_session() as s:
        return (
            s.query(BodyRecord)
            .filter(BodyRecord.user_id == user_id)
            .order_by(BodyRecord.recorded_at.desc())
            .limit(limit)
            .all()
        )


# ─── FitnessPlan ──────────────────────────────────────────────────────────────

def save_fitness_plan(user_id: int, plan_data: dict, notes: str = "") -> FitnessPlan:
    with get_write_session() as s:
        # Mark old plans as inactive
        s.query(FitnessPlan).filter(FitnessPlan.user_id == user_id).update({"is_active": False})
        plan = FitnessPlan(user_id=user_id, plan_data=plan_data, notes=notes)
        s.add(plan)
        s.flush()
        s.refresh(plan)
        return plan


def get_active_fitness_plan(user_id: int) -> FitnessPlan | None:
    with get_read_session() as s:
        return (
            s.query(FitnessPlan)
            .filter(FitnessPlan.user_id == user_id, FitnessPlan.is_active.is_(True))
            .order_by(FitnessPlan.created_at.desc())
            .first()
        )


# ─── NutritionPlan ────────────────────────────────────────────────────────────

def save_nutrition_plan(user_id: int, data: dict) -> NutritionPlan:
    with get_write_session() as s:
        s.query(NutritionPlan).filter(NutritionPlan.user_id == user_id).update({"is_active": False})
        plan = NutritionPlan(user_id=user_id, **data)
        s.add(plan)
        s.flush()
        s.refresh(plan)
        return plan


def get_active_nutrition_plan(user_id: int) -> NutritionPlan | None:
    with get_read_session() as s:
        return (
            s.query(NutritionPlan)
            .filter(NutritionPlan.user_id == user_id, NutritionPlan.is_active.is_(True))
            .order_by(NutritionPlan.created_at.desc())
            .first()
        )


# ─── FoodLog ──────────────────────────────────────────────────────────────────

def add_food_log(user_id: int, data: dict) -> FoodLog:
    with get_write_session() as s:
        log = FoodLog(user_id=user_id, **data)
        s.add(log)
        s.flush()
        s.refresh(log)
        return log


def get_food_logs(user_id: int, date_str: str) -> list[FoodLog]:
    """Fetch food logs for a given day (date_str: YYYY-MM-DD)."""
    day = date.fromisoformat(date_str)
    start_dt = dt.combine(day, time.min)
    end_dt   = dt.combine(day, time.max)
    with get_read_session() as s:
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


# Auto-initialize the database on module import (ensures all pages can access the DB regardless of execution order)
init_db()
