import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
TEMPLATES_DIR = PROJECT_DIR / "templates"
OUTPUT_DIR = PROJECT_DIR / "output"


def list_files(directory: Path, suffixes: tuple[str, ...]) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        (path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in suffixes),
        key=lambda path: path.name.lower(),
    )


def choose_file(title: str, files: list[Path]) -> Path:
    if not files:
        raise ValueError(f"{title}: подходящих файлов не найдено")

    print(f"\n{title}:")
    for number, path in enumerate(files, 1):
        print(f"  {number}. {path.name}")

    while True:
        choice = input("Выберите номер: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(files):
            return files[int(choice) - 1]
        print("Некорректный номер. Попробуйте снова.")


def find_invoice_field(record: dict[str, Any]) -> str:
    for key in ("invoice_id", "check_id", "id"):
        if key in record and record[key] is not None:
            return str(record[key])
    raise ValueError("Запись не содержит invoice_id/check_id/id")


def flatten_party(record: dict[str, Any], party: str) -> dict[str, Any]:
    value = record.get(party)
    if isinstance(value, dict):
        return {
            party: value.get("name", ""),
            f"{party}_inn": value.get("inn", ""),
            f"{party}_address": value.get("address", ""),
        }
    return {
        party: value or "",
        f"{party}_inn": record.get(f"{party}_inn", ""),
        f"{party}_address": record.get(f"{party}_address", ""),
    }


def number_value(value: Any, default: float = 0) -> float:
    try:
        if isinstance(value, str):
            value = value.replace(",", ".").replace(" ", "")
        return float(value)
    except (TypeError, ValueError):
        return default


def format_number(value: float) -> str:
    if float(value).is_integer():
        return f"{value:,.0f}".replace(",", " ")
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ")


def prepare_items(items: list[dict[str, Any]], name_keys: tuple[str, ...] = ("name",)) -> list[dict[str, Any]]:
    prepared = []
    for item in items:
        name = next((item.get(key) for key in name_keys if item.get(key) not in (None, "")), "")
        qty = number_value(item.get("qty", item.get("quantity", 1)))
        price = number_value(item.get("price", item.get("unit_price", 0)))
        prepared.append(
            {
                "name": name,
                "qty": qty,
                "qty_fmt": format_number(qty),
                "unit": item.get("unit", ""),
                "price": price,
                "price_fmt": format_number(price),
                "total": qty * price,
                "total_fmt": format_number(qty * price),
            }
        )
    return prepared


def read_csv(path: Path) -> list[dict[str, Any]]:
    frame = pd.read_csv(path, dtype={"invoice_id": "string"}).fillna("")
    records: dict[str, dict[str, Any]] = {}
    for row in frame.to_dict(orient="records"):
        invoice_id = str(row.get("invoice_id", "")).strip()
        if not invoice_id:
            continue
        record = records.setdefault(
            invoice_id,
            {
                "invoice_id": invoice_id,
                "date": row.get("date", ""),
                "comment": row.get("comment", ""),
            },
        )
        record.update(flatten_party(row, "seller"))
        record.update(flatten_party(row, "buyer"))
        record.setdefault("items", [])
        record["items"].append(
            {
                "name": row.get("item_name", row.get("name", "")),
                "qty": row.get("qty", row.get("quantity", 1)),
                "unit": row.get("unit", ""),
                "price": row.get("price", row.get("unit_price", 0)),
            }
        )
    return list(records.values())


def read_json(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if isinstance(payload, dict):
        for key in ("invoices", "checks", "data", "records"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            payload = [payload]
    if not isinstance(payload, list):
        raise ValueError("JSON должен содержать объект или список записей")
    return payload


def prepare_record(record: dict[str, Any]) -> dict[str, Any]:
    prepared = dict(record)
    prepared.update(flatten_party(record, "seller"))
    prepared.update(flatten_party(record, "buyer"))

    invoice_id = find_invoice_field(record)
    prepared["invoice_id"] = invoice_id
    items = record.get("items", [])
    if not isinstance(items, list):
        items = []
    prepared["items"] = prepare_items(items)
    total = sum(number_value(item["total"]) for item in prepared["items"])
    prepared["total"] = total
    prepared["total_fmt"] = format_number(total)
    return prepared


def read_data(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        records = read_csv(path)
    elif path.suffix.lower() == ".json":
        records = read_json(path)
    else:
        raise ValueError(f"Неподдерживаемый формат файла: {path.name}")
    return [prepare_record(record) for record in records]


def choose_invoice(records: list[dict[str, Any]]) -> dict[str, Any]:
    ids = []
    for record in records:
        invoice_id = str(record["invoice_id"])
        if invoice_id not in ids:
            ids.append(invoice_id)

    print("\nДоступные invoice/check ID:")
    for number, invoice_id in enumerate(ids, 1):
        print(f"  {number}. {invoice_id}")

    while True:
        choice = input("Выберите invoice/check: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(ids):
            selected = ids[int(choice) - 1]
            return next(record for record in records if str(record["invoice_id"]) == selected)
        print("Некорректный номер. Попробуйте снова.")


def safe_filename(invoice_id: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", invoice_id).strip()
    return name or "document"


def open_file(path: Path) -> None:
    system = platform.system()
    try:
        if system == "Windows":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif system == "Darwin":
            subprocess.run(["open", str(path)], check=False)
        else:
            subprocess.run(["xdg-open", str(path)], check=False)
    except OSError as error:
        print(f"Не удалось открыть PDF автоматически: {error}")


def main() -> int:
    try:
        data_files = list_files(DATA_DIR, (".csv", ".json"))
        templates = list_files(TEMPLATES_DIR, (".html", ".htm"))

        print("Доступные файлы данных:")
        if data_files:
            for path in data_files:
                print(f"  - {path.name}")
        else:
            print("  нет CSV/JSON файлов")

        print("\nДоступные HTML-шаблоны:")
        if templates:
            for path in templates:
                print(f"  - {path.name}")
        else:
            print("  нет HTML-шаблонов")

        data_path = choose_file("Выбор файла данных", data_files)
        template_path = choose_file("Выбор HTML-шаблона", templates)

        records = read_data(data_path)
        if not records:
            raise ValueError("Файл данных не содержит записей")
        record = choose_invoice(records)

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        environment = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=False,
        )
        rendered = environment.get_template(template_path.name).render(**record)
        pdf_path = OUTPUT_DIR / f"{safe_filename(str(record['invoice_id']))}.pdf"
        HTML(string=rendered, base_url=str(TEMPLATES_DIR)).write_pdf(str(pdf_path))

        print(f"\nPDF создан: {pdf_path}")
        open_file(pdf_path)
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError, pd.errors.ParserError) as error:
        print(f"\nОшибка: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
