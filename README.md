# SYNQORA

An AI-powered Natural Language to SQL Analytics Assistant for pulp and paper manufacturing analytics.

## Technology Stack

- **Python**
- **FastAPI** — Web server and `/ask` orchestration API
- **PostgreSQL** — Live analytics database (`regions`, `plants`, `production`)
- **SQLAlchemy** & **psycopg** — Database connection and query execution
- **Ollama** — Local LLM runtime
- **qwen2.5-coder:7b** — Natural language to PostgreSQL SQL generation
- **SQLGlot** — AST-based SQL validation and sanitization
- **Chart.js** — Interactive query visualizations
- **HTML5 / CSS3 / JavaScript** — Frontend web interface

## Setup

Install dependencies:

```bash
py -m pip install -r requirements.txt
```

Make sure PostgreSQL is running with your `.env` configured (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`), and that Ollama has `qwen2.5-coder:7b` installed:

```bash
ollama pull qwen2.5-coder:7b
```

Start the application:

```bash
py -m uvicorn app.main:app --reload
```

Open in your browser:

- Home: `http://127.0.0.1:8000/`
- Ask Workspace: `http://127.0.0.1:8000/ask.html`
- How It Works: `http://127.0.0.1:8000/how-it-works.html`
- Swagger API Docs: `http://127.0.0.1:8000/docs`

## API Endpoint

### `POST /ask`

Request:

```json
{
  "question": "Which region produced the most paper?"
}
```

Response includes:

- `generated_sql`
- `is_valid`
- `status` (`success` or `rejected`)
- `validation_message`
- `row_count`, `columns`, and `data` (on successful execution)
