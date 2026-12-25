# SYNQORA

An AI-powered Natural Language to SQL Analytics Assistant for pulp and paper manufacturing analytics.

Synqora allows users to ask business questions in natural language and receive validated SQL queries, database results, and interactive visualizations.

## Technology Stack

- **Python** – Core programming language
- **FastAPI** – Backend API and application orchestration
- **PostgreSQL** – Production analytics database
- **SQLAlchemy & psycopg** – Database connectivity and query execution
- **Ollama** – Local LLM runtime
- **Qwen2.5-Coder:7b** – Natural language to SQL generation
- **SQLGlot** – SQL parsing, validation, and sanitization
- **PyYAML** – Semantic configuration management
- **Chart.js** – Interactive visualizations
- **HTML5, CSS3, JavaScript** – Frontend interface

## Project Architecture

The application follows this workflow:

1. User enters a natural language question.
2. FastAPI receives the question.
3. Question validation checks the input.
4. Semantic Layer loads metrics, dimensions, schema, and business rules.
5. Semantic validation checks the configuration.
6. Ollama generates PostgreSQL SQL.
7. SQLGlot validates and sanitizes the generated SQL.
8. PostgreSQL executes the validated query.
9. Results are returned to the frontend for display.

## Database Schema

The production analytics database contains three main tables:

### regions
- region_id
- region_name

### plants
- plant_id
- plant_name
- region_id
- location

### production
- production_id
- plant_id
- product_type
- quantity_tons
- produced_at

### Relationships

- plants.region_id references regions.region_id
- production.plant_id references plants.plant_id

## Semantic Layer – M2

The Semantic Layer provides business-level context to the SQL generation pipeline.

Configuration files are maintained in the `semantic/` directory.

### 1. metrics.yaml

Defines business metrics:

- Total production tons
- Average production tons
- Number of production records

### 2. dimensions.yaml

Defines analytical dimensions:

- Region
- Plant
- Product type
- Production date

Supports day, month, and year date granularities.

### 3. schema.yaml

Defines:

- Database tables and columns
- Primary keys
- Foreign keys
- Table relationships
- Business rules

### 4. semantic_loader.py

Loads the YAML configuration files and combines them into a semantic configuration.

### 5. semantic_validator.py

Validates:

- Configuration structure
- Metrics and their table references
- Dimension and column references
- Primary keys
- Foreign keys
- Join paths
- Schema relationships

Invalid semantic configurations are prevented from reaching SQL generation.

## SQL Generation and Validation – M3

The AI Engine uses Ollama with Qwen2.5-Coder:7b to generate PostgreSQL queries.

SQLGlot validates generated queries before execution.

The validation pipeline includes:

- Single-statement enforcement
- SELECT-only query enforcement
- Table restrictions
- Write and DDL operation rejection
- LIMIT enforcement and sanitization

Database execution additionally uses read-only transactions and a statement timeout.

## Installation and Setup

### 1. Install dependencies

```powershell
py -m pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root.

Configure:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=synqora_db
DB_USER=postgres
DB_PASSWORD=your_password_here
```

Never commit your actual `.env` file to GitHub.

### 3. Install the Ollama model

```powershell
ollama pull qwen2.5-coder:7b
```

### 4. Start the application

```powershell
py -m uvicorn app.main:app --reload
```

## Application URLs

- Home: http://127.0.0.1:8000/
- Ask Workspace: http://127.0.0.1:8000/ask.html
- How It Works: http://127.0.0.1:8000/how-it-works.html
- Swagger API Documentation: http://127.0.0.1:8000/docs

## API Endpoint

### POST /ask

Example request:

```json
{
  "question": "Which region produced the most paper?"
}
```

The response can include:

- success
- status
- generated_sql
- validation_message
- row_count
- columns
- data

## Testing

Run the regression test suite:

```powershell
py -m pytest .\tests\test_semantic.py .\tests\test_integration.py .\test_sql_validator.py .\test_sql_generation.py .\test_database_executor.py -v
```

Latest verified result:

**30 tests passed.**

Additional database verification confirmed:

- All 11 production analytics columns match the semantic schema.
- Both declared production analytics foreign-key relationships exist in PostgreSQL.

## Project Modules

| Module | Responsibility |
|---|---|
| M1 | Database and query execution |
| M2 | Semantic Layer and configuration validation |
| M3 | AI SQL generation and backend integration |

## Project Goal

Synqora aims to simplify manufacturing analytics by allowing users to retrieve meaningful production insights using natural language instead of manually writing SQL queries.
