import sys
from pathlib import Path

from anamnesis import bmi, heredity, hips, hypertension, waist
from cda import Block, read_card
from measurement import Result

DEFAULT_CDA = Path(__file__).resolve().parent.parent / 'samples' / 'cda' / 'corpus' / '1.xml'

# признаки таблицы «Анамнез» в порядке колонок
FEATURES = [bmi, waist, hips, heredity, hypertension] 


def main() -> None:
	sys.stdout.reconfigure(encoding='utf-8')
	if len(sys.argv) > 1:
		path = Path(sys.argv[1])
	else:
		path = DEFAULT_CDA

	card = read_card(path)
	print(f'{path.name}: карта {card.card_id}, блоков {len(card.blocks)}')

	for feature in FEATURES:
		by_block = feature.find(card)
		print('')
		print(f'== {feature.FEATURE}: блоков со значением {len(by_block)}')
		for block in by_block:
			result = by_block[block]      
			print_row(card.card_id, block, result)


def print_row(card_id: str | None, block: Block, result: Result) -> None:
	"""Строка таблицы «карта | блок | значение | цитата» и под ней — расходящиеся значения блока."""
	label = f'{block.number}. {block.title} ({block.date})'
	print(f'{card_id or "—":<34} {label[:45]:<45} {result.value:>6}  «{result.quote}»')
	for other in result.conflicts:
		print(f'{"":<34} {"":<45} {"":>6}  ⚠ в том же блоке другое: {other.value} «{other.quote}»')


if __name__ == '__main__':
	main()