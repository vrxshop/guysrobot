# formatters.py
from datetime import datetime
from zoneinfo import ZoneInfo

MSK = ZoneInfo("Europe/Moscow")

def fmt_date(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return dt.astimezone(MSK).strftime("%d.%m.%Y %H:%M")

def fmt_rep_item(row: dict, index: int) -> str:
    sign = "➕" if row["type"] == "plus" else "➖"
    lines = [
        f"{sign} #{row['id']} • {fmt_date(row['created_at'])}",
        f"👤 От: @{row['from_username']}" if row["from_username"] else f"👤 От: {row['from_id']}",
        f"💵 Сумма: {float(row['amount']):.2f}$",
    ]
    if row.get("comment"):
        lines.append(f"💬 Комментарий: {row['comment']}")
    lines.append(f"🔗 Ссылка: {row['proof_link']}")
    return "\n".join(lines)
    
MONTHS_RU = ["янв", "фев", "мар", "апр", "мая", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]

def fmt_date_short(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(MSK)
    return f"{dt.day} {MONTHS_RU[dt.month-1]}. {dt.year}г."