"""Viral hook formulas are wired into guides hooks/titles only."""
import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
VIRAL = {"start_over", "stopped_habit", "worst_advice", "result_no_extra"}


class ViralHookPatterns(unittest.TestCase):
    def test_patterns_registered(self):
        tree = ast.parse((ROOT / "agents/hook_specialist.py").read_text())
        values = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                try:
                    values[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    pass
        self.assertTrue(VIRAL <= set(values["PATTERNS"]))
        self.assertEqual(set(values["VIRAL_PATTERNS"]), VIRAL)

    def test_prompt_requires_two_viral_hooks(self):
        prompt = (ROOT / "prompts/hook.md").read_text()
        for name in VIRAL:
            self.assertIn(f"- {name}:", prompt)
        self.assertIn("At least TWO of the six hooks MUST", prompt)


if __name__ == "__main__":
    unittest.main()
