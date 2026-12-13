"""Признаки по всем картам корпуса -> таблица для Excel (CSV) и итог по каждому признаку в консоль.

	python run_corpus.py                                  — все признаки по всему корпусу
	python run_corpus.py АГ_анамнез                       — один признак
	python run_corpus.py АГ_анамнез ../samples/cda/corpus — один признак, другая папка

Таблица сохраняется в samples/cda/ (папка в .gitignore — результат из медицинских данных не попадёт в git):
	samples/cda/run_corpus_АГ_анамнез.csv, без признака — samples/cda/run_corpus_все.csv
Строка таблицы — блок со значением: признак, карта, блок, заголовок, дата, значение, цитата, другое значение в том же блоке.
"""
import csv
import sys
from pathlib import Path
from types import ModuleType

from cda import Card, read_card
from main import FEATURES

CORPUS = Path(__file__).resolve().parent.parent / 'samples' / 'cda' / 'corpus'
OUTPUT_FOLDER = Path(__file__).resolve().parent.parent / 'samples' / 'cda'

COLUMNS = ['признак', 'карта', 'блок', 'заголовок', 'дата', 'значение', 'цитата', 'в том же блоке другое']

# столько разных значений и меньше — печатаем, сколько блоков с каждым (0/1 у АГ, но не ИМТ)
MAX_VALUES_TO_COUNT = 5


def main() -> None:
	sys.stdout.reconfigure(encoding='utf-8')

	# первый аргумент — признак, второй — папка
	features = FEATURES
	output_name = 'все'
	if len(sys.argv) > 1:
		output_name = sys.argv[1]
		features = []
		for feature in FEATURES:
			if feature.FEATURE == sys.argv[1]:
				features.append(feature)
	if not features:
		print(f'Нет признака «{sys.argv[1]}». Есть: {", ".join(feature.FEATURE for feature in FEATURES)}')
		return

	folder = CORPUS
	if len(sys.argv) > 2:
		folder = Path(sys.argv[2])

	# имя файла -> карта: «6» -> Card
	cards = {}
	for path in cda_paths(folder):
		cards[path.stem] = read_card(path)
	print(f'{folder}: карт {len(cards)}')

	rows = []
	for feature in features:
		rows.extend(feature_rows(feature, cards))

	output = OUTPUT_FOLDER / f'run_corpus_{output_name}.csv'
	write_csv(output, rows)
	print('')
	print(f'Сохранено: {output} — строк {len(rows)}')


def cda_paths(folder: Path) -> list[Path]:
	"""Все .xml папки по номеру файла: 1, 2, … 10 (а не 1, 10, 100, 2)."""
	return sorted(folder.glob('*.xml'), key=file_number)


def file_number(path: Path) -> int:
	"""'6.xml' -> 6 — ключ сортировки файлов корпуса."""
	return int(path.stem)


def feature_rows(feature: ModuleType, cards: dict[str, Card]) -> list[dict[str, str]]:
	"""Строки таблицы по признаку — блок со значением на строку; итог по признаку печатаем в консоль."""
	rows = []
	cards_count = 0
	conflicts_count = 0
	values = {}     # значение -> сколько блоков
	for name in cards:
		by_block = feature.find(cards[name])
		if by_block:
			cards_count += 1

		for block in by_block:
			result = by_block[block]

			# другие значения блока — в одну ячейку: «0 «…отрицает»; 1 «…»»
			others = []
			for other in result.conflicts:
				others.append(f'{other.value} «{other.quote}»')
			if result.conflicts:
				conflicts_count += 1

			rows.append({
				'признак': feature.FEATURE,
				'карта': name,
				'блок': str(block.number),
				'заголовок': block.title,
				'дата': block.date or '',
				'значение': str(result.value),
				'цитата': result.quote,
				'в том же блоке другое': '; '.join(others),
			})
			values[result.value] = values.get(result.value, 0) + 1

	print('')
	print(f'== {feature.FEATURE}: блоков {len(rows)}, карт {cards_count} из {len(cards)}, блоков с конфликтом {conflicts_count}')
	if len(values) <= MAX_VALUES_TO_COUNT:
		for value in sorted(values):
			print(f'   значение {value}: блоков {values[value]}')
	return rows


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
	"""Таблица для Excel: разделитель «;», UTF-8 с BOM — Excel сам узнаёт кодировку и делит на колонки."""
	with open(path, 'w', encoding='utf-8-sig', newline='') as file:
		writer = csv.DictWriter(file, fieldnames=COLUMNS, delimiter=';')
		writer.writeheader()
		writer.writerows(rows)



if __name__ == '__main__':
	main()