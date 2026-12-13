"""АКШ_До — аортокоронарное (маммарокоронарное) шунтирование до поступления; АШК_До_дата — его дата."""
from extraction.common.matching import any_of
from extraction.common.procedures import procedure_from_anamnesis, procedure_from_diagnosis, put_all_icd

FEATURE = 'АКШ_До'
DATE_FEATURE = 'АШК_До_дата'
GROUP_COLUMNS = ['АКШ_До', 'АШК_До_дата']    # все колонки, которые заполняет правило

BYPASS_SURGERY = any_of(
    r'\bАКШ\b', r'\bМКШ\b', r'аортокоронарн\w*\s+шунт', r'маммар\w*[-\s]*коронарн\w*\s+шунт',
    r'коронарн\w*\s+шунтирован',
)
BYPASS_ICD = any_of(r'Z95\.1', ignore_case=False)    # наличие аортокоронарного шунта


def find(card):
    procedure_from_anamnesis(card, FEATURE, BYPASS_SURGERY, date_feature=DATE_FEATURE)
    put_all_icd(card, FEATURE, BYPASS_ICD)
    procedure_from_diagnosis(card, FEATURE, BYPASS_SURGERY)
    return card.values.get(FEATURE)
