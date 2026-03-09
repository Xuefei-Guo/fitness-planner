"""
Node: Progress Evaluator
================================================================================
Summary
-------
A LangGraph node that uses an LLM to evaluate a user's fitness progress and
generate actionable adjustment recommendations.

The public entry point is `evaluate_progress(state)`, which reads user profile,
health metrics, and historical body records from `FitnessPlannerState`, calls
the LLM with a structured prompt, parses the JSON response, and writes the
result back into `state["summary"]` as a JSON string.

Workflow
--------
1. Extract `user_profile`, `health_metrics`, and `body_records` from state.
2. Guard against empty `body_records` — return a clear "insufficient data"
   response immediately rather than sending a meaningless prompt to the LLM.
3. Build a structured prompt injecting user context and the full record history.
4. Invoke the LLM (no tools; pure generation) with `PROGRESS_EVAL_SYSTEM_PROMPT`
   as the system message.
5. Parse the JSON response via `extract_json`; on failure log the error and
   return a safe fallback dict containing the error message.
6. Serialize the evaluation dict to a JSON string and store under `summary`.

LLM output schema
-----------------
{
  "assessment"  : str  — overall progress conclusion,
  "trend"       : "positive" | "negative" | "stable",
  "trend_detail": str  — explanation of the trend,
  "adjustments" : list[str] — specific plan adjustment suggestions,
  "motivation"  : str  — encouraging message for the user
}

State keys consumed
-------------------
- user_profile : name, (any fields shown to LLM)
- health_metrics: bmi
- body_records  : list of historical weight/measurement entries
- fitness_goal  : lose_fat | gain_muscle | maintain | endurance

State keys produced
-------------------
- summary      : JSON string of the evaluation dict
- current_step : "progress_evaluated"
"""
import json
import logging
from functools import lru_cache

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from agents.state import FitnessPlannerState
from utils.prompts import PROGRESS_EVAL_SYSTEM_PROMPT
from utils.json_utils import extract_json
from utils.config import ANTHROPIC_MODEL, LLM_TIMEOUT, LLM_TEMPERATURE_EVAL


@lru_cache(maxsize=1)
def _get_llm() -> ChatAnthropic:
    """Return a cached ChatAnthropic instance (one per process)."""
    return ChatAnthropic(model=ANTHROPIC_MODEL, temperature=LLM_TEMPERATURE_EVAL, timeout=LLM_TIMEOUT)

_logger = logging.getLogger(__name__)


def evaluate_progress(state: FitnessPlannerState) -> FitnessPlannerState:
    """Analyze historical body records and generate a progress evaluation with adjustment recommendations."""
    profile = state.get("user_profile", {})
    metrics = state.get("health_metrics", {})
    body_records = state.get("body_records", [])

    if not body_records:
        evaluation = {
            "assessment": "No body records available yet. Start logging your measurements to track progress.",
            "trend": "stable",
            "trend_detail": "Insufficient data",
            "adjustments": [],
            "motivation": "Log your first measurement to get started!",
        }
        return {**state, "summary": json.dumps(evaluation, ensure_ascii=False), "current_step": "progress_evaluated"}

    llm = _get_llm()

    user_content = f"""
User: {profile.get("name", "User")}
Goal: {state.get("fitness_goal", "maintain")}
Current BMI: {metrics.get("bmi", "Unknown")}

Progress data: {json.dumps(body_records, ensure_ascii=False, default=str)}

Please provide:
1. Progress assessment (whether it is proceeding as expected)
2. Data trend analysis
3. Plan adjustment recommendations
4. Motivational message

Return JSON:
{{
  "assessment": "assessment conclusion",
  "trend": "positive/negative/stable",
  "trend_detail": "trend details",
  "adjustments": ["suggestion 1", "suggestion 2"],
  "motivation": "motivational message"
}}
"""

    messages = [
        SystemMessage(content=PROGRESS_EVAL_SYSTEM_PROMPT),
        HumanMessage(content=user_content),
    ]

    try:
        _logger.info("progress_evaluator: calling LLM")
        response = llm.invoke(messages)
        content = response.content if isinstance(response.content, str) else response.content[0].get("text", "")
        _logger.info(
            "progress_evaluator: call succeeded, response length=%s chars, preview=%r",
            len(content),
            content[:100],
        )
        evaluation = extract_json(content)
    except Exception as e:
        _logger.error("Progress evaluation failed", exc_info=True)
        evaluation = {"assessment": "Evaluation temporarily unavailable", "error": str(e)}

    return {**state, "summary": json.dumps(evaluation, ensure_ascii=False), "current_step": "progress_evaluated"}
