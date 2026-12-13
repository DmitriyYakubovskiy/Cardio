"""Измерение «метка: число» в блоках карты — общее для ИМТ, окружности талии, объёма бёдер.

В каждом блоке: первое найденное значение — значение блока, остальные с другим значением — в conflicts.
Среднее не считаем: значения одного блока бывают из разного времени (вложенный старый протокол).
Блоки не склеиваем.
"""
import re
from dataclasses import dataclass

from cda import Block, Card


@dataclass
class Found:
	value: float     # 34.72
	text: str        # как записано: «34,72»
	quote: str       # текст вокруг — проверить глазами


@dataclass
class Result:
	value: float              # значение блока — первое по тексту
	quote: str                # откуда оно
	conflicts: list[Found]    # другие значения того же блока, отличающиеся от первого


def find_in_card(card: Card, pattern: re.Pattern, min_value: float, max_value: float) -> dict[Block, Result]:
	"""{блок: Result} по всем блокам карты, где нашлось измерение."""
	result = {}
	for block in card.blocks:
		block_result = find_in_block(block, pattern, min_value, max_value)
		if block_result is None:
			continue

		result[block] = block_result
	return result


def find_in_block(block: Block, pattern: re.Pattern, min_value: float, max_value: float) -> Result | None:
	"""Измерение в одном блоке. pattern — шаблон, где группа 1 — число.
	Значения вне [min_value, max_value] — опечатки, пропускаем. None — в блоке нет."""
	first = None
	conflicts = []
	for match in pattern.finditer(block.text):
		text = match.group(1)
		value = float(text.replace(',', '.'))
		if value < min_value or value > max_value:
			continue

		quote = quote_around(block.text, match)
		found = Found(value=value, text=text, quote=quote)

		if first is None:
			first = found
			continue
		if found.value == first.value:
			continue

		conflicts.append(found)

	if first is None:
		return None

	return Result(value=first.value, quote=first.quote, conflicts=conflicts)


def quote_around(text: str, match: re.Match) -> str:
	"""30 символов до совпадения и 10 после, в одну строку."""
	start = max(0, match.start() - 30)
	end = min(len(text), match.end() + 10)
	return ' '.join(text[start:end].split())