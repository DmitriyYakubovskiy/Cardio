"""Наслед — наследственный анамнез по сердечно-сосудистым заболеваниям (ССЗ): 0 — нет, 1 — да.

Как записан в корпусе (строка «Наследственный анамнез:» / «НАСЛЕДСТВЕННЫЙ АНАМНЕЗ:», значение — после метки
или в следующей ячейке таблицы):
	«Отягощен по АГ», «отягощен по ИБС, АГ», «ИБС у родителей», «у матери АГ», «ИМ у отца и деда»  -> 1
	«наследственность неблагоприятная (у отца и деда- ИБС)»                                         -> 1
	«Без особенностей», «не отягощён», «не отягощен по АГ»                                           -> 0
	«СД у матери, брата», «у отца Bl легкого», «отягощена по ЗНО» — у родственников не ССЗ            -> 0
	«у брата - клапанная патология сердца»                                                          -> 1
Пропускаем (значения нет):
	«не указывает», «не известен», «[ОРГАНИЗАЦИЯ]» (испорчено обезличиванием)
	«Наследственность: психопатологически не отягощена» — это психиатрия, не ССЗ
В блоке берём первое утверждение; другое значение в том же блоке — в conflicts.
"""
import re

from cda import Block, Card
from measurement import Found, Result, quote_around

FEATURE = 'Наслед'

# метка (можно дважды подряд: «Наследственный анамнез: Наследственный анамнез: ...»), потом значение — до конца строки.
# \s* пропускает и перевод строки: значение может стоять в следующей ячейке таблицы
STATEMENT = re.compile(r'(?i)(?:наследственн(?:ый\s+анамнез|ость)\s*:?\s*)+([^\n]*)')

# следующая метка в той же строке: «... Флюорография: ...», «... Рост, см: ...», «... Другие факторы риска: ...» —
# слово с заглавной и строчными, дальше строчные слова, двоеточие. «ИБС», «АГ» — не метки: в них нет строчных
NEXT_LABEL = re.compile(r'\s[А-ЯЁ][а-яё]+(?:[ ,]+[а-яё]+)*\s*:')

NO_INFORMATION = re.compile(r'(?i)не\s+указ|не\s+знает|не\s+известн|психопатолог|\[ОРГАНИЗАЦИЯ\]')
NOT_BURDENED = re.compile(r'(?i)не\s+отягощ|без\s+особенност|отрицает')
CARDIOVASCULAR = re.compile(
	r'(?i)инфаркт|инсульт|гипертон|гипертенз|стенокард|внезапн\w*\s+смерт|сердечн|сердц'
	r'|(?<![а-яё])(?:о?им|ибс|аг|гб|онмк|сзз|ссз)(?![а-яё])'
)
BURDENED = re.compile(r'(?i)отягощ|у\s+(?:мат|мам|отц|пап|брат|сестр|бабушк|дедушк|деда|родител)')


def find(card: Card) -> dict[Block, Result]:
	"""Вход правила: {блок: Result} — наследственность по всем блокам карты, где о ней сказано."""
	result = {}
	for block in card.blocks:
		block_result = find_in_block(block)
		if block_result is None:
			continue

		result[block] = block_result
	return result


def find_in_block(block: Block) -> Result | None:
	"""Первое утверждение о наследственности в блоке; другие с другим значением — в conflicts."""
	first = None
	conflicts = []
	for match in STATEMENT.finditer(block.text):
		text = statement_text(match.group(1))
		value = classify(text)
		if value is None:
			continue

		found = Found(value=value, text=text, quote=quote_around(block.text, match))
		if first is None:
			first = found
			continue
		if found.value == first.value:
			continue

		conflicts.append(found)

	if first is None:
		return None

	return Result(value=first.value, quote=first.quote, conflicts=conflicts)


def statement_text(line: str) -> str:
	"""Значение после метки — до следующей метки в той же строке: «отягощен по ИБС, АГ. Флюорография: ...» -> «отягощен по ИБС, АГ.»"""
	next_label = NEXT_LABEL.search(line)
	if next_label is not None:
		line = line[:next_label.start()]
	return line.strip()


def classify(text: str) -> int | None:
	"""Текст утверждения -> 1 (отягощён по ССЗ), 0 (нет), None (сведений нет)."""
	if not text or text.startswith(','):
		return None    # «факторы риска: стресс, наследственность, ...» — слово в перечне, а не утверждение
	if NO_INFORMATION.search(text):
		return None
	if NOT_BURDENED.search(text):
		return 0
	if CARDIOVASCULAR.search(text):
		return 1
	if BURDENED.search(text):
		return 0    # отягощён, но не по ССЗ: СД, онкология
	return None