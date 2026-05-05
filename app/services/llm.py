from __future__ import annotations

import html
import json
import re
from typing import Any

from app.config import get_settings
from app.prompts import load_prompt
from app.services.heuristics import (
    build_shopping_list,
    fake_nutrition,
    fake_related_recipes,
    fake_substitutions,
    infer_difficulty,
    json_dumps,
    normalize_instruction_list,
    split_ingredient_line,
)
from app.services.scraper import ScrapedRecipePage


def _strip_code_fences(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```[a-zA-Z0-9_-]*\n", "", content)
        content = re.sub(r"\n```$", "", content)
    return content.strip()


def _extract_json_block(content: str) -> Any:
    cleaned = _strip_code_fences(content)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    first_object = cleaned.find("{")
    last_object = cleaned.rfind("}")
    if first_object != -1 and last_object != -1 and last_object > first_object:
        return json.loads(cleaned[first_object : last_object + 1])

    first_array = cleaned.find("[")
    last_array = cleaned.rfind("]")
    if first_array != -1 and last_array != -1 and last_array > first_array:
        return json.loads(cleaned[first_array : last_array + 1])

    raise ValueError("LLM response did not contain valid JSON.")


def _format_duration(value: str | None) -> str | None:
    if not value:
        return None
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", value)
    if not match:
        return value
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    parts = []
    if hours:
        parts.append(f"{hours} hr" if hours == 1 else f"{hours} hrs")
    if minutes:
        parts.append(f"{minutes} mins")
    return " ".join(parts) or value


def _parse_servings(value: Any) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        match = re.search(r"\d+", value)
        if match:
            return int(match.group(0))
    return None


def _coerce_text(value: Any, default: str | None = None) -> str | None:
    if value is None:
        return default
    if isinstance(value, list):
        parts = [html.unescape(str(item).strip()) for item in value if str(item).strip()]
        return ", ".join(parts) if parts else default
    text = html.unescape(str(value).strip())
    return text or default


def _extract_instruction_text(raw_instruction: Any) -> list[str]:
    if isinstance(raw_instruction, list):
        normalized: list[str] = []
        for step in raw_instruction:
            if isinstance(step, dict):
                text = step.get("text") or step.get("name")
                if text:
                    normalized.append(" ".join(str(text).split()))
            else:
                text = str(step).strip()
                if text:
                    normalized.append(" ".join(text.split()))
        return normalized
    return normalize_instruction_list(raw_instruction)


class RecipeLLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._llm = None

    def _get_llm(self):
        if self._llm is not None:
            return self._llm

        if self.settings.use_fake_llm:
            return None
        if not self.settings.google_api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY is not configured. Set it in .env or enable USE_FAKE_LLM=true."
            )

        from langchain_google_genai import ChatGoogleGenerativeAI

        self._llm = ChatGoogleGenerativeAI(
            model=self.settings.llm_model,
            google_api_key=self.settings.google_api_key,
            temperature=0.2,
        )
        return self._llm

    def _invoke_json(self, prompt: str) -> Any:
        llm = self._get_llm()
        if llm is None:
            raise RuntimeError("Fake LLM mode is active; direct invocation is unavailable.")
        response = llm.invoke(prompt)
        content = response.content if isinstance(response.content, str) else json.dumps(response.content)
        return _extract_json_block(content)

    def extract_recipe(self, scraped_page: ScrapedRecipePage) -> dict[str, Any]:
        if self.settings.use_fake_llm:
            return self._fake_extract(scraped_page)

        extraction_prompt = (
            load_prompt("recipe_extraction.txt")
            .replace("{{scraped_payload}}", json_dumps(scraped_page.to_dict()))
        )
        recipe = self._invoke_json(extraction_prompt)

        nutrition_prompt = (
            load_prompt("nutrition_estimation.txt")
            .replace("{{recipe_payload}}", json_dumps(recipe))
        )
        nutrition = self._invoke_json(nutrition_prompt)

        substitution_prompt = (
            load_prompt("substitution_generation.txt")
            .replace("{{recipe_payload}}", json_dumps(recipe))
        )
        extras = self._invoke_json(substitution_prompt)

        recipe["nutrition_estimate"] = nutrition
        recipe["substitutions"] = extras.get("substitutions", [])
        recipe["shopping_list"] = extras.get("shopping_list", {})
        recipe["related_recipes"] = extras.get("related_recipes", [])
        return self._coerce_recipe_shape(recipe, scraped_page)

    def generate_meal_plan(self, recipes: list[dict[str, Any]]) -> dict[str, Any]:
        if self.settings.use_fake_llm:
            titles = [recipe["title"] for recipe in recipes]
            combined = {}
            for recipe in recipes:
                for category, items in recipe.get("shopping_list", {}).items():
                    combined.setdefault(category, set()).update(items)
            return {
                "summary": (
                    f"This meal plan combines {len(recipes)} dishes with a balanced prep flow. "
                    "Start with the recipe that has the longest cook time, then use the shared "
                    "shopping list to batch your grocery run."
                ),
                "combined_shopping_list": {
                    category: sorted(list(items)) for category, items in combined.items()
                },
                "recipe_titles": titles,
            }

        planner_prompt = (
            load_prompt("meal_planner.txt")
            .replace("{{recipe_payload}}", json_dumps(recipes))
        )
        meal_plan = self._invoke_json(planner_prompt)
        meal_plan["recipe_titles"] = [recipe["title"] for recipe in recipes]
        return meal_plan

    def _fake_extract(self, scraped_page: ScrapedRecipePage) -> dict[str, Any]:
        recipe_blob = scraped_page.recipe_json_ld or {}
        title = recipe_blob.get("name") or scraped_page.page_title
        cuisine = _coerce_text(recipe_blob.get("recipeCuisine"), "Unknown")
        prep_time = _format_duration(recipe_blob.get("prepTime"))
        cook_time = _format_duration(recipe_blob.get("cookTime"))
        total_time = _format_duration(recipe_blob.get("totalTime"))
        servings = _parse_servings(recipe_blob.get("recipeYield"))

        raw_ingredients = recipe_blob.get("recipeIngredient") or []
        ingredients = [split_ingredient_line(str(item)) for item in raw_ingredients]

        instructions = _extract_instruction_text(recipe_blob.get("recipeInstructions"))
        difficulty = infer_difficulty(len(instructions), len(ingredients), total_time)

        recipe = {
            "url": scraped_page.url,
            "title": title,
            "cuisine": cuisine,
            "prep_time": prep_time,
            "cook_time": cook_time,
            "total_time": total_time,
            "servings": servings or 2,
            "difficulty": difficulty,
            "ingredients": ingredients,
            "instructions": instructions,
            "nutrition_estimate": fake_nutrition(ingredients, servings),
            "substitutions": fake_substitutions(ingredients),
            "shopping_list": build_shopping_list(ingredients),
            "related_recipes": fake_related_recipes(title, cuisine),
        }
        return self._coerce_recipe_shape(recipe, scraped_page)

    def _coerce_recipe_shape(
        self,
        recipe: dict[str, Any],
        scraped_page: ScrapedRecipePage,
    ) -> dict[str, Any]:
        recipe["url"] = str(recipe.get("url") or scraped_page.url)
        recipe["title"] = html.unescape(str(recipe.get("title") or scraped_page.page_title))
        recipe["cuisine"] = _coerce_text(recipe.get("cuisine"), "Unknown")
        recipe["prep_time"] = _coerce_text(recipe.get("prep_time"))
        recipe["cook_time"] = _coerce_text(recipe.get("cook_time"))
        recipe["total_time"] = _coerce_text(recipe.get("total_time"))
        recipe["servings"] = _parse_servings(recipe.get("servings")) or 2
        recipe["difficulty"] = (recipe.get("difficulty") or "medium").lower()

        ingredients = recipe.get("ingredients") or []
        coerced_ingredients = []
        for ingredient in ingredients:
            if isinstance(ingredient, str):
                coerced_ingredients.append(split_ingredient_line(ingredient))
                continue
            coerced_ingredients.append(
                {
                    "quantity": str(ingredient.get("quantity") or "").strip(),
                    "unit": str(ingredient.get("unit") or "").strip(),
                    "item": str(ingredient.get("item") or "").strip(),
                }
            )
        recipe["ingredients"] = [ingredient for ingredient in coerced_ingredients if ingredient["item"]]

        recipe["instructions"] = normalize_instruction_list(recipe.get("instructions"))
        if not recipe["instructions"]:
            recipe["instructions"] = _extract_instruction_text(
                (scraped_page.recipe_json_ld or {}).get("recipeInstructions")
            )

        nutrition = recipe.get("nutrition_estimate") or {}
        recipe["nutrition_estimate"] = {
            "calories": int(nutrition.get("calories") or 0),
            "protein": str(nutrition.get("protein") or "0g"),
            "carbs": str(nutrition.get("carbs") or "0g"),
            "fat": str(nutrition.get("fat") or "0g"),
        }

        shopping_list = recipe.get("shopping_list") or build_shopping_list(recipe["ingredients"])
        recipe["shopping_list"] = {
            str(category): [str(item) for item in items if str(item).strip()]
            for category, items in shopping_list.items()
        }
        recipe["substitutions"] = [str(item) for item in (recipe.get("substitutions") or [])][:3]
        recipe["related_recipes"] = [str(item) for item in (recipe.get("related_recipes") or [])][:3]
        return recipe
