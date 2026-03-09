"""
JSON Extraction Utility
================================================================================
Summary
-------
Single helper function for robustly parsing JSON out of raw LLM text output.

LLMs frequently wrap their JSON responses in markdown code fences or prefix
them with prose.  `extract_json` handles three common formats:

1. Fenced code block  — ```json { ... } ```  or  ``` { ... } ```
2. Bare JSON with leading prose — scans forward to the first `{` or `[
3. Clean JSON string — passed directly to json.loads

Raises ValueError (chained from JSONDecodeError) on parse failure, including
up to 300 characters of the raw content for debugging.

Used by agents/nodes/fitness_planner.py and agents/nodes/nutrition_planner.py
to extract structured plan data from agent output.
"""
import re
import json


def extract_json(text: str) -> dict | list:
    """
    Safely extract a JSON object from LLM output.

    Supports the following formats:
      - ```json ... ```
      - ``` ... ```
      - bare JSON string

    :raises ValueError: Raised on parse failure, including the first 300 characters as debug info.
    """
    # Prefer JSON found inside a code block
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if match:
        text = match.group(1)

    text = text.strip()

    # If the text has extra leading content, locate the first '{' or '['
    if text and text[0] not in ("{", "["):
        brace_pos = text.find("{")
        bracket_pos = text.find("[")
        start = min(
            brace_pos if brace_pos != -1 else len(text),
            bracket_pos if bracket_pos != -1 else len(text),
        )
        if start < len(text):
            text = text[start:]

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Failed to parse JSON from LLM output: {exc}\nRaw content snippet: {text[:300]}"
        ) from exc
