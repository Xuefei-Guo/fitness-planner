"""
Page 7: AI Chat Interface for Fitness & Nutrition Assistance
================================================================================
Summary
-------
Streamlit conversational chat page backed by a LangChain ChatAnthropic model.

System context is built once per turn by `build_system_context()`:
- Starts from `CHAT_SYSTEM_PROMPT` (base persona / instructions)
- Appends the user's profile (name, age, gender, height, activity level, goal,
  health notes) if a profile exists
- Appends the active fitness plan (split type, weekly summary) if one exists
- Appends the active nutrition plan (daily calories, macros) if one exists
This gives the LLM full awareness of the user's current state without storing
it in chat history (it is injected fresh as a SystemMessage on every turn).

Conversation flow:
- Chat history is kept in `st.session_state.chat_messages` as a list of
  {role, content} dicts; session initialises with a canned welcome message
- On each user submission the full history (as LangChain message objects) plus
  the new user message is sent to the LLM via `llm.stream()` and rendered with
  `st.write_stream()` for a streaming effect
- The ChatAnthropic client is cached via `@st.cache_resource` so it is created
  only once per Streamlit session rather than on every message
- A sidebar button clears the chat history and reruns the page

Requires ANTHROPIC_API_KEY to be set; shows an error and stops if missing.
"""
import os
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_anthropic import ChatAnthropic
from database.db import get_profile, get_active_fitness_plan, get_active_nutrition_plan
from utils.config import ANTHROPIC_MODEL, LLM_TIMEOUT, LLM_TEMPERATURE_CHAT
from utils.prompts import CHAT_SYSTEM_PROMPT

st.set_page_config(page_title="AI Chat", page_icon="💬")
st.title("💬 AI Fitness & Nutrition Assistant")
st.caption("Ask anything about fitness, nutrition, and plan adjustments at any time")

if not os.getenv("ANTHROPIC_API_KEY"):
    st.error("❌ ANTHROPIC_API_KEY is not configured.")
    st.stop()

profile = get_profile()

@st.cache_resource
def get_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=ANTHROPIC_MODEL,
        temperature=LLM_TEMPERATURE_CHAT,
        timeout=LLM_TIMEOUT,
        streaming=True,
    )


# ── Build System Context ────────────────────────────────────────────────────────────
def build_system_context() -> str:
    context = CHAT_SYSTEM_PROMPT

    if profile:
        context += f"""

User Profile:
- Name: {profile.name}, {profile.age} years old, {'Male' if profile.gender == 'male' else 'Female'}
- Height: {profile.height_cm}cm, Activity Level: {profile.activity_level}
- Fitness Goal: {profile.goal}
- Health Notes: {profile.health_notes or 'None'}
"""
        fitness_plan = get_active_fitness_plan(profile.id)
        if fitness_plan and fitness_plan.plan_data:
            plan = fitness_plan.plan_data
            context += f"\nCurrent Fitness Plan: {plan.get('split_type', '')} — {plan.get('weekly_summary', '')}"

        nutrition_plan = get_active_nutrition_plan(profile.id)
        if nutrition_plan:
            context += f"\nCurrent Nutrition Goal: {nutrition_plan.daily_calories}kcal/day, Protein: {nutrition_plan.protein_g}g, Carbs: {nutrition_plan.carbs_g}g, Fat: {nutrition_plan.fat_g}g"

    return context


# ── Initialize Chat History ────────────────────────────────────────────────────────────
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
    welcome = "Hello! I'm your AI fitness and nutrition assistant 💪\n\nI've learned about your profile and current plan, and I can help you with:\n- Answering fitness and nutrition questions\n- Explaining details of your current plan\n- Providing dietary and training suggestions\n- Analyzing your progress data\n\nWhat would you like to know?"
    st.session_state.chat_messages.append({"role": "assistant", "content": welcome})

# ── Show Chat History ──────────────────────────────────────────────────────────────
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ── User Input ─────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Enter your question..."):
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call LLM
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            lc_messages = [SystemMessage(content=build_system_context())]
            for m in st.session_state.chat_messages[:-1]:  # exclude the latest user message
                if m["role"] == "user":
                    lc_messages.append(HumanMessage(content=m["content"]))
                else:
                    lc_messages.append(AIMessage(content=m["content"]))
            lc_messages.append(HumanMessage(content=prompt))

            response = st.write_stream(get_llm().stream(lc_messages))

    st.session_state.chat_messages.append({"role": "assistant", "content": response})

# ── Clear Chat History ──────────────────────────────────────────────────────────────────
if st.sidebar.button("🗑️ Clear Chat History", type="secondary"):
    st.session_state.chat_messages = []
    st.rerun()
