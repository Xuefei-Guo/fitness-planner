"""Project-level configuration constants read from environment variables to avoid hardcoded values scattered across files."""
import os

# Anthropic / LLM configuration
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5")
LLM_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT", "90"))          # seconds
LLM_TEMPERATURE_PLAN: float = float(os.getenv("LLM_TEMPERATURE_PLAN", "0.3"))  # plan generation (higher determinism)
LLM_TEMPERATURE_EVAL: float = float(os.getenv("LLM_TEMPERATURE_EVAL", "0.4"))  # progress evaluation (slightly more creative)
LLM_TEMPERATURE_CHAT: float = float(os.getenv("LLM_TEMPERATURE_CHAT", "0.7"))  # chat assistant
