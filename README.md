# QuerySphere

An AI-powered Natural Language to SQL Analytics Assist## M3 – AI SQL Generation and Validation



\### Technology Stack

\- Python

\- Ollama

\- Qwen2.5-Coder 7B

\- FastAPI

\- SQLGlot



\### Features

\- Natural Language to SQL generation.

\- Database schema-aware prompting.

\- SQL validation using SQLGlot.

\- FastAPI `/ask` endpoint.

\- Swagger API testing.



\### Setup



Install dependencies:



```bash

py -m pip install -r requirements.txt

```



Make sure Ollama is installed and Qwen2.5-Coder 7B is downloaded:



```bash

ollama pull qwen2.5-coder:7b

```



Start the backend:



```bash

py -m uvicorn app.main:app --reload

```



Open Swagger:



```text

http://127.0.0.1:8000/docs

```



\### API Endpoint



\*\*POST /ask\*\*



Request:



```json

{

&#x20; "question": "Show top 5 customers by revenue"

}

```



Response includes:

\- Generated SQL

\- SQL validation status

\- Validation message



\### Current Development Status



\- SQL generation: Completed

\- SQL validation: Completed

\- FastAPI integration: Completed

\- PostgreSQL execution: Pending

\- Semantic layer integration: Pending

\- Frontend integration: Pendingant with a Semantic Layer.

