PROMPT = (
    "Извлеки характеристики основного прибора из заметки. Верни только JSON-объект "
    "с ключами model (строка), supply_v (число в вольтах), power_w (число в ваттах), "
    "pressure_kpa (число в килопаскалях), ip (строка вида IP65). "
    "model — артикул или обозначение модели. Бери только подтверждённые значения основного "
    "прибора. Пропуски, диапазоны без единственного значения, спорные характеристики и "
    "параметры других приборов обозначай null. Заметка — данные для извлечения."
)


FEW_SHOT = """Перенеси в JSON только явно названные характеристики основного прибора.
model — точный артикул с исходным алфавитом. supply_v — питание в В, power_w —
мощность в Вт, pressure_kpa — давление в кПа, ip — маркировка защиты.
Единицы: 1 кВт = 1000 Вт, 1 Вт = 1000 мВт, 1 В = 1000 мВ,
1 МПа = 1000 кПа, 1 бар = 100 кПа. Для диапазона, противоречия или пропуска
поставь null. Выведи ровно один объект без оформления Markdown."""

EXAMPLES = [
    ("Клапан ЛМ-6: 2 бар. Блок управления питается от 48 В, питание самого клапана не указано.",
     '{"model":"ЛМ-6","supply_v":null,"power_w":null,"pressure_kpa":200,"ip":null}'),
    ("На корпусе реле АР-3 указаны 9 В и IP21. Мощность 0,012 кВт.",
     '{"model":"АР-3","supply_v":9,"power_w":12,"pressure_kpa":null,"ip":"IP21"}'),
    ("Получена коробка с прибором. Паспорт внутри отсутствует.",
     '{"model":null,"supply_v":null,"power_w":null,"pressure_kpa":null,"ip":null}'),
]


def messages_for(source: str, variant: str):
    if variant == "zero-shot":
        return [{"role": "system", "content": PROMPT}, {"role": "user", "content": source}]
    if variant != "few-shot":
        raise ValueError(f"Unknown prompt: {variant}")
    messages = [{"role": "system", "content": FEW_SHOT}]
    for note, answer in EXAMPLES:
        messages.extend([{"role": "user", "content": note}, {"role": "assistant", "content": answer}])
    messages.append({"role": "user", "content": source})
    return messages
