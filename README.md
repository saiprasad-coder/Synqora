# QuerySphere — Natural Language to SQL Website

A multi-page web app: type a plain-English question → local LLM writes SQL → SQLite runs it → results table + bar chart.

## Stack
**Backend:** FastAPI + Uvicorn · **DB:** SQLite · **LLM:** Ollama (`qwen2.5-coder:14b`) · **Frontend:** HTML / CSS / JS · **Charts:** Chart.js

---

## 5 Steps to Run

1. **Install Ollama** – download from <https://ollama.com>, then pull the model:
   ```powershell
   ollama pull qwen2.5-coder:14b
   ollama serve
   ```

2. **Create a virtual environment and install dependencies:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   # source .venv/bin/activate   # macOS / Linux
   pip install -r requirements.txt
   ```

3. **Create the database** (only needed once):
   ```powershell
   python make_db.py
   ```

4. **Start the server:**
   ```powershell
   uvicorn main:app --reload
   ```

5. **Open your browser** at <http://127.0.0.1:8000>

---

## Pages
| URL | Description |
|---|---|
| `/` | Home — hero + feature cards |
| `/ask.html` | Ask — NL question → SQL → table + chart |
| `/how-it-works.html` | 4-step flow + tools list |

---

## Example Questions
- What was the total pulp production in Q2 for the Southern region?
- Which region produced the most paper in Q3?
- Show total tons by product for the Northern region.
