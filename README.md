# AI Fitness & Nutrition Planner

An AI-powered personalized fitness and nutrition planning application built with **Streamlit**, **LangGraph**, and **MCP (Model Context Protocol)**.

## Application Pages


### 1. Profile

Collects all personal data needed to personalise the AI-generated plans.

**Fields:**
- Basic info: name, age, gender, height (cm), current weight (kg)
- Activity level: Sedentary / Lightly Active / Moderately Active / Active / Very Active
- Fitness goal: 🔥 Lose Fat / 💪 Gain Muscle / ⚖️ Maintain Shape / 🏃 Improve Endurance
- Training days per week (slider: 1–6)
- Health notes: injuries, dietary restrictions, contraindications

On save, the profile is upserted in the database and key fields are synced to `st.session_state` for quick access by other pages within the same session.

![Profile Page](images/profile.png)

---

### 2. Body Tracking

Logs periodic body measurements and visualises historical trends.

**Add New Record (collapsible form):**
- Required: weight (kg) — BMI is auto-computed from stored height
- Optional: body fat %, muscle mass (kg), waist / hip / chest circumferences (cm), free-text notes


**Historical Trends:**
- Weight trend line chart
- Dual-axis chart: weight (primary Y) + body fat % (secondary Y)
- Latest-record metric cards: weight, BMI, body fat %, recorded time

![Body Tracking](images/bodyTracking1.png)
![Body Tracking Charts](images/bodyTracking2.png)

---

### 3. Fitness Plan

Displays the active AI-generated weekly training plan and triggers plan regeneration.

**Plan display:**
- Split type and weekly summary banner
- Tab-per-weekday layout — each training day lists exercises with sets × reps, rest time, and coaching tips; rest days show a recovery reminder
- "Progression Tips" expander with plan-level guidance

**Generate New Plan:**
- Adjust goal (Lose Fat / Gain Muscle / Maintain / Endurance), training days per week, and current weight
- Triggers `run_plan(mode="full")` — the full LangGraph pipeline (profile analysis → fitness plan → nutrition plan)
- A spinner with status message is shown during generation; the button is disabled to prevent duplicate submissions
- On success, the new plan is saved to the database and the page refreshes immediately

![Fitness Plan](images/fitnessPlan1.png)
![Fitness Plan Detail](images/fitnessPlan2.png)

---

### 4. Nutrition Plan

Displays the active AI-generated daily meal plan and triggers nutrition-only regeneration.

**Plan display:**
- Macro summary metric cards: daily calories, protein (g), carbohydrates (g), fat (g)
- Macro distribution donut chart (calorie share: protein × 4 / carbs × 4 / fat × 9)
- Tabs for Breakfast / Lunch / Dinner / Snack — each tab shows a food dataframe (food name, amount, calories, P/C/F) and a per-meal coaching tip
- "Diet Tips" expander with plan-level dietary guidance

**Generate New Nutrition Plan:**
- Adjust goal and current weight
- Triggers `run_plan(mode="nutrition")` — nutrition-only LangGraph pipeline (profile analysis → nutrition plan only), faster than regenerating the full plan
- Same duplicate-submission guard as the Fitness Plan page

![Nutrition Plan](images/nutritionPlan1.png)
![Nutrition Plan Detail](images/nutritionPlan2.png)

---

### 5. Food Log

Logs individual meal entries for any selected date and tracks cumulative daily intake.

**Daily summary (top of page):**
- Date picker — defaults to today; all data below updates when the date changes
- Metric cards: today's calories (with delta vs. plan target), protein (g), carbohydrates (g), fat (g)
- Bar chart of calories by meal type, with a dashed target-calorie reference line (from the active nutrition plan)

**Add Food Entry form:**
- Meal type: Breakfast / Lunch / Dinner / Snack
- Food name (free text), amount (g)
- Manual macro entry: calories (kcal), protein (g), carbohydrates (g), fat (g)
- `logged_at` is stored as a UTC-naive datetime combining the selected date with the current wall-clock time, so entries always appear under the correct calendar day

**Food log table:** full list of entries for the selected date, grouped by meal type.

![Food Log](images/foodLog1.png)
![Food Log Chart](images/foodLog2.png)

---

### 6. Progress Report

Consolidates body-record history into charts and triggers an AI progress evaluation.

**Key metric cards:** current weight (delta vs. first record, colour-inverted for lose-fat goals), BMI, body fat %, total record days.

**Trend charts (tabbed):**
- Weight trend over time
- Weight + body fat % dual-axis overlay

**AI Progress Evaluation:**
- Triggered by a button; calls `run_plan(mode="progress")` passing the last 90 body records
- Displays: trend badge (✅ Positive / ⚠️ Negative / ℹ️ Stable), overall assessment, trend detail, actionable plan-adjustment suggestions (bulleted list), and a motivational message

**Plan summary:** shows whether an active fitness plan (split type) and nutrition plan (daily calories + P/C/F macros) are in place.

![Progress Report](images/progressReport1.png)
![Progress Report AI Evaluation](images/progressReport2.png)

---

### 7. AI Chat

A free-form conversational assistant that is fully aware of the user's current profile and plans.

**Context injection (per turn):** `CHAT_SYSTEM_PROMPT` is extended at runtime with:
- User profile: name, age, gender, height, activity level, goal, health notes
- Active fitness plan summary: split type + weekly summary
- Active nutrition plan summary: daily calories + macro targets

This context is injected fresh as a `SystemMessage` on every turn — it is not stored in chat history, so it always reflects the latest saved data.

**Streaming responses:** replies are rendered via `st.write_stream()` for a real-time typing effect.

**Session management:**
- Chat history is kept in `st.session_state.chat_messages`; the session opens with a canned welcome message
- A sidebar "Clear Chat" button resets the history and reruns the page

The `ChatAnthropic` client is cached via `@st.cache_resource` so it is created only once per Streamlit session.

![AI Chat](images/aiChat.png)
---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit (multi-page) |
| Agent orchestration | LangGraph |
| LLM | Anthropic Claude (configurable via `ANTHROPIC_MODEL`, default `claude-haiku-4-5`) |
| Tool protocol | MCP via `langchain-mcp-adapters` |
| Database | SQLAlchemy + SQLite |
| Runtime bridge | `asyncio` + `threading` (sync ↔ async) |

---

## Project Structure

```
fitness-planner/
├── app.py                          # Streamlit entry point
├── pages/                          # Streamlit pages (sidebar navigation)
│   ├── 1_profile.py
│   ├── 2_body_tracking.py
│   ├── 3_fitness_plan.py
│   ├── 4_nutrition_plan.py
│   ├── 5_food_log.py
│   ├── 6_progress_report.py
│   └── 7_ai_chat.py
├── agents/                         # LangGraph workflows + nodes
│   ├── state.py                    # Shared TypedDict state schema
│   ├── graph.py                    # Workflow definitions & public API
│   ├── mcp_client.py               # MCP client factory & helpers
│   └── nodes/
│       ├── profile_analyzer.py     # Node: compute BMI / TDEE / macros
│       ├── fitness_planner.py      # Node: generate weekly training plan
│       ├── nutrition_planner.py    # Node: generate daily meal plan
│       └── progress_evaluator.py  # Node: evaluate progress from body records
├── mcp_servers/                    # Standalone MCP tool servers (stdio)
│   ├── calculator_server.py        # BMI, TDEE, macro calculations
│   ├── exercise_server.py          # Exercise library + weekly split builder
│   └── nutrition_server.py         # Food nutrition data + meal plan framework
├── database/                       # SQLAlchemy models & session management
├── utils/                          # Shared helpers (prompts, charts, config, …)
└── pyproject.toml
```

---

## Agent Architecture

### Shared State — `FitnessPlannerState`

All LangGraph nodes communicate through a single `TypedDict` state object:

| Key | Type | Description |
|---|---|---|
| `user_profile` | `UserProfileData` | Age, gender, height, weight, activity level, goal, etc. |
| `health_metrics` | `dict` | BMI, BMR, TDEE, macro targets, ideal weight range |
| `fitness_goal` | `str` | `lose_fat` \| `gain_muscle` \| `maintain` \| `endurance` |
| `fitness_plan` | `dict` | Structured weekly training plan JSON |
| `nutrition_plan` | `dict` | Structured daily meal plan JSON |
| `body_records` | `list[dict]` | Historical body measurements (progress graph only) |
| `summary` | `str` | JSON string output from the progress evaluator |
| `error` | `str` | Non-empty value causes conditional edges to route to `END` |
| `current_step` | `str` | Step identifier written by each node on completion |

---

### Three LangGraph Workflows

#### 1. Planner Graph (`mode="full"`)

Generates a complete fitness + nutrition plan from scratch.

```
analyze_profile
  └─(error?) END
  └─ generate_fitness_plan
       └─(error?) END
       └─ generate_nutrition_plan ──► END
```

Triggered when the user saves their profile or requests a new plan.

#### 2. Progress Graph (`mode="progress"`)

Evaluates the user's body-record history and produces recommendations.

```
analyze_profile ──► evaluate_progress ──► END
```

Triggered when the user opens the Progress Report page.

#### 3. Nutrition Graph (`mode="nutrition"`)

Refreshes only the nutrition plan without regenerating the fitness plan.

```
analyze_profile ──► generate_nutrition_plan ──► END
```

Triggered when the user requests a nutrition-only refresh from Page 4.

All three graphs are compiled once and cached as thread-safe singletons (double-checked locking behind a single shared `_graph_lock`) to support concurrent Streamlit sessions.

---

### Node Details

#### `profile_analyzer` — Profile Analyzer

Computes all health metrics by calling the MCP `calculator_server`.

- Concurrently calls `calculate_bmi` and `calculate_tdee` via `asyncio.gather`
- Then calls `calculate_macros` with the TDEE result
- Computes ideal weight range inline (BMI 18.5–23.9 band)
- Falls back to local `utils.calc` formulas if MCP is unavailable; logs the error and stores it under `health_metrics["_mcp_error"]`

#### `fitness_planner` — Fitness Planner

Generates a personalized weekly training plan using MCP tools + a ReAct agent loop.

1. Determines training level (`beginner` / `intermediate`) from BMI and weekly frequency; caps `days_per_week` at 6
2. Fetches all exercise MCP tools **once** via `client.get_tools()`; the resulting list is passed to both `call_tool` and `create_agent`, avoiding a redundant stdio round-trip
3. Calls MCP `build_weekly_workout` → weekly split framework (days, muscle groups, session types)
4. Validates MCP response (raises `RuntimeError` on failure)
5. Runs a `create_agent` ReAct loop backed by the exercise MCP tools; the `ChatAnthropic` instance is **process-level cached** (`@lru_cache`) to avoid recreating an HTTP client on every call
6. Agent autonomously calls `search_exercises_by_muscle` for each key muscle group
7. Returns structured JSON: `split_type`, `weekly_summary`, `schedule` (keyed by weekday), `progression_tips`

**MCP tools used:** `build_weekly_workout`, `search_exercises_by_muscle`

#### `nutrition_planner` — Nutrition Planner

Generates a personalized daily meal plan using MCP tools + a ReAct agent loop.

1. Reads pre-computed macro targets from `health_metrics` (falls back to safe defaults)
2. Fetches all nutrition + calculator MCP tools **once** via `client.get_tools()`; the list is reused for both `call_tool` and `create_agent`
3. Calls MCP `suggest_meal_plan` → four-meal calorie/macro framework; validates response
4. Runs a `create_agent` ReAct loop; `ChatAnthropic` instance is **process-level cached** (`@lru_cache`)
5. Agent calls `search_food_nutrition` for 2–3 key foods to retrieve real nutritional data
6. Returns structured JSON: `daily_calories`, `daily_macros`, `meals` (breakfast/lunch/dinner/snack), `supplements`, `diet_tips`

**MCP tools used:** `suggest_meal_plan`, `search_food_nutrition`, `calculate_meal_macros`, `calculate_macros`

#### `progress_evaluator` — Progress Evaluator

Pure LLM evaluation of historical body records; no MCP tools involved.

1. Guards against empty `body_records` — returns an "insufficient data" response immediately
2. Injects user context + full record history into a structured prompt
3. Calls the LLM (process-level `@lru_cache` instance) with `PROGRESS_EVAL_SYSTEM_PROMPT` as system message
4. Parses JSON response; on failure logs the error and returns a safe fallback dict
5. Serialises the evaluation to a JSON string and stores it under `state["summary"]`

**LLM output schema:** `assessment`, `trend` (positive/negative/stable), `trend_detail`, `adjustments[]`, `motivation`

---

### MCP Servers

Each server runs as a separate `stdio` subprocess managed by `MultiServerMCPClient`.
Servers are only started for the subset of tools a given node requires, minimising
resource usage.

#### `calculator_server` — Body Metrics Calculator

Delegates all maths to `utils.calc` so formulas are shared with the `_fallback_calculate`
path in `profile_analyzer`.

| Tool | Inputs | Returns |
|---|---|---|
| `calculate_bmi` | `weight_kg`, `height_cm` | `bmi`, `bmi_category` |
| `calculate_tdee` | `weight_kg`, `height_cm`, `age`, `gender`, `activity_level` | `bmr`, `tdee`, `lose_fat_calories`, `gain_muscle_calories` |
| `calculate_body_fat` | `weight_kg`, `height_cm`, `age`, `gender`, `waist_cm`, `neck_cm`, `hip_cm?` | `body_fat_pct`, `fat_mass_kg`, `lean_mass_kg` |
| `calculate_macros` | `tdee`, `goal`, `weight_kg` | `target_calories`, `protein_g`, `carbs_g`, `fat_g` |

`calculate_body_fat` uses the **U.S. Navy circumference formula**. Input validation
guards against non-positive log arguments and unsupported gender values.

#### `exercise_server` — Exercise Library

Ships with a built-in database of 18 exercises across 8 muscle groups.  The database
is designed to be swapped for a real API (e.g., ExerciseDB) without changing any
agent-node code.

| Tool | Inputs | Returns |
|---|---|---|
| `search_exercises_by_muscle` | `muscle_group`, `level?` | List of matching exercise dicts |
| `get_exercise_detail` | `exercise_id` | Single exercise dict, or `{"error": ...}` |
| `build_weekly_workout` | `goal`, `days_per_week`, `level?` | Split framework with pre-selected exercises per day |


#### `nutrition_server` — Nutrition Database

Fetches real food data from the **Open Food Facts** public API (no API key required).
Falls back to a built-in dict of 14 common foods on network failure or empty results.

| Tool | Inputs | Returns |
|---|---|---|
| `search_food_nutrition` *(async)* | `food_name`, `limit=5` | List of foods with per-100g macros (calories, protein, carbs, fat, fiber) |
| `calculate_meal_macros` | `foods: list[dict]` | `{"total": {...}, "breakdown": [...]}` scaled by `amount_g` |
| `suggest_meal_plan` | `daily_calories`, `protein_g`, `carbs_g`, `fat_g`, `goal` | Four-meal framework with calorie/macro targets and food suggestions |


---

### Async ↔ Sync Bridge

LangGraph nodes and Streamlit callbacks are synchronous. `run_async(coro)` in `mcp_client.py` executes any async coroutine safely by spawning a dedicated thread with its own `asyncio.run()` event loop, fully isolated from Streamlit's outer event loop.

---

## Database

A local **SQLite** file (`database/fitness.db`) managed by **SQLAlchemy ORM**.
All timestamps are stored as naive UTC datetimes (`_utcnow()`).

### Schema

```
UserProfile (user_profiles)
├── BodyRecord     (body_records)    ← one-to-many, cascade delete
├── FitnessPlan    (fitness_plans)   ← one-to-many, cascade delete
├── NutritionPlan  (nutrition_plans) ← one-to-many, cascade delete
└── FoodLog        (food_logs)       ← one-to-many, cascade delete
```

#### `UserProfile`

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | Auto-increment |
| `name` | String | Required |
| `age` | Integer | |
| `gender` | String | `male` / `female` / `other` |
| `height_cm` | Float | |
| `weight_kg` | Float | Current weight |
| `activity_level` | String | `sedentary` / `light` / `moderate` / `active` / `very_active` |
| `goal` | String | `lose_fat` / `gain_muscle` / `maintain` / `endurance` |
| `days_per_week` | Integer | Training days per week (1–6) |
| `health_notes` | Text | Dietary restrictions, injuries, etc. |
| `created_at` / `updated_at` | DateTime | Auto-managed UTC |

#### `BodyRecord`

Periodic body measurements: `weight_kg`, `body_fat_pct`, `muscle_mass_kg`,
`waist_cm`, `hip_cm`, `chest_cm`, `bmi`, `notes`.

#### `FitnessPlan` / `NutritionPlan`

Store the full AI-generated plan as a JSON column (`plan_data` / `meal_plan`).
A `Boolean` `is_active` flag ensures **at most one active plan per user** —
`save_fitness_plan` / `save_nutrition_plan` set all prior rows to `False` before
inserting the new one.

#### `FoodLog`

Individual meal entries: `meal_type` (breakfast/lunch/dinner/snack), `food_name`,
`amount_g`, `calories`, `protein_g`, `carbs_g`, `fat_g`.

### Session Management

Two `@contextmanager` helpers are provided, both always close the session on exit:

- `get_write_session()` — commits on clean exit, rolls back on any exception. Used by all write operations (`upsert_profile`, `add_body_record`, `save_fitness_plan`, etc.).
- `get_read_session()` — no commit, close only. Used by all read-only queries to avoid accidental writes.

All CRUD helpers use one of these internally; callers never manage sessions directly.

### Single-user Design

`upsert_profile` / `get_profile` treat the DB as single-user (always operates on
the first `UserProfile` row).  All other tables carry a `user_id` FK so the schema
can support multiple users without a migration.

---

## Application Entry Point

`app.py` is the Streamlit root page.  On startup it:

1. Calls `load_dotenv()` to read `.env` before any other module runs
2. Calls `init_db()` to create all SQLAlchemy tables if they do not yet exist
3. Sets the global `st.set_page_config` (title, icon, wide layout, sidebar expanded)
4. Renders a two-row feature overview — four `st.info` cards (Profile / Body Tracking / Fitness Plan / Nutrition Plan) and three `st.success` cards (Food Log / Progress Report / AI Chat)
5. Shows a `st.warning` banner if `ANTHROPIC_API_KEY` is not set, so users know why AI features are unavailable before navigating into a specific page

Streamlit automatically discovers the numbered files in `pages/` and adds them to the sidebar.

---

## Utilities

### `utils/config.py` — Configuration

Reads all tuneable constants from environment variables at import time.  Any module that needs a model name, timeout, or temperature imports from here rather than reading `os.environ` directly.

| Constant | Env Variable | Default | Description |
|---|---|---|---|
| `ANTHROPIC_MODEL` | `ANTHROPIC_MODEL` | `claude-haiku-4-5` | Chat model used by all agents and the AI chat page |
| `LLM_TIMEOUT` | `LLM_TIMEOUT` | `90` | Per-call timeout in seconds |
| `LLM_TEMPERATURE_PLAN` | `LLM_TEMPERATURE_PLAN` | `0.3` | Temperature for plan-generation agents (fitness / nutrition) |
| `LLM_TEMPERATURE_EVAL` | `LLM_TEMPERATURE_EVAL` | `0.4` | Temperature for the progress-evaluation agent |
| `LLM_TEMPERATURE_CHAT` | `LLM_TEMPERATURE_CHAT` | `0.7` | Temperature for the free-form chat page |

---

### `utils/calc.py` — Metabolic Calculations

Pure-Python formula library shared by `mcp_servers/calculator_server.py` (MCP tool layer) and `agents/nodes/profile_analyzer.py` (local fallback), so formula logic stays consistent across both paths.

| Function | Description |
|---|---|
| `calc_bmi(weight_kg, height_cm)` | Returns `(bmi, category)` using Asian cut-offs: Normal < 24, Overweight < 28 |
| `calc_bmr(weight_kg, height_cm, age, gender)` | BMR via Mifflin-St Jeor; `gender` must be `"male"` or `"female"` |
| `calc_tdee(bmr, activity_level)` | Applies `ACTIVITY_MULTIPLIERS`; defaults to `1.55` (moderate) for unknown levels |
| `calc_macros(tdee, goal, weight_kg)` | Returns `target_calories`, `protein_g`, `carbs_g`, `fat_g` for the given goal |

Macro strategy in `calc_macros`:

| Goal | Calorie adjustment | Protein target |
|---|---|---|
| `lose_fat` | TDEE − 500 kcal | 2.2 g/kg |
| `gain_muscle` | TDEE + 300 kcal | 2.0 g/kg |
| `endurance` | TDEE | 1.6 g/kg |
| `maintain` | TDEE | 1.8 g/kg |

Fat is fixed at 25 % of target calories; carbs absorb the remainder (clamped to ≥ 0).

---

### `utils/charts.py` — Plotly Chart Factories

Reusable `go.Figure` factories; every function returns a figure ready for `st.plotly_chart()`.  Empty-data guards return an annotated blank figure rather than raising.

| Function | Used on | Description |
|---|---|---|
| `plot_weight_trend(records)` | Pages 2, 6 | Line chart of weight over time |
| `plot_body_composition(records)` | Pages 2, 6 | Dual-axis: weight (primary Y) + body fat % (secondary Y); drops rows with no body fat data |
| `plot_nutrition_macros(protein_g, carbs_g, fat_g)` | Page 4 | Donut pie chart of macro calorie share (×4 / ×4 / ×9 conversion applied) |
| `plot_daily_food_log(food_logs, target_calories)` | Page 5 | Bar chart of calories by meal; adds a dashed target-calorie reference line when `target_calories > 0` |
| `plot_progress_radar(metrics)` | (not yet integrated) | Radar chart of five composite scores (0–100): weight management, nutrition balance, training consistency, sleep quality, overall status |

---

### `utils/json_utils.py` — LLM JSON Extraction

Single function `extract_json(text) -> dict | list` used by every plan-generating agent node to pull structured data from raw LLM output.

Handles three formats in order:
1. **Fenced code block** — ` ```json … ``` ` or ` ``` … ``` `
2. **Leading prose** — scans forward to the first `{` or `[` and discards the prefix
3. **Clean JSON string** — passed directly to `json.loads`

Raises `ValueError` (chained from `JSONDecodeError`) on failure, including up to 300 characters of the raw content as debug context.

---

### `utils/prompts.py` — System Prompt Templates

Four string constants injected as `SystemMessage` at the start of every LLM call:

| Constant | Used by | Persona |
|---|---|---|
| `FITNESS_PLAN_SYSTEM_PROMPT` | `fitness_planner` node | NSCA-CPT certified trainer; enforces tool use; requires JSON output |
| `NUTRITION_PLAN_SYSTEM_PROMPT` | `nutrition_planner` node | Registered Dietitian (RD); enforces `search_food_nutrition` call before answering |
| `PROGRESS_EVAL_SYSTEM_PROMPT` | `progress_evaluator` node | Sports-nutrition consultant; data-driven, positive tone; requires JSON output |
| `CHAT_SYSTEM_PROMPT` | AI Chat page (page 7) | Friendly assistant; user profile appended at runtime; redirects off-topic questions |

The fitness and nutrition prompts enumerate all available MCP tool names and their parameters directly in the system message so the LLM knows exactly which tools to call and with what arguments.

---

## Getting Started

### Prerequisites

- Python 3.13+
- An Anthropic API key

### Installation

```bash
# 1. Clone the repo and enter the project directory
git clone <repo-url>
cd fitness-planner

# 2. Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. Create a virtual environment and sync dependencies
uv sync

# 4. Set environment variables
cp .env.example .env   # then fill in ANTHROPIC_API_KEY
```

### Running

```bash
# Recommended — handles env checks, dependency sync, and startup automatically
bash run.sh

# Or manually
uv run streamlit run app.py
```

### Configuration

All tuneable values live in `utils/config.py` and are read from environment variables — see the [Utilities — config.py](#utilsconfigpy--configuration) section for the full constant table.

---

