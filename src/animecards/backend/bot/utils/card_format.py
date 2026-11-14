
from animecards.database.models.cards import Card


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