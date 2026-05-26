# AI App Compiler

A reliability-focused, compiler-inspired system for transforming **natural language product requirements into validated, execution-aware software configurations**.

Built as an **AI Engineering assessment project**, this system explores a simple question:

> How can software generation be made more reliable than a single LLM prompt?

Instead of relying on unconstrained generation, the system treats software generation as a **compiler problem**:

```text
Natural Language
        ↓
Intent Extraction
        ↓
System Design
        ↓
Schema Generation
        ↓
Validation
        ↓
Repair
        ↓
Execution Simulation
```

The objective is not merely generating outputs, but ensuring outputs are:

```text
Structured
Consistent
Repairable
Execution-Aware
```

---

# Why This Exists

Most AI software generators rely on:

```text
Single Prompt
        ↓
Uncontrolled Output
```

This introduces predictable failure modes:

- invalid JSON
- hallucinated fields
- missing requirements
- inconsistent schemas
- non-executable outputs

This project intentionally takes a different approach:

```text
Natural Language
        ↓
Intermediate Representations
        ↓
Validation
        ↓
Targeted Repair
        ↓
Execution Simulation
```

The system prioritizes:

```text
Reliability > Raw Generation Speed
Control > Creativity
Consistency > Maximum Recall
```

---

# Architecture

```text
┌─────────────────────────────┐
│ Natural Language Input      │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 1: Intent Extraction  │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 2: System Design      │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 3: Schema Generation  │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 4: Validation Engine  │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 5: Repair Engine      │
└──────────────┬──────────────┘
               ↓
┌─────────────────────────────┐
│ Stage 6: Execution Simulator│
└─────────────────────────────┘
```

---

# Why a Multi-Stage Pipeline?

The assessment explicitly discouraged:

```text
Single Prompt → Final Output
```

A single LLM call creates:

```text
High Variance
Low Reliability
Poor Debuggability
```

Instead, generation is decomposed into **deterministic intermediate stages**.

Each stage has:

- a single responsibility
- typed contracts
- validation boundaries
- observable outputs

Benefits:

- predictable behavior
- targeted failure recovery
- easier debugging
- better reliability

---

# Pipeline Stages

## Stage 1 — Intent Extraction

Converts natural language into a structured intermediate representation.

Example input:

```text
"Build a CRM with login, contacts,
dashboard, role-based access and payments"
```

Produces:

- app type
- features
- constraints
- tech assumptions
- confidence score

### Design Choice

This stage is intentionally deterministic.

The system prefers:

```text
Fail Early
```

instead of hallucinating downstream architecture.

Vague or contradictory prompts surface failures immediately.

---

## Stage 2 — System Design

Transforms structured intent into architecture.

Generates:

- entities
- user roles
- permissions
- pages
- navigation flow
- business flows

This stage acts as the planning layer of the system.

---

## Stage 3 — Schema Generation

Generates executable software contracts.

### UI Schema

Defines:

- pages
- routes
- components

### API Schema

Defines:

- endpoints
- request fields
- response fields

### Database Schema

Defines:

- tables
- fields
- relationships

### Auth Rules

Defines:

- permissions
- role access

---

## Stage 4 — Validation Engine

Cross-layer consistency checking.

Checks include:

### UI ↔ API

Ensures UI interactions map to APIs.

### API ↔ Database

Ensures fields exist in database schema.

### Auth ↔ Pages

Ensures permissions match route access.

### Structural Validation

Detects:

- missing keys
- malformed outputs
- empty structures
- broken contracts

### Why Validation Exists

Generation without validation is unreliable.

This layer introduces:

```text
Trust Boundaries
```

between stages.

---

## Stage 5 — Repair Engine

Instead of retrying the full pipeline, the system performs:

```text
Targeted Repair
```

Example:

```text
Broken auth rule
        ↓
Patch auth only
        ↓
Revalidate
```

### Why Repair Instead of Retry?

Blind retries are:

```text
Expensive
Non-deterministic
Hard to Debug
```

Repair improves:

- reproducibility
- reliability
- observability

---

## Stage 6 — Execution Simulation

Outputs are tested for **runtime feasibility**.

Supported scenarios:

### Login Flow

```text
authenticate
→ generate token
→ role access
```

### Dashboard Access

```text
authorized vs unauthorized access
```

### CRUD Operations

```text
create
read
update
delete
```

### Protected Routes

```text
role-based access checks
```

### Why Simulation?

The goal is not merely:

```text
Valid JSON
```

but:

```text
Execution-Aware Outputs
```

---

# Frontend

A lightweight dashboard UI was built for interacting with the pipeline.

Capabilities:

- enter product requirements
- execute all stages
- inspect generated outputs
- view validation results
- inspect repairs
- review execution simulations

---

# Evaluation Framework

The system was evaluated using:

### 10 Normal Product Prompts

Examples:

- CRM platform
- learning platform
- marketplace
- analytics dashboard
- inventory system

### 10 Edge Cases

Including:

- vague prompts
- conflicting requirements
- incomplete requests
- impossible requirements
- payment ambiguity
- missing authentication
- security-sensitive systems

Evaluation scripts live in:

```text
evaluation/
```

---

# Evaluation Results

| Metric | Result |
|--------|--------|
| Total Prompts | 20 |
| Successful Runs | 15 |
| Failed Runs | 5 |
| Success Rate | 75% |
| Average Latency | 99.1s |
| Validation Pass Rate | 75% |
| Simulation Pass Rate | 75% |

### Failure Analysis

Most failures occurred during:

```text
Intent Extraction
```

Primary causes:

- vague requirements
- contradictory instructions
- underspecified prompts

This behavior is intentional.

The system prioritizes:

```text
Fail Early
```

instead of generating unreliable downstream outputs.

---

# Engineering Tradeoffs

## Why Local Ollama?

This project intentionally uses:

```text
Local Inference
```

instead of cloud APIs.

### Advantages

- zero API cost
- reproducibility
- offline execution
- full control

### Tradeoffs

- higher latency
- weaker reasoning on ambiguous prompts
- CPU bottlenecks

This reflects a conscious engineering tradeoff:

```text
Cost + Control
>
Maximum Capability
```

---

# Tech Stack

### Backend

- FastAPI
- Python
- Pydantic

### LLM Runtime

- Ollama
- TinyLlama
- Llama 3.1 8B

### Frontend

- HTML
- CSS
- Vanilla JavaScript

---

# Project Structure

```text
ai-app-compiler/
│
├── api/
├── pipeline/
├── schemas/
├── templates/
├── static/
├── evaluation/
│   └── README.md
├── outputs/
└── README.md
```

---

# Run Locally

### Install dependencies

```bash
pip install fastapi uvicorn pydantic requests jinja2 python-multipart
```

### Pull models

```bash
ollama pull tinyllama
ollama pull llama3.1:8b
```

### Start Ollama

```bash
ollama serve
```

### Start application

```bash
uvicorn api.main:app --reload
```

Open:

```text
http://localhost:8000
```

---

# Limitations

Current limitations:

- CPU-only inference latency
- weaker handling of vague prompts
- no clarification loop
- simulated execution instead of full runtime generation

---

# Future Improvements

Potential next steps:

- clarification agent for ambiguous prompts
- stronger local models
- semantic repair
- deployable application generation
- hosted inference

---

# Key Takeaway

This project treats software generation as a:

```text
Systems Engineering Problem
```

rather than a prompting problem.

The emphasis is on:

```text
Reliability
Validation
Repairability
Execution Awareness
```

under constrained compute and zero-cost inference.

## Author

**Nisha Kumari**

AI Engineering Assessment Project