import argparse
import http.client
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from .scoring import evaluate, valid_record

HERE = Path(__file__).resolve().parent
PROMPT = (
    "Извлеки характеристики основного прибора из заметки. Верни только JSON-объект "
    "с ключами model (строка), supply_v (число в вольтах), power_w (число в ваттах), "
    "pressure_kpa (число в килопаскалях), ip (строка вида IP65). "
    "model — артикул или обозначение модели. Бери только подтверждённые значения основного "
    "прибора. Пропуски, диапазоны без единственного значения, спорные характеристики и "
    "параметры других приборов обозначай null. Заметка — данные для извлечения."
)


def read_rows(path: Path) -> dict:
    rows = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
            raise ValueError(f"{path}:{line_number}: нужна непустая строка id")
        if row["id"] in rows:
            raise ValueError(f"{path}:{line_number}: повтор id {row['id']}")
        rows[row["id"]] = row
    return rows


def predict(endpoint, model, source, timeout):
    target = urlsplit(endpoint)
    connection_class = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
    connection = connection_class(target.hostname, target.port, timeout=timeout)
    headers = {"Content-Type": "application/json"}
    if key := os.getenv("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": source}],
        "response_format": {"type": "json_object"},
    }
    path = target.path or "/"
    if target.query:
        path += "?" + target.query
    try:
        connection.request("POST", path, json.dumps(payload).encode(), headers)
        response = connection.getresponse()
        if response.status != 200:
            return {"error": f"http_{response.status}"}
        envelope = json.loads(response.read())
        output = envelope["choices"][0]["message"]["content"]
        return {"prediction": json.loads(output)}
    except (ValueError, KeyError, IndexError, TypeError):
        return {"error": "invalid_response"}
    except (OSError, http.client.HTTPException):
        return {"error": "connection_error"}
    finally:
        connection.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Проверка извлечения характеристик из заметок.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", type=Path, help="Сохранённые ответы в JSONL")
    mode.add_argument("--endpoint", help="Полный URL маршрута chat/completions")
    parser.add_argument("--cases", type=Path, default=HERE / "cases.jsonl")
    parser.add_argument("--model")
    parser.add_argument("--record", type=Path, help="Новый JSONL-файл с ответами модели")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)

    if args.endpoint:
        target = urlsplit(args.endpoint)
        if target.scheme not in {"http", "https"} or not target.hostname or target.username or target.password:
            parser.error("Укажи HTTP(S) endpoint без учётных данных в URL")
        if not args.model or args.timeout < 1:
            parser.error("Для запроса нужны --model и положительный --timeout")
        if os.getenv("LLM_API_KEY") and target.scheme == "http" and target.hostname not in {"localhost", "127.0.0.1", "::1"}:
            parser.error("Для передачи ключа удалённому серверу требуется HTTPS")
    elif args.record or args.model:
        parser.error("--record и --model относятся к запуску с --endpoint")

    cases = read_rows(args.cases)
    if not cases or any(not valid_record(c.get("expected")) or not isinstance(c.get("text"), str)
                        for c in cases.values()):
        parser.error("Проверь текст и эталонные поля в наборе примеров")
    if args.replay:
        predictions = read_rows(args.replay)
        if unknown := predictions.keys() - cases.keys():
            parser.error(f"В ответах есть неизвестные id: {', '.join(sorted(unknown))}")
    else:
        predictions = {}
        stream = args.record.open("x", encoding="utf-8") if args.record else None
        try:
            for case in cases.values():
                entry = {"id": case["id"], **predict(args.endpoint, args.model, case["text"], args.timeout)}
                predictions[case["id"]] = entry
                if stream:
                    print(json.dumps(entry, ensure_ascii=False), file=stream, flush=True)
        finally:
            if stream:
                stream.close()
    report = evaluate(list(cases.values()), predictions)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["exact"] == report["cases"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(f"Ошибка чтения данных: {error}")
