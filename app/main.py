from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base, engine, get_db
from app.models import RecipeRecord
from app.schemas import (
    MealPlanRequest,
    MealPlanResponse,
    RecipeExtractRequest,
    RecipeHistoryItem,
    RecipeResponse,
)
from app.services.llm import RecipeLLMService
from app.services.meal_planner import MealPlannerService
from app.services.scraper import scrape_recipe_page


settings = get_settings()
app = FastAPI(title=settings.app_name)
llm_service = RecipeLLMService()
meal_planner_service = MealPlannerService()
static_dir = Path(__file__).resolve().parent / "static"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


def serialize_recipe(record: RecipeRecord) -> RecipeResponse:
    return RecipeResponse.model_validate(record, from_attributes=True)


@app.post("/api/recipes/extract", response_model=RecipeResponse)
def extract_recipe(payload: RecipeExtractRequest, db: Session = Depends(get_db)) -> RecipeResponse:
    existing = db.scalar(select(RecipeRecord).where(RecipeRecord.url == str(payload.url)))
    if existing and not payload.force_refresh:
        return serialize_recipe(existing)

    try:
        scraped_page = scrape_recipe_page(str(payload.url))
        recipe = llm_service.extract_recipe(scraped_page)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch URL: {exc}") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f"Unexpected extraction error: {exc}") from exc

    record = existing or RecipeRecord(url=str(payload.url), title=recipe["title"])
    record.url = str(payload.url)
    record.title = recipe["title"]
    record.cuisine = recipe.get("cuisine")
    record.prep_time = recipe.get("prep_time")
    record.cook_time = recipe.get("cook_time")
    record.total_time = recipe.get("total_time")
    record.servings = recipe.get("servings")
    record.difficulty = recipe.get("difficulty")
    record.ingredients = recipe.get("ingredients", [])
    record.instructions = recipe.get("instructions", [])
    record.nutrition_estimate = recipe.get("nutrition_estimate", {})
    record.substitutions = recipe.get("substitutions", [])
    record.shopping_list = recipe.get("shopping_list", {})
    record.related_recipes = recipe.get("related_recipes", [])
    record.page_title = scraped_page.page_title
    record.raw_scraped_content = scraped_page.to_dict()
    record.extracted_at = datetime.now(timezone.utc)

    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}") from exc

    return serialize_recipe(record)


@app.get("/api/recipes", response_model=list[RecipeHistoryItem])
def list_recipes(db: Session = Depends(get_db)) -> list[RecipeHistoryItem]:
    records = db.scalars(select(RecipeRecord).order_by(RecipeRecord.extracted_at.desc())).all()
    return [RecipeHistoryItem.model_validate(record, from_attributes=True) for record in records]


@app.get("/api/recipes/{recipe_id}", response_model=RecipeResponse)
def get_recipe(recipe_id: int, db: Session = Depends(get_db)) -> RecipeResponse:
    record = db.get(RecipeRecord, recipe_id)
    if not record:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    return serialize_recipe(record)


@app.post("/api/meal-plans", response_model=MealPlanResponse)
def create_meal_plan(payload: MealPlanRequest, db: Session = Depends(get_db)) -> MealPlanResponse:
    records = db.scalars(
        select(RecipeRecord).where(RecipeRecord.id.in_(payload.recipe_ids)).order_by(RecipeRecord.id.asc())
    ).all()
    if len(records) != len(set(payload.recipe_ids)):
        raise HTTPException(status_code=404, detail="One or more selected recipes were not found.")

    recipes = [
        {
            "id": record.id,
            "title": record.title,
            "shopping_list": record.shopping_list,
            "ingredients": record.ingredients,
            "instructions": record.instructions,
            "nutrition_estimate": record.nutrition_estimate,
        }
        for record in records
    ]

    try:
        plan = meal_planner_service.build_plan(recipes)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return MealPlanResponse(
        recipe_ids=payload.recipe_ids,
        recipe_titles=plan.get("recipe_titles", [record.title for record in records]),
        summary=plan.get("summary", "Meal plan generated successfully."),
        combined_shopping_list=plan.get("combined_shopping_list", {}),
    )
