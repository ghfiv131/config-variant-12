"""Проверки всех конструкций языка и CLI."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from src.translator import ConfigError, parse_config, to_yaml

ROOT = Path(__file__).resolve().parents[1]


class TranslatorTests(unittest.TestCase):
    """Тесты синтаксиса и вычисления констант."""

    def test_numbers(self):
        """Целые числа, ноль и ведущие нули."""
        for source, expected in [("42", 42), ("0", 0), ("007", 7)]:
            with self.subTest(source=source):
                self.assertEqual(parse_config(source), expected)

    def test_strings(self):
        """Строки, пустые строки и специальные символы."""
        for value in ["Привет", "", "a || b: c", "a\nb", "true"]:
            with self.subTest(value=value):
                self.assertEqual(yaml.safe_load(to_yaml(f"[[{value}]]")), value)

    def test_comments(self):
        """Комментарии до, внутри и после словаря."""
        source = "|| start\n{A: 1, || middle\n B: 2} || end"
        self.assertEqual(parse_config(source), {"A": 1, "B": 2})

    def test_dictionary(self):
        """Пустой словарь и допустимые имена."""
        self.assertEqual(parse_config("{}"), {})
        self.assertEqual(parse_config("{_a1: 2, Ab: 3,}"), {"_a1": 2, "Ab": 3})

    def test_nested(self):
        """Вложенность словарей разных уровней."""
        source = "{A: {B: {C: [[text]], D: 12}}, E: {}}"
        expected = {"A": {"B": {"C": "text", "D": 12}}, "E": {}}
        self.assertEqual(parse_config(source), expected)

    def test_numeric_constant(self):
        """Числовая константа и повторное использование."""
        self.assertEqual(parse_config("8 -> N; {A: .(N)., B: .(N).}"),
                         {"A": 8, "B": 8})

    def test_string_constant(self):
        """Строковая константа."""
        self.assertEqual(parse_config("[[text]] -> S; .(S)."), "text")

    def test_dictionary_constant(self):
        """Словарь с константой и ссылка на другую константу."""
        source = "3 -> N; {A: .(N).} -> D; .(D). -> E; {X: .(E).}"
        self.assertEqual(parse_config(source), {"X": {"A": 3}})

    def test_invalid_syntax(self):
        """Недопустимые числа, имена и разделители."""
        invalid = ["", "-1", "+2", "1.5", "{abc: 1}", "{1A: 2}",
                   "{A 1}", "{A: 1 B: 2}", "{A: 1", "[[abc", "1 -> A",
                   ".(A)", "[1, 2]", "{A: 1,,}", "1 2"]
        for source in invalid:
            with self.subTest(source=source):
                with self.assertRaises(ConfigError):
                    parse_config(source)

    def test_semantic_errors(self):
        """Необъявленные константы и повторные имена."""
        for source in [".(X).", "1 -> N; 2 -> N; .(N).", "{A: 1, A: 2}"]:
            with self.subTest(source=source):
                with self.assertRaises(ConfigError):
                    parse_config(source)

    def test_constant_isolation(self):
        """Константы не сохраняются между отдельными запусками разбора."""
        parse_config("1 -> N; .(N).")
        with self.assertRaises(ConfigError):
            parse_config(".(N).")

    def test_examples(self):
        """Обе предметные области преобразуются в корректный YAML."""
        expected = {
            "server": {"Server": {"Host": "localhost", "Port": 8080,
                                  "Workers": 4},
                       "Database": {"Name": "app_db", "Port": 5432}},
            "game": {"Game": "Adventure",
                     "Graphics": {"Width": 1920, "Height": 1080},
                     "Player": {"Health": 100, "Name": "Игрок", "Level": 1}},
        }
        for name, result in expected.items():
            with self.subTest(name=name):
                text = (ROOT / "examples" / f"{name}.conf").read_text(
                    encoding="utf-8")
                self.assertEqual(yaml.safe_load(to_yaml(text)), result)

    def test_cli(self):
        """CLI записывает файл и возвращает ноль."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out.yaml"
            result = subprocess.run(
                [sys.executable, "-m", "src.main", "-o", str(output)],
                input="{A: 1}", text=True, capture_output=True, cwd=ROOT,
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(yaml.safe_load(output.read_text()), {"A": 1})

    def test_cli_error(self):
        """CLI выводит ошибку в stderr и не создает файл."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out.yaml"
            result = subprocess.run(
                [sys.executable, "-m", "src.main", "-o", str(output)],
                input="{A: }", text=True, capture_output=True, cwd=ROOT,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("Ошибка", result.stderr)
            self.assertFalse(output.exists())
