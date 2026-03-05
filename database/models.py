"""SQLAlchemy 数据库模型定义"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, Float, String,
    DateTime, Text, ForeignKey, JSON
)
from sqlalchemy.orm import DeclarativeBase, relationship


def _utcnow() -> datetime:
    """Return current UTC time as a naive datetime (consistent with SQLite storage)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    """用户基本资料"""
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    age = Column(Integer)
    gender = Column(String(10))           # male / female / other
    height_cm = Column(Float)
    activity_level = Column(String(50))   # sedentary / light / moderate / active / very_active
    goal = Column(String(50))             # lose_fat / gain_muscle / maintain / endurance
    health_notes = Column(Text)           # 健康限制/备注
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    body_records = relationship("BodyRecord", back_populates="user", cascade="all, delete-orphan")
    fitness_plans = relationship("FitnessPlan", back_populates="user", cascade="all, delete-orphan")
    nutrition_plans = relationship("NutritionPlan", back_populates="user", cascade="all, delete-orphan")
    food_logs = relationship("FoodLog", back_populates="user", cascade="all, delete-orphan")


class BodyRecord(Base):
    """身体指标记录"""
    __tablename__ = "body_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    recorded_at = Column(DateTime, default=_utcnow)
    weight_kg = Column(Float)
    body_fat_pct = Column(Float)          # 体脂率 %
    muscle_mass_kg = Column(Float)
    waist_cm = Column(Float)
    hip_cm = Column(Float)
    chest_cm = Column(Float)
    bmi = Column(Float)
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="body_records")


class FitnessPlan(Base):
    """健身计划"""
    __tablename__ = "fitness_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    week_start = Column(DateTime)
    plan_data = Column(JSON)              # 完整计划 JSON（按天/动作/组数/次数）
    is_active = Column(Integer, default=1)  # 1=当前使用
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="fitness_plans")


class NutritionPlan(Base):
    """营养计划"""
    __tablename__ = "nutrition_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    daily_calories = Column(Integer)
    protein_g = Column(Float)
    carbs_g = Column(Float)
    fat_g = Column(Float)
    meal_plan = Column(JSON)              # 每餐食物建议
    is_active = Column(Integer, default=1)
    notes = Column(Text)

    user = relationship("UserProfile", back_populates="nutrition_plans")


class FoodLog(Base):
    """每日饮食记录"""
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
