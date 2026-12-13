"""Чтение CDA: XML -> карта с блоками.

Блок — один верхний раздел CDA: приём врача, анализ, протокол, раздел эпикриза.
Вложенные разделы входят в свой блок. Ничего не отбрасываем.
"""
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

HL7 = '{urn:hl7-org:v3}'

@dataclass
class Section:
	title: str          # «Анамнез», «Жалобы»; у текста самого блока — заголовок блока
	text: str           # текст раздела без вложенных разделов, по строке на ячейку/абзац


@dataclass(eq=False)
class Block:
	number: int               # номер блока в карте, с 1
	title: str                # «Осмотр кардиолога»
	date: str | None          # 'ГГГГММДД'; None — блок без даты (эпикриз)
	text: str                 # весь текст блока, по строке на ячейку/абзац
	sections: list[Section]   # сам блок и вложенные разделы, в порядке документа


@dataclass
class Card:
	card_id: str | None     # id документа CDA; None — если в шапке нет
	blocks: list[Block]     # в порядке документа

def read_card(path: str | Path) -> Card:
	"""CDA-файл -> Card: id документа и все блоки."""
	root = ElementTree.parse(path).getroot()

	document_id = root.find(HL7 + 'id')
	if document_id is not None:
		card_id = document_id.get('extension')
	else:
		card_id = None

	# блоки — верхние <section> документа: ClinicalDocument / component / structuredBody / component / section
	block_elements = root.findall(f'{HL7}component/{HL7}structuredBody/{HL7}component/{HL7}section')

	blocks = []
	number = 1
	for block_element in block_elements:
		blocks.append(read_block(number, block_element))
		number += 1

	return Card(card_id=card_id, blocks=blocks)


def read_block(number: int, block: ElementTree.Element) -> Block:
	"""XML-элемент блока (верхний <section>) -> Block: заголовок, дата, текст вместе с вложенными разделами."""
	title = (block.findtext(HL7 + 'title') or '').strip()

	# <effectiveTime value="20230123143000"/> -> '20230123'
	effective_time = block.find(HL7 + 'effectiveTime')
	if effective_time is not None and effective_time.get('value'):
		date = effective_time.get('value')[:8]
	else:
		date = None

	# iter находит сам блок и все вложенные <section>, в порядке документа.
	# У каждого раздела свой <text>: «Анамнез» у психолога — отдельный раздел с заголовком
	sections = []
	lines = []
	for section_element in block.iter(HL7 + 'section'):
		section_lines = []
		text_element = section_element.find(HL7 + 'text')
		if text_element is not None:
			section_lines = text_lines(text_element)

		section_title = (section_element.findtext(HL7 + 'title') or '').strip()
		sections.append(Section(title=section_title, text='\n'.join(section_lines)))
		lines.extend(section_lines)

	return Block(number=number, title=title, date=date, text='\n'.join(lines), sections=sections)

def text_lines(text_element: ElementTree.Element) -> list[str]:
	"""Строки из <text>: каждая ячейка <td> и каждый абзац <paragraph>.
	Строку, равную предыдущей, пропускаем — это объединённая ячейка таблицы Word."""
	lines = []
	for element in text_element.iter():
		if element.tag != HL7 + 'td' and element.tag != HL7 + 'paragraph':
			continue

		line = ''.join(element.itertext()).strip()
		if not line:
			continue

		lines.append(line)
	return lines