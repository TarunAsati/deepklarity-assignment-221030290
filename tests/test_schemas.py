import unittest

from pydantic import ValidationError

from app.schemas import MealPlanRequest


class SchemaTests(unittest.TestCase):
    def test_meal_plan_requires_unique_ids(self) -> None:
        with self.assertRaises(ValidationError):
            MealPlanRequest(recipe_ids=[1, 1, 2])


if __name__ == "__main__":
    unittest.main()
