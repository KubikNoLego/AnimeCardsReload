from html import escape

from animecards.backend.services.shopservice import ShopService
from animecards.database.models.items import Item


def daily_shop_text(items: list[tuple[Item, bool]]) -> str:
    lines = [
        "📅 <b>Ежедневный магазин</b>",
        f"⏳ Обновление через {ShopService.get_time_until_next_update()}",
        "",
    ]
    if not items:
        lines.append("Сейчас в магазине нет доступных предметов.")
        return "\n".join(lines)

    for item, purchased in items:
        lines.append(f"<b>{escape(item.name)}</b> — {item.price} ¥")
        if item.description:
            lines.append(f"<blockquote>{escape(item.description)}</blockquote>")
        if purchased:
            lines.append("<i>Уже куплено сегодня</i>")
        lines.append("")

    return "\n".join(lines).rstrip()
