"""Точность признаков по эталону, размеченному по блокам.

	python evaluate.py

Эталон — samples/gold/blocks/anamnesis_blocks_v1.csv: строка на блок, номер карты, номер блока, значения признаков.
Для каждой карты эталона читаем CDA, находим признаки и сравниваем с эталоном блок за блоком.
Считаем только блоки, где значение есть в эталоне или у нас; верно — если значения совпали.
"""
import csv
import sys
from pathlib import Path

from anamnesis import bmi, hips, waist
from cda import Block, read_card
from measurement import Result

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / 'samples' / 'cda' / 'corpus'
GOLD = ROOT / 'samples' / 'gold' / 'blocks' / 'anamnesis_blocks_v1.csv'

FEATURES = [bmi, waist, hips]

# допуск сравнения чисел: 33.58 из эталона и 33.58 у нас — одно и то же
TOLERANCE = 0.005


def main() -> None:
	sys.stdout.reconfigure(encoding='utf-8')
	rows_by_card = read_gold(GOLD)
	print(f'Эталон: {GOLD.name}, карт {len(rows_by_card)}')

	# признак -> сколько блоков сравнили, сколько верно, строки ошибок
	checked = {}
	correct = {}
	errors = {}
	for feature in FEATURES:
		checked[feature.FEATURE] = 0
		correct[feature.FEATURE] = 0
		errors[feature.FEATURE] = []

	for card_number in rows_by_card:
		card = read_card(CORPUS / f'{card_number}.xml')
		for feature in FEATURES:
			found = values_by_block_number(feature.find(card))
			for row in rows_by_card[card_number]:
				expected = to_number(row[feature.FEATURE])
				actual = found.get(int(row['block']))
				if expected is None and actual is None:
					continue

				checked[feature.FEATURE] += 1
				if is_same(expected, actual):
					correct[feature.FEATURE] += 1
					continue

				errors[feature.FEATURE].append(f'карта {card_number}, блок {row["block"]} «{row["title"]}»: '
											   f'требовалось {show(expected)} — нашлось {show(actual)}')

	for feature in FEATURES:
		name = feature.FEATURE
		print('')
		print(f'== {name}: блоков {checked[name]}, верно {correct[name]} — точность {percent(correct[name], checked[name])}')
		for line in errors[name]:
			print(f'   {line}')


def read_gold(path: Path) -> dict[str, list[dict[str, str]]]:
	"""CSV эталона -> {номер карты: [строки её блоков]}. Разделитель «;», utf-8-sig — BOM от Excel."""
	rows_by_card = {}
	with open(path, encoding='utf-8-sig', newline='') as file:
		for row in csv.DictReader(file, delimiter=';'):
			card_number = row['card']
			if card_number not in rows_by_card:
				rows_by_card[card_number] = []
			rows_by_card[card_number].append(row)
	return rows_by_card


def values_by_block_number(found: dict[Block, Result]) -> dict[int, float]:
	"""{блок: Result} -> {номер блока: значение} — чтобы сравнивать со строками эталона по номеру блока."""
	result = {}
	for block in found:
		result[block.number] = found[block].value
	return result


def to_number(text: str) -> float | None:
	"""«30.96» -> 30.96; пусто -> None."""
	text = text.strip()
	if not text:
		return None
	return float(text.replace(',', '.'))


def is_same(expected: float | None, actual: float | None) -> bool:
	if expected is None or actual is None:
		return False
	return abs(expected - actual) < TOLERANCE


def show(value: float | None) -> str:
	if value is None:
		return 'ничего'
	return f'{value:g}'


def percent(part: int, whole: int) -> str:
	if whole == 0:
		return '—'
	return f'{part / whole * 100:.1f}%'


if __name__ == '__main__':
	main()