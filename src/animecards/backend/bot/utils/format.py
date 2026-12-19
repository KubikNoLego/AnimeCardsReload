from collections import Counter
from html import escape

from animecards.backend.services.gachaservice import CardsResult, GachaConfig
from animecards.database.models import BannerPity
from animecards.database.models.cards import Card
from animecards.schemas.titles import TitleBuffs


def format_pity(pity: BannerPity, config: GachaConfig):
    pities_text = ""
    pities_text += f"<b>S {pity.s} / {config.pity_s}</b>"
    pities_text += f"\n<b>SR {pity.sr} / {config.pity_sr}</b>"
    pities_text += f"\n<b>SSR {pity.ssr} / {config.pity_ssr}</b>"
    return pities_text


def format_cards_to_lines(cards: CardsResult):

    # Считаем именно CardsResult: его __iter__ отдаёт пары (card, shiny),
    # а итерация по .cards раскладывает pydantic-модели как (имя_поля, значение).
    counter = Counter(cards)

    lines = []

    for (card, shiny), amount in counter.items():
        line = f"{card.rarity.name}"
        line += f" {card.name}"
        line += " (✨ Shiny)" if shiny else ""

        if amount > 1:
            line += f" x{amount}"

        lines.append(line)

    return "\n".join(lines)


def format_card(card: Card, shiny: bool):
    if not card.has_shiny and shiny:
        raise ValueError(f"Карта {card.id} не имеет шайни версии")

    text = (
        f"<b>{card.name}</b>\n"
        f"\n"
        f"🌐 Вселенная: <i>{card.verse.pretty_name}</i>\n"
        f"🎨 Редкость: <b>{card.rarity.name}</b>\n"
        f"💰 Ценность: <b>{card.price(shiny)}</b> ¥\n"
        f"🗂️ Тип: <i>{card.card_type.value}</i>\n"
    )
    return text if not shiny else text + "✨ Shiny"


def format_ability_status(card: Card, shiny: bool) -> str | None:
    """Строка статуса умения карты для отображения.

    ``None`` — у карты нет умения. Иначе — название умения со статусом
    активно (✨) или заблокировано до shiny (🔒): умение PvP-карт
    открывается только на shiny-экземпляре, если карта может быть shiny.
    """
    ability = card.ability
    if ability is None:
        return None

    name = escape(ability.name)
    if card.is_ability_available(shiny):
        return f"✨ <b>Способность:</b> {name}"
    return f"🔒 <b>Способность:</b> {name} (откроется на shiny)"


def format_title_buffs(buffs: TitleBuffs) -> str:
    lines: list[str] = []
    if buffs.time_skip:
        lines.append(
            f"⌛ Бонус на время открытия: {'+' if buffs.time_skip >= 0 else '-'}{abs(round(buffs.time_skip, 3))} мин."
        )
    if buffs.yen_boost:
        lines.append(
            f"💰 Бонус к йенам: {'+' if buffs.yen_boost >= 0 else '-'}{int(buffs.yen_boost * 100)}%"
        )
    if buffs.luck_boost:
        lines.append(
            f"🍀 Бонус к удаче: {'+' if buffs.luck_boost >= 0 else '-'}{int(buffs.luck_boost * 100)}%"
        )
    if buffs.shiny_boost:
        lines.append(
            f"✨ Бонус к шайни: {'+' if buffs.shiny_boost >= 0 else '-'}{int(buffs.shiny_boost * 100)}%"
        )
    return "\n".join(lines) if lines else "Нет активных бонусов"
