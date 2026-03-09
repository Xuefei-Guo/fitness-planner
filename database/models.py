"""
SQLAlchemy ORM model definitions
================================================================================
Summary
-------
Defines the five database tables used by the application, mapped as SQLAlchemy
ORM classes that all inherit from the shared `Base` (DeclarativeBase).

Timestamp convention
--------------------
All `DateTime` columns store **naive UTC** datetimes.  `_utcnow()` produces
`datetime.now(timezone.utc).replace(tzinfo=None)` to work around SQLite's
lack of timezone support while keeping all timestamps in UTC.

Models
------
- UserProfile   : one row per user; owns all other records via FK relationships
                  with `cascade="all, delete-orphan"`
- BodyRecord    : periodic body measurements (weight, BF%, waist, BMI, …)
- FitnessPlan   : AI-generated weekly training plan stored as JSON;
                  only one active plan per user (`is_active=True`)
- NutritionPlan : AI-generated daily meal plan stored as JSON;
                  only one active plan per user (`is_active=True`)
- FoodLog       : individual meal entries logged by the user

`is_active` flag
----------------
Both `FitnessPlan` and `NutritionPlan` use a `Boolean` `is_active` column.
When a new plan is saved, all prior rows are set to `False` by `db.py` before
inserting the new one, ensuring at most one active plan exists at any time.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, Float, String,
    DateTime, Text, ForeignKey, JSON, Boolean
)
from sqlalchemy.orm import DeclarativeBase, relationship


def _utcnow() -> datetime:
    """Return current UTC time as a naive datetime (consistent with SQLite storage)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    """Basic user profile."""
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    age = Column(Integer)
    gender = Column(String(10))           # male / female / other
    height_cm = Column(Float)
    weight_kg = Column(Float)             # current weight (kg)
    activity_level = Column(String(50))   # sedentary / light / moderate / active / very_active
    goal = Column(String(50))             # lose_fat / gain_muscle / maintain / endurance
    days_per_week = Column(Integer)       # training days per week (1–6)
    health_notes = Column(Text)           # health restrictions / notes
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    body_records = relationship("BodyRecord", back_populates="user", cascade="all, delete-orphan")
    fitness_plans = relationship("FitnessPlan", back_populates="user", cascade="all, delete-orphan")
    nutrition_plans = relationship("NutritionPlan", back_populates="user", cascade="all, delete-orphan")
    food_logs = relationship("FoodLog", back_populates="user", cascade="all, delete-orphan")


class BodyRecord(Base):
    """Body metrics record."""
    __tablename__ = "body_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    recorded_at = Column(DateTime, default=_utcnow)
    weight_kg = Column(Float)
    body_fat_pct = Column(Float)          # body fat percentage %
    muscle_mass_kg = Column(Float)
    waist_cm = Column(Float)
    hip_cm = Column(Float)
    chest_cm = Column(Float)
    bmi = Column(Float)
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="body_records")


class FitnessPlan(Base):
    """Fitness plan."""
    __tablename__ = "fitness_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    week_start = Column(DateTime)
    plan_data = Column(JSON)              # full plan JSON (by day / exercise / sets / reps)
    is_active = Column(Boolean, default=True)  # True = currently active
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="fitness_plans")


class NutritionPlan(Base):
    """Nutrition plan."""
    __tablename__ = "nutrition_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    daily_calories = Column(Integer)
    protein_g = Column(Float)
    carbs_g = Column(Float)
    fat_g = Column(Float)
    meal_plan = Column(JSON)              # per-meal food suggestions
    is_active = Column(Boolean, default=True)
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="nutrition_plans")


class FoodLog(Base):
    """Daily food log."""
    __tablename__ = "food_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    logged_at = Column(DateTime, default=_utcnow)
    meal_type = Column(String(20))        # breakfast / lunch / dinner / snack
    food_name = Column(String(200))
    amount_g = Column(Float)
    calories = Column(Float)
    protein_g = Column(Float)
    carbs_g = Column(Float)
    fat_g = Column(Float)

    user = relationship("UserProfile", back_populates="food_logs")
