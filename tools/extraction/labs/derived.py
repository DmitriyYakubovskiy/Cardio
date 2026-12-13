"""Вычисляемые показатели словаря, которых нет в таблицах МИС.

  NLR1 — нейтрофильно-лимфоцитарный индекс  = нейтрофилы абс. / лимфоциты абс.
         если в пробе только проценты — то же отношение по процентам (лейкоциты сокращаются)
  PLR1 — тромбоцитарно-лимфоцитарный индекс = тромбоциты / лимфоциты абс.
         если лимфоциты только в процентах — лимфоциты абс. = лейкоциты × лимфоциты % / 100

Считаем внутри одной пробы ОАК, только если нужные числа есть и знаменатель больше нуля.
"""
DECIMALS = 2


def compute(values_by_code):
    """values_by_code: {код словаря: число}. Возвращает {код: значение} вычисленных показателей."""
    result = {}

    nlr = neutrophil_lymphocyte_ratio(values_by_code)
    if nlr is not None:
        result['NLR1'] = round(nlr, DECIMALS)

    plr = platelet_lymphocyte_ratio(values_by_code)
    if plr is not None:
        result['PLR1'] = round(plr, DECIMALS)
    return result


def neutrophil_lymphocyte_ratio(values):
    ratio = divide(values.get('НейтрофилыАбс'), values.get('ЛимфоцитыАбс'))
    if ratio is None:
        ratio = divide(values.get('НейтрофПроц'), values.get('ЛимфоцПроц'))
    return ratio


def platelet_lymphocyte_ratio(values):
    lymphocytes = values.get('ЛимфоцитыАбс')
    if lymphocytes is None:
        leukocytes = values.get('Лейкоциты')
        lymphocyte_percent = values.get('ЛимфоцПроц')
        if leukocytes is not None and lymphocyte_percent is not None:
            lymphocytes = leukocytes * lymphocyte_percent / 100
    return divide(values.get('Тромбоциты'), lymphocytes)


def divide(numerator, denominator):
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator
