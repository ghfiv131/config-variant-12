"""Синтаксический разбор и вычисление констант."""

from pathlib import Path

import yaml
from lark import Lark, Transformer, v_args
from lark.exceptions import UnexpectedInput, VisitError

GRAMMAR = Path(__file__).with_name("grammar.lark")
PARSER = Lark.open(str(GRAMMAR), parser="lalr", maybe_placeholders=False)


class ConfigError(ValueError):
    """Ошибка входной конфигурации."""


@v_args(inline=True)
class ConfigTransformer(Transformer):
    """Преобразует дерево разбора в значения Python."""

    def __init__(self):
        """Создает независимую таблицу констант."""
        super().__init__()
        self.constants = {}

    def number(self, token):
        """Преобразует последовательность цифр в целое число."""
        return int(token)

    def string(self, token):
        """Удаляет ограничители строки."""
        return str(token)[2:-2]

    def pair(self, name, value):
        """Создает пару ключ-значение."""
        return str(name), value

    def dictionary(self, *pairs):
        """Собирает словарь и запрещает повторяющиеся ключи."""
        result = {}
        for name, value in pairs:
            if name in result:
                raise ConfigError(f"Повторяющийся ключ: {name}")
            result[name] = value
        return result

    def declaration(self, value, name):
        """Сохраняет значение новой константы."""
        if name in self.constants:
            raise ConfigError(f"Константа уже объявлена: {name}")
        self.constants[str(name)] = value

    def reference(self, name):
        """Возвращает значение ранее объявленной константы."""
        if name not in self.constants:
            raise ConfigError(f"Неизвестная константа: {name}")
        return self.constants[str(name)]

    def start(self, *items):
        """Возвращает итоговое значение без объявлений констант."""
        return items[-1]


class ConfigDumper(yaml.SafeDumper):
    """Сериализатор YAML без ссылок на повторные объекты."""

    def ignore_aliases(self, data):
        """Записывает каждое значение полностью."""
        return True


def parse_config(text):
    """Разбирает исходный текст и вычисляет значения."""
    try:
        tree = PARSER.parse(text)
        return ConfigTransformer().transform(tree)
    except UnexpectedInput as error:
        context = error.get_context(text).rstrip()
        message = f"Строка {error.line}, столбец {error.column}"
        raise ConfigError(f"{message}: ошибка синтаксиса\n{context}") from error
    except VisitError as error:
        raise ConfigError(str(error.orig_exc)) from error


def to_yaml(text):
    """Преобразует исходный текст в YAML с сохранением Unicode."""
    return yaml.dump(
        parse_config(text), Dumper=ConfigDumper,
        allow_unicode=True, sort_keys=False, default_flow_style=False,
    )
