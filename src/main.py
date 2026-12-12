"""Интерфейс командной строки."""

import argparse
import sys
from pathlib import Path

from src.translator import ConfigError, to_yaml


def main(argv=None):
    """Читает stdin, записывает YAML в файл и возвращает код завершения."""
    parser = argparse.ArgumentParser(description="Транслятор в YAML")
    parser.add_argument(
        "-o", "--output", required=True, type=Path,
        help="Путь к выходному YAML-файлу",
    )
    args = parser.parse_args(argv)
    try:
        result = to_yaml(sys.stdin.read())
        args.output.write_text(result, encoding="utf-8")
    except (ConfigError, OSError, UnicodeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
