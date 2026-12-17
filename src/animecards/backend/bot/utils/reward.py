from collections import defaultdict
from collections.abc import Mapping
from html import escape

from animecards.schemas.promo import CardReward, ItemReward, PromoReward, YenReward


def format_rewards(
    reward: PromoReward,
    *,
    card_names: Mapping[int, str] | None = None,
    item_names: Mapping[str, str] | None = None,
) -> str:
    """Форматирует награды промокода для отображения в Telegram."""
    card_names = card_names or {}
    item_names = item_names or {}

    yen = 0
    cards: dict[int, int] = defaultdict(int)
    items: dict[str, int] = defaultdict(int)

    for item in reward.rewards:
        match item:
            case YenReward():
                yen += item.amount

            case CardReward():
                cards[item.card_id] += 1

            case ItemReward():
                items[item.code] += item.amount

    lines: list[str] = []

    if yen:
        lines.append(f"💴 <b>{yen:,}</b> йен".replace(",", " "))

    for card_id, amount in cards.items():
        name = escape(card_names.get(card_id, f"Карта #{card_id}"))
        quantity = f" × {amount}" if amount > 1 else ""
        lines.append(f"🃏 {name}{quantity}")

    for code, amount in items.items():
        name = escape(item_names.get(code, code.replace("_", " ").capitalize()))
        lines.append(f"{name} × {amount}  шт.")

    return "\n".join(lines) if lines else "Нет наград"
