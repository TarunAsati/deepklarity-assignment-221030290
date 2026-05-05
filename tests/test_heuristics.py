import unittest

from app.services.heuristics import build_shopping_list, split_ingredient_line


class HeuristicsTests(unittest.TestCase):
    def test_split_ingredient_line_separates_basic_parts(self) -> None:
        result = split_ingredient_line("2 tbsp olive oil")
        self.assertEqual(result["quantity"], "2")
        self.assertEqual(result["unit"], "tbsp")
        self.assertEqual(result["item"], "olive oil")

    def test_build_shopping_list_groups_by_category(self) -> None:
        shopping_list = build_shopping_list(
            [
                {"quantity": "1", "unit": "cup", "item": "milk"},
                {"quantity": "2", "unit": "", "item": "tomato"},
            ]
        )
        self.assertIn("dairy", shopping_list)
        self.assertIn("produce", shopping_list)


if __name__ == "__main__":
    unittest.main()
