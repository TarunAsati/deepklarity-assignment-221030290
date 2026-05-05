from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any


COMMON_UNITS = {
    "tsp",
    "teaspoon",
    "teaspoons",
    "tbsp",
    "tablespoon",
    "tablespoons",
    "cup",
    "cups",
    "oz",
    "ounce",
    "ounces",
    "lb",
    "lbs",
    "pound",
    "pounds",
    "g",
    "kg",
    "ml",
    "l",
    "slice",
    "slices",
    "clove",
    "cloves",
    "can",
    "cans",
    "package",
    "packages",
}

FRACTION_PATTERN = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"


def json_dumps(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=True)


def split_ingredient_line(line: str) -> dict[str, str]:
    cleaned = " ".join(line.replace("\u00bd", "1/2").replace("\u00bc", "1/4").split())
    match = re.match(rf"^(?P<quantity>{FRACTION_PATTERN}(?:\s*-\s*{FRACTION_PATTERN})?)?\s*(?P<rest>.*)$", cleaned)
    if not match:
        return {"quantity": "", "unit": "", "item": cleaned}

    quantity = (match.group("quantity") or "").strip()
    rest = (match.group("rest") or "").strip(" ,-")
    if not rest:
        return {"quantity": quantity, "unit": "", "item": cleaned}

    parts = rest.split()
    unit = parts[0] if parts and parts[0].lower() in COMMON_UNITS else ""
    item = " ".join(parts[1:] if unit else parts).strip()
    return {"quantity": quantity, "unit": unit, "item": item or cleaned}


def normalize_instruction_list(raw_steps: Any) -> list[str]:
    if isinstance(raw_steps, list):
        return [" ".join(str(step).split()) for step in raw_steps if str(step).strip()]
    if isinstance(raw_steps, str):
        bits = re.split(r"\.\s+|\n+", raw_steps)
        return [bit.strip() for bit in bits if bit.strip()]
    return []


def infer_difficulty(step_count: int, ingredient_count: int, total_time: str | None) -> str:
    time_hint = total_time or ""
    if ingredient_count <= 6 and step_count <= 5 and any(token in time_hint.lower() for token in ["10", "15", "20", "25", "30"]):
        return "easy"
    if ingredient_count >= 12 or step_count >= 9:
        return "hard"
    return "medium"


def bucket_ingredient(item: str) -> str:
    lowered = item.lower()
    if any(word in lowered for word in ["milk", "cheese", "butter", "yogurt", "cream"]):
        return "dairy"
    if any(word in lowered for word in ["bread", "bun", "roll", "baguette"]):
        return "bakery"
    if any(word in lowered for word in ["tomato", "onion", "garlic", "lettuce", "basil", "potato", "pepper"]):
        return "produce"
    if any(word in lowered for word in ["chicken", "beef", "pork", "fish", "shrimp", "egg"]):
        return "protein"
    return "pantry"


def build_shopping_list(ingredients: list[dict[str, str]]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for ingredient in ingredients:
        item = ingredient.get("item", "").strip()
        if not item:
            continue
        category = bucket_ingredient(item)
        label = " ".join(
            part
            for part in [ingredient.get("quantity", ""), ingredient.get("unit", ""), item]
            if part
        ).strip()
        grouped[category].append(label)
    return {key: sorted(values) for key, values in grouped.items()}


def fake_nutrition(ingredients: list[dict[str, str]], servings: int | None) -> dict[str, Any]:
    servings = servings or 2
    ingredient_score = max(len(ingredients), 1)
    return {
        "calories": 140 * ingredient_score // servings + 120,
        "protein": f"{max(8, ingredient_score * 2)}g",
        "carbs": f"{max(10, ingredient_score * 4)}g",
        "fat": f"{max(6, ingredient_score * 2)}g",
    }


def fake_substitutions(ingredients: list[dict[str, str]]) -> list[str]:
    items = [ingredient.get("item", "").lower() for ingredient in ingredients]
    suggestions: list[str] = []
    if any("butter" in item for item in items):
        suggestions.append("Replace butter with olive oil for a dairy-free option.")
    if any("white bread" in item or "bread" == item for item in items):
        suggestions.append("Use whole wheat bread instead of white bread for extra fiber.")
    if any("cheddar" in item for item in items):
        suggestions.append("Swap cheddar for mozzarella if you want a milder, meltier finish.")
    fallback_options = [
        "Add fresh herbs such as parsley or basil to brighten the final dish.",
        "Use reduced-sodium pantry staples if you want a lighter everyday version.",
        "Choose whole-grain or higher-fiber staples where they fit the recipe style.",
    ]
    for suggestion in fallback_options:
        if len(suggestions) >= 3:
            break
        if suggestion not in suggestions:
            suggestions.append(suggestion)
    return suggestions[:3]


def fake_related_recipes(title: str, cuisine: str | None) -> list[str]:
    base = cuisine or "comfort food"
    return [
        f"{base} side salad",
        f"Roasted vegetables with {title}",
        f"Soup pairing for {title}",
    ]


def merge_shopping_lists(shopping_lists: list[dict[str, list[str]]]) -> dict[str, list[str]]:
    merged: dict[str, set[str]] = defaultdict(set)
    for shopping_list in shopping_lists:
        for category, items in shopping_list.items():
            merged[category].update(item.strip() for item in items if item.strip())
    return {category: sorted(items) for category, items in merged.items()}
