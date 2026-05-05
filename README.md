# Recipe Extractor & Meal Planner

This project implements the assignment brief as a full-stack FastAPI application with:
- Recipe URL scraping via BeautifulSoup
- Structured extraction and enrichment via LangChain prompt templates
- Persistent recipe history
- A tabbed frontend with a reusable details modal
- An optional meal planner that combines shopping lists from 3 to 5 saved recipes

## Stack
- Backend: FastAPI
- Database: PostgreSQL (primary target) with SQLite fallback for local smoke testing
- Frontend: Vanilla HTML, CSS, and JavaScript
- LLM: Gemini through LangChain, with `USE_FAKE_LLM=true` fallback for local demo mode
- Scraping: BeautifulSoup + `requests`

## Features
### Tab 1: Extract Recipe
- Accepts a recipe blog URL
- Scrapes the page content and recipe JSON-LD
- Extracts structured recipe data
- Generates nutrition estimates
- Generates substitutions
- Groups a shopping list by category
- Suggests related recipes
- Saves the result to the database

### Tab 2: Saved Recipes
- Lists previously processed recipes
- Opens full recipe details in a modal
- Supports selecting 3 to 5 unique recipes for an optional meal planner

### Optional Meal Planner
- Generates a combined shopping list across selected saved recipes
- Returns a short planning summary

## Project Structure
```text
app/
  main.py
  config.py
  database.py
  models.py
  schemas.py
  prompts.py
  services/
    heuristics.py
    llm.py
    meal_planner.py
    scraper.py
  static/
    index.html
    styles.css
    app.js
prompts/
sample_data/
screenshots/
PROJECT_PROGRESS.md
```

## Setup
1. Create and activate a virtual environment:
```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

2. Create an environment file:
```bash
cp .env.example .env
```

3. Start PostgreSQL with Docker:
```bash
docker compose up -d
```

4. Start the app:
```bash
uvicorn app.main:app --reload
```

5. Open the UI:
- [http://127.0.0.1:8000](http://127.0.0.1:8000)

## SQLite Fallback For Local Smoke Tests
If Docker is unavailable locally, you can still verify the app with:

```bash
export DATABASE_URL=sqlite:///./recipe_extractor.db
export USE_FAKE_LLM=true
uvicorn app.main:app --reload
```

This fallback is for portability and local testing only. The assignment-target configuration remains PostgreSQL.

## Gemini / LangChain Setup
For real LLM extraction instead of fallback mode:

```bash
export GOOGLE_API_KEY=your_key_here
export USE_FAKE_LLM=false
export LLM_MODEL=gemini-1.5-flash
```

## API Endpoints
- `GET /health`
- `POST /api/recipes/extract`
- `GET /api/recipes`
- `GET /api/recipes/{recipe_id}`
- `POST /api/meal-plans`

### Example Request
```bash
curl -X POST http://127.0.0.1:8000/api/recipes/extract \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.allrecipes.com/recipe/23891/grilled-cheese-sandwich/",
    "force_refresh": true
  }'
```

## Prompt Templates
Prompt templates are stored in:
- [prompts/recipe_extraction.txt](/Users/tushar/Documents/New%20project%205/prompts/recipe_extraction.txt)
- [prompts/nutrition_estimation.txt](/Users/tushar/Documents/New%20project%205/prompts/nutrition_estimation.txt)
- [prompts/substitution_generation.txt](/Users/tushar/Documents/New%20project%205/prompts/substitution_generation.txt)
- [prompts/meal_planner.txt](/Users/tushar/Documents/New%20project%205/prompts/meal_planner.txt)

## Sample Data
- Tested URLs are listed in `sample_data/tested_urls.txt`
- Sample API outputs are stored in `sample_data/*.json`

## Screenshots
Store submission screenshots in:
- `screenshots/extract-tab.png`
- `screenshots/history-tab.png`
- `screenshots/details-modal.png`

## Notes
- The scraper prefers recipe JSON-LD when available because it is typically more reliable than raw paragraph parsing.
- The fake LLM mode exists to keep the project runnable without paid or configured API access.
- The code normalizes recipe shapes before persistence so different sites do not break the database schema.
