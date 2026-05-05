from __future__ import annotations

from app.services.heuristics import merge_shopping_lists
from app.services.llm import RecipeLLMService


class MealPlannerService:
    def __init__(self) -> None:
        self.llm_service = RecipeLLMService()

    def build_plan(self, recipes: list[dict]) -> dict:
        result = self.llm_service.generate_meal_plan(recipes)
        if "combined_shopping_list" not in result:
            result["combined_shopping_list"] = merge_shopping_lists(
                [recipe.get("shopping_list", {}) for recipe in recipes]
            )
        return result
