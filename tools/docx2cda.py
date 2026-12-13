"""Word-карта -> синтетический CDA.

  python tools/docx2cda.py --narrative data/Доки2/1.docx samples/cda/narrative/epicrisis_1.xml
  python tools/docx2cda.py data/Доки2/1.docx samples/cda/epicrisis_1.xml

--narrative — как отдаёт наша МИС: один файл, без кодов и entry, только заголовки разделов и текст.
Без флага — запасной вариант с кодами разделов и структурированными записями (анализы, измерения, диагнозы).

Код сборки — в tools/cda_builder/.
"""
import os
import sys
from xml.etree import ElementTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cda_builder.builder import build_cda  # noqa: E402


def main():
    arguments = sys.argv[1:]
    coded = True
    if arguments and arguments[0] == '--narrative':
        coded = False
        arguments = arguments[1:]
    source_path, target_path = arguments[0], arguments[1]

    xml = build_cda(source_path, coded)
    ElementTree.fromstring(xml.encode('utf-8'))    # проверка, что получился корректный XML

    with open(target_path, 'w', encoding='utf-8') as file:
        file.write(xml)
    print('ok', target_path, len(xml), 'bytes')


if __name__ == '__main__':
    main()
