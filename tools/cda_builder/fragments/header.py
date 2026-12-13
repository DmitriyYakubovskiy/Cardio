"""Шапка ClinicalDocument: идентификаторы, тип документа, пациент, автор, организация, период госпитализации.

Идентификатор документа случайный, время — момент сборки: при каждом запуске они разные.
"""
import uuid
from datetime import datetime

from cda_builder.common import codes, xml_text
from cda_builder.common.values import hl7_timestamp

TIMEZONE = '+0500'    # Тюмень

GENDER_NAMES = {'M': (1, 'Мужской'), 'F': (2, 'Женский')}


def new_document_id():
    return uuid.uuid4().hex


def build(source_path, document_id, header_info, period):
    """Начало XML-файла до <component><structuredBody> (не включая его)."""
    now = datetime.now().strftime('%Y%m%d%H%M%S') + TIMEZONE
    patient_id = header_info.patient or 'UNKNOWN'

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- Синтетический CDA, собран из {xml_text.text(source_path)} скриптом tools/docx2cda.py. НЕ реальная выгрузка МИС. -->
<ClinicalDocument xmlns="urn:hl7-org:v3" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<realmCode code="RU"/>
<typeId root="2.16.840.1.113883.1.3" extension="POCD_MT000040"/>
<id root="{codes.ORGANIZATION}.100.1.1.51" extension="{document_id}"/>
<code code="EPI_DISCHARGE" codeSystem="{codes.DOCUMENT_TYPES}" displayName="Эпикриз в стационаре выписной"/>
<title>Выписной эпикриз</title>
<effectiveTime value="{now}"/>
<confidentialityCode code="N" codeSystem="{codes.CONFIDENTIALITY}" displayName="Обычный"/>
<languageCode code="ru-RU"/>
<setId root="{codes.ORGANIZATION}.100.1.1.50" extension="{document_id}"/>
<versionNumber value="1"/>
<recordTarget><patientRole>
<id root="{codes.ORGANIZATION}.100.1.1.10" extension="{patient_id}"/>
<patient><name nullFlavor="MSK"/>{gender(header_info.gender)}<birthTime nullFlavor="MSK"/></patient>
</patientRole></recordTarget>
<author><time value="{now}"/><assignedAuthor><id root="{codes.ORGANIZATION}.100.1.1.70" nullFlavor="MSK"/></assignedAuthor></author>
<custodian><assignedCustodian><representedCustodianOrganization><id root="{codes.ORGANIZATION}"/>
<name>[ОРГАНИЗАЦИЯ]</name></representedCustodianOrganization></assignedCustodian></custodian>
{encounter(document_id, period)}
'''


def gender(code):
    if code not in GENDER_NAMES:
        return '<administrativeGenderCode nullFlavor="UNK"/>'
    number, name = GENDER_NAMES[code]
    return f'<administrativeGenderCode code="{number}" codeSystem="{codes.GENDER}" displayName="{name}"/>'


def encounter(document_id, period):
    """Госпитализация «с … по …»; если период не найден — пустая строка."""
    if period is None:
        return ''
    admission, discharge = period
    return (f'<componentOf><encompassingEncounter><id root="{codes.ORGANIZATION}.100.1.1.15" '
            f'extension="{document_id[:8]}"/>'
            f'<effectiveTime><low value="{hl7_timestamp(admission)}"/><high value="{hl7_timestamp(discharge)}"/>'
            '</effectiveTime></encompassingEncounter></componentOf>')
