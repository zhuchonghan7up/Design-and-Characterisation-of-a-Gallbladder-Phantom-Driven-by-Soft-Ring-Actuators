"""Without a GPU, check the float-vector contract at the Qt binding boundary."""
import ast
from pathlib import Path
import unittest


class RenderArgumentTests(unittest.TestCase):
    def test_lighting_vectors_contain_only_python_floats(self):
        source = Path(__file__).resolve().parents[1] / 'viewer.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and node.func.attr in ('glLightfv', 'glLightModelfv')]
        self.assertEqual(len(calls), 3)
        for call in calls:
            with self.subTest(function=call.func.attr, line=call.lineno):
                vector = ast.literal_eval(call.args[-1])
                self.assertEqual(len(vector), 4)
                self.assertTrue(all(type(value) is float for value in vector))


if __name__ == '__main__':
    unittest.main()
