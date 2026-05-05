from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, model_validator


class Ingredient(BaseModel):
    quantity: str = ""
    unit: str = ""
    item: str


class NutritionEstimate(BaseModel):
    calories: int = 0
    protein: str = "0g"
    carbs: str = "0g"
    fat: str = "0g"


class RecipeBase(BaseModel):
    url: HttpUrl
    title: str
    cuisine: str | None = None
    prep_time: str | None = None
    cook_time: str | None = None
    total_time: str | None = None
    servings: int | None = None
    difficulty: str | None = None
    ingredients: list[Ingredient] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)
    nutrition_estimate: NutritionEstimate = Field(default_factory=NutritionEstimate)
    substitutions: list[str] = Field(default_factory=list)
    shopping_list: dict[str, list[str]] = Field(default_factory=dict)
    related_recipes: list[str] = Field(default_factory=list)


class RecipeResponse(RecipeBase):
    id: int
    page_title: str | None = None
    extracted_at: datetime

    model_config = {"from_attributes": True}


class RecipeHistoryItem(BaseModel):
    id: int
    url: HttpUrl
    title: str
    cuisine: str | None = None
    difficulty: str | None = None
    extracted_at: datetime

    model_config = {"from_attributes": True}


class RecipeExtractRequest(BaseModel):
    url: HttpUrl
    force_refresh: bool = False


class MealPlanRequest(BaseModel):
    recipe_ids: list[int] = Field(min_length=3, max_length=5)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> "MealPlanRequest":
        if len(set(self.recipe_ids)) != len(self.recipe_ids):
            raise ValueError("Please choose 3 to 5 unique saved recipes.")
        return self


class MealPlanResponse(BaseModel):
    recipe_ids: list[int]
    recipe_titles: list[str]
    summary: str
    combined_shopping_list: dict[str, list[str]]
