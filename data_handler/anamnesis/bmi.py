"""ИМТ — индекс массы тела пациента (кг/м²). По блокам карты, блоки не склеиваем.

В каждом блоке:
	1. есть запись «рост + вес» — ИМТ вычисляем: вес (кг) / рост (м)²;
	2. иначе — берём ИМТ, записанный в тексте (обычно в диагнозе: «Ожирение I ст. (ИМТ 32,6 кг/м2)»).
Вычисленный точнее записанного: МИС сама считает ИМТ из роста и веса, а в диагнозе он переписан
и часто округлён (32,6 вместо 33,58). На корпусе у всех 1466 записей «рост, вес, ИМТ» ИМТ = вес / рост².

Рост и вес ищем одним шаблоном — как одну запись, где вес идёт сразу за ростом:
	«Рост, см: 178   Вес, кг: 110»          — таблица осмотра (в CDA — соседние ячейки)
	«Рост - 178 см; Вес - 115 кг; ...»      — антропометрия (шапка ЭхоКГ, эпикриз)
	«Рост (см) 160  Вес (кг) 77,5»          — протоколы обследований
Так рост и вес не возьмутся из разных мест блока. Пример: «[АДРЕС], см: 172   Вес, кг: 108» — обезличивание
испортило «Рост» осмотра (30 раз в корпусе); запись не найдётся, и ИМТ возьмётся из текста осмотра.

Как ИМТ записан в тексте:
	«Рост, см: 178 Вес, кг: 110 ИМТ: 34,72»               — осмотры
	«Избыток массы тела. ИМТ 26 кг/м2»                     — диагноз, заключение
Не берём (нет числа сразу после «ИМТ»):
	«лишний вес (имт более 30)», «достижение ИМТ в пределах 18-25», пустой шаблон «ИМТ:»
"""
import re

from cda import Block, Card
from measurement import Found, Result, find_in_block, quote_around

FEATURE = 'ИМТ'

# запись «рост + вес»: группа 1 — рост (3 цифры), группа 2 — вес (80 / 77,5)
HEIGHT_WEIGHT = re.compile(
	r'(?<![А-Яа-яЁё])Рост\s*(?:,\s*см|\(см\))?\s*[:\-–—]?\s*(\d{3})(?!\d)'    # «Рост, см: 178» / «Рост - 178» / «Рост (см) 160»
	r'(?:\s*см)?[\s;,.]*'                                                     # « см;» после числа, разделитель
	r'Вес\s*(?:,\s*кг|\(кг\))?\s*[:\-–—]?\s*(\d{2,3}(?:[.,]\d)?)(?!\d)'        # «Вес, кг: 110» / «Вес - 115» / «Вес (кг) 77,5»
)

# ИМТ в тексте: «ИМТ» заглавными, не внутри слова; необязательный знак «:», «=», «-»; число 27 / 27,68 / 27.7
BMI = re.compile(r'(?<![А-Яа-яЁё])ИМТ\s*[:=\-–—]?\s*(\d{1,2}(?:[.,]\d{1,2})?)(?!\d)')

# вне этих границ — опечатка или не ИМТ
MIN_VALUE = 10
MAX_VALUE = 80


def find(card: Card) -> dict[Block, Result]:
	"""Вход правила: {блок: Result} — ИМТ по всем блокам карты, где он есть."""
	result = {}
	for block in card.blocks:
		block_result = calculate_in_block(block)
		if block_result is None:
			block_result = find_in_block(block, BMI, MIN_VALUE, MAX_VALUE)
		if block_result is None:
			continue

		result[block] = block_result
	return result


def calculate_in_block(block: Block) -> Result | None:
	"""ИМТ из записей «рост + вес» блока: первая запись — значение блока, записи с другим ИМТ — в conflicts.
	None — в блоке нет ни одной записи «рост + вес»."""
	first = None
	conflicts = []
	for match in HEIGHT_WEIGHT.finditer(block.text):
		height = float(match.group(1))
		weight = float(match.group(2).replace(',', '.'))
		value = calculate(height, weight)
		if value < MIN_VALUE or value > MAX_VALUE:
			continue

		text = ' '.join(match.group(0).split())
		quote = 'вычислен из «' + quote_around(block.text, match) + '»'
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


def calculate(height: float, weight: float) -> float:
	"""ИМТ = вес (кг) / рост (м)², два знака после запятой — как пишет МИС: 108 / 1,79² = 33,71."""
	meters = height / 100
	return round(weight / (meters * meters), 2)