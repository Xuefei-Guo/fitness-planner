"""Streamlit 主入口"""
import streamlit as st
from dotenv import load_dotenv
load_dotenv()  # 加载 .env 文件

from database.db import init_db

# 初始化数据库
init_db()

st.set_page_config(
    page_title="AI 健身营养助手",
    page_icon="💪",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("💪 AI 健身营养助手")
st.markdown("---")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.info("👤 **用户资料**\n\n录入基本信息和健身目标")
with col2:
    st.info("📊 **身体追踪**\n\n记录每日体重和身体指标")
with col3:
    st.info("🏋️ **健身计划**\n\nAI 生成个性化训练计划")
with col4:
    st.info("🥗 **营养计划**\n\nAI 定制每日饮食方案")

st.markdown("---")

col5, col6, col7 = st.columns(3)
with col5:
    st.success("🍽️ **饮食日志**\n\n记录每餐，追踪营养摄入")
with col6:
    st.success("📈 **进度报告**\n\n可视化进度，AI 评估反馈")
with col7:
    st.success("💬 **AI 助手**\n\n随时咨询健身营养问题")

st.markdown("---")
st.markdown("👈 **请从左侧菜单选择功能开始使用**")

# 显示 .env 配置提示
import os
if not os.getenv("OPENAI_API_KEY"):
    st.warning("⚠️ 未检测到 OPENAI_API_KEY，AI 生成功能将不可用。请在 `.env` 文件中配置 API Key。")
