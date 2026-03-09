"""Streamlit main entry point"""
import os
import streamlit as st
from dotenv import load_dotenv
load_dotenv()  # Load .env file

from database.db import init_db

# Initialize database
init_db()

st.set_page_config(
    page_title="AI Fitness & Nutrition Assistant",
    page_icon="💪",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("💪 AI Fitness & Nutrition Assistant")
st.markdown("---")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.info("👤 **Profile**\n\nEnter basic info and fitness goals")
with col2:
    st.info("📊 **Body Tracking**\n\nLog daily weight and body metrics")
with col3:
    st.info("🏋️ **Fitness Plan**\n\nAI-generated personalized training plan")
with col4:
    st.info("🥗 **Nutrition Plan**\n\nAI-customized daily meal plan")

st.markdown("---")

col5, col6, col7 = st.columns(3)
with col5:
    st.success("🍽️ **Food Log**\n\nLog meals and track nutritional intake")
with col6:
    st.success("📈 **Progress Report**\n\nVisualize progress with AI feedback")
with col7:
    st.success("💬 **AI Assistant**\n\nAsk fitness and nutrition questions anytime")

st.markdown("---")
st.markdown("👈 **Select a feature from the left menu to get started**")

# Show .env configuration warning
if not os.getenv("ANTHROPIC_API_KEY"):
    st.warning("⚠️ ANTHROPIC_API_KEY not detected. AI generation features will be unavailable. Please configure your API Key in the `.env` file.")
