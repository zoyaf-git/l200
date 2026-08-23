# 🥗 NutriAgent: Production-Grade Multi-Agent Meal Planning Recommendation System

[![Architecture](https://img.shields.io/badge/Architecture-Coordinator%20%26%20Specialist%20Pipeline-blue.svg)](file:///home/admin_/l200/src/agents/coordinator.py)
[![LLM Models](https://img.shields.io/badge/Models-Gemini%202.5%20Pro%20%26%20Flash-orange.svg)](file:///home/admin_/l200/src/models/model_router.py)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2%20Strict-green.svg)](file:///home/admin_/l200/src/schemas/tool_schemas.py)
[![Telemetry](https://img.shields.io/badge/Telemetry-OpenTelemetry%20%2B%20Cloud%20Trace-purple.svg)](file:///home/admin_/l200/src/telemetry/tracing.py)

**NutriAgent** is an enterprise-ready, evidence-based clinical nutrition and meal planning agent system. Designed following the **Google Cloud Agent Development Kit (ADK)** principles, it leverages specialized sub-agents, dynamic model routing (Gemini Flash vs. Pro), OpenTelemetry distributed tracing, Google Cloud DLP de-identification, and persistent vector memory.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    User([User / Clinician]) -->|Natural Language Query| IG[Input Guardrails & DLP Sanitizer]
    IG -->|Sanitized Input| Coord[Coordinator Agent]
    
    subgraph "Dynamic Model Router"
        Coord -->|Fast Routing / Guardrails| Flash[Gemini 2.5 Flash]
        Coord -->|Multi-Constraint Planning| Pro[Gemini 2.5 Pro]
    end

    subgraph "Multi-Agent Specialist Pipeline"
        Coord -->|1. Intake & BMR/TDEE| Assess[Assessment Specialist Agent]
        Coord -->|2. Multi-Day Schedule| Plan[Meal Planning Specialist Agent]
        Coord -->|3. Allergen & Drug Audit| Safety[Safety & Verification Specialist Agent]
    end

    subgraph "Typed Tools with Strict Schemas & Recovery"
        Assess --> T1[calculate_target_macronutrient_ratios]
        Assess --> T2[record_user_dietary_restrictions]
        Plan --> T3[search_nutritional_database_by_diet]
        Plan --> T4[generate_weekly_meal_schedule]
        Plan --> T5[create_grocery_inventory_checklist]
        Safety --> T6[verify_allergen_and_interaction_safety]
    end

    subgraph "High-Stakes Gatekeeper"
        Coord -->|Clinical Diet Override / Purchasing| HITL[request_human_confirmation_for_high_stakes_action]
        HITL -->|Approval Halt| User
    end

    subgraph "Memory & Persistence"
        Coord -->|Persistent History & Compaction| MB[(MemoryBank SQLite / Cloud SQL)]
        Plan -->|Semantic Recipe Search| VS[(Persistent Vector Store)]
        Coord -.->|Non-Blocking Async| BGTask[Background Memory Consolidator]
        BGTask -.->|Async Update| MB
    end

    Safety -->|Self-Evaluation Approved| Output[Structured Meal Plan + Grocery Checklist + Clinical Disclaimer]
```

---

## 📋 Comprehensive Rubric Compliance Checklist

| # | Requirement | Implementation Details & File Link |
|---|---|---|
| **1** | **Clear, human-readable tool descriptions** | Every tool includes descriptive parameter documentation and intent docstrings. See [`src/tools/nutrition_tools.py`](file:///home/admin_/l200/src/tools/nutrition_tools.py#L90-L115). |
| **2** | **Highly specific tool names** | Specific naming: `search_nutritional_database_by_diet`, `calculate_target_macronutrient_ratios`, `generate_weekly_meal_schedule`, `verify_allergen_and_interaction_safety`, `create_grocery_inventory_checklist`. See [`src/tools/`](file:///home/admin_/l200/src/tools/). |
| **3** | **Strict input/output schemas** | Strict Pydantic v2 schemas (`model_config = ConfigDict(strict=True)`), constrained fields, and typed returns. See [`src/schemas/tool_schemas.py`](file:///home/admin_/l200/src/schemas/tool_schemas.py). |
| **4** | **Constitutional system prompt & error recovery** | System prompt sets dietary boundaries, allergen zero-tolerance, and clinical disclaimers. Tool errors return descriptive `recovery_instructions` to LLMs. See [`src/constitution/dietary_constitution.py`](file:///home/admin_/l200/src/constitution/dietary_constitution.py) and [`src/schemas/tool_schemas.py`](file:///home/admin_/l200/src/schemas/tool_schemas.py#L15-L27). |
| **5** | **Context bloat management** | Sliding window over turns, ADK token compaction, and Google Cloud Context Caching configuration markers. See [`src/database/context_manager.py`](file:///home/admin_/l200/src/database/context_manager.py). |
| **6** | **Persistent database & vector search** | SQLite / Cloud SQL persistent storage and semantic vector store indexing recipes by diet framework and allergens. See [`src/database/vector_store.py`](file:///home/admin_/l200/src/database/vector_store.py) and [`src/database/memory_bank.py`](file:///home/admin_/l200/src/database/memory_bank.py). |
| **7** | **Background / async memory consolidation** | Expensive memory consolidation and profile synthesis executed via non-blocking `asyncio.create_task` worker. See [`src/memory_tasks/background_consolidator.py`](file:///home/admin_/l200/src/memory_tasks/background_consolidator.py). |
| **8** | **Proven multi-agent design patterns** | Coordinator Agent pattern delegating to Assessment, Planning, and Safety Specialist sub-agents. See [`src/agents/coordinator.py`](file:///home/admin_/l200/src/agents/coordinator.py). |
| **9** | **Dynamic model routing** | Routes lightweight classification to Flash (`gemini-2.5-flash`) and deep multi-day planning to Pro (`gemini-2.5-pro`). See [`src/models/model_router.py`](file:///home/admin_/l200/src/models/model_router.py). |
| **10** | **Security & self-eval guardrails** | Prompt injection filters, starvation diet blockers (<1,000 kcal), and post-generation self-evaluator. See [`src/guardrails/input_guardrails.py`](file:///home/admin_/l200/src/guardrails/input_guardrails.py) and [`src/guardrails/output_evaluator.py`](file:///home/admin_/l200/src/guardrails/output_evaluator.py). |
| **11** | **Human-in-the-Loop (HITL) stops** | Code stops pause autonomous execution for clinician/user confirmation before committing high-stakes clinical diets or purchases. See [`src/tools/hitl_tools.py`](file:///home/admin_/l200/src/tools/hitl_tools.py). |
| **12** | **Structured logging with rich metadata** | Structured JSON logs using `structlog` capturing trace_id, user_id, span duration, and model used. See [`src/telemetry/logging.py`](file:///home/admin_/l200/src/telemetry/logging.py). |
| **13** | **OpenTelemetry distributed tracing** | OpenTelemetry TracerProvider and `@trace_span` decorators link spans from query to output. See [`src/telemetry/tracing.py`](file:///home/admin_/l200/src/telemetry/tracing.py). |
| **14** | **Active PII / sensitive data scrubbing** | Google Cloud DLP API and regex fallback redact health IDs, emails, SSNs, phone numbers, and payment info prior to logging/storage. See [`src/telemetry/scrubbing.py`](file:///home/admin_/l200/src/telemetry/scrubbing.py). |
| **15** | **Golden dataset testing harness** | Benchmark harness testing across Keto, Mediterranean, Vegan, Renal, and Warfarin test cases. See [`tests/eval_harness.py`](file:///home/admin_/l200/tests/eval_harness.py) and [`tests/golden_dataset.json`](file:///home/admin_/l200/tests/golden_dataset.json). |
| **16** | **Infrastructure as Code (Terraform)** | Complete Terraform manifests provisioning Secret Manager, Service Accounts, Cloud Storage, and DLP templates. See [`terraform/main.tf`](file:///home/admin_/l200/terraform/main.tf). |
| **17** | **Zero hardcoded keys & Secret Manager** | Secrets resolved dynamically via Google Cloud Secret Manager client. See [`src/config.py`](file:///home/admin_/l200/src/config.py#L46-L65). |

---

## 🎮 Interactive Web Playground

NutriAgent includes a full-featured web playground to interactively experiment with diet frameworks, test allergen and medication safety guards, view OpenTelemetry spans, and trigger the golden regression harness.

### Launching the Playground
```bash
python3 playground.py --port 8000
```
Open **`http://localhost:8000`** in your browser.

**Features in Playground:**
- 🥗 **Diet Selection & Biometrics Form**: Test Keto, Mediterranean, DASH, Vegan, Low-FODMAP, and Renal diets with custom age, height, weight, and goals.
- 🚫 **Allergen & Drug Interaction Safeguards**: Declare allergies and prescription medications to observe real-time safety audits and ingredient substitutions.
- 🛒 **Aisle-Categorized Grocery Checklist**: View aggregated shopping checklists calculated dynamically from daily schedules.
- 🚨 **Human-in-the-Loop (HITL) Gatekeeper Modal**: Interactive code stop dialog for high-stakes clinical diets.
- 🧪 **1-Click Golden Dataset Regression Runner**: View live metric benchmarks across golden test cases.

---

## ⚡ Quickstart Execution

### 1. Installation
```bash
# Clone and enter directory
cd /home/admin_/l200

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Setup
```bash
cp .env.example .env
# Optional: Edit .env to supply your GCP_PROJECT_ID or GEMINI_API_KEY
```

### 3. Generate a Personalized Meal Plan via CLI
```bash
# 3-Day Ketogenic Meal Plan (Allergy-Free)
python3 -m src.main --diet ketogenic --allergens peanuts tree_nuts --days 3 --auto-approve

# 5-Day Heart-Healthy Mediterranean Plan
python3 -m src.main --diet mediterranean --days 5 --auto-approve

# Clinical Renal Diet Plan with HITL Confirmation
python3 -m src.main --diet renal --medications spironolactone --days 3
```

---

## 🧪 Golden Dataset Regression Evaluation

To run the static regression benchmark across the golden dataset:
```bash
python3 -m tests.eval_harness
```

To run all unit tests:
```bash
pytest tests/ -v
```

---

## ☁️ Infrastructure Provisioning (Terraform)

Deploy all necessary Google Cloud Platform resources with Terraform:
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```
