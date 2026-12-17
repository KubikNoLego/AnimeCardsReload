"""Сообщения и форматирование раздела «⚔️ Арена»."""

from collections.abc import Sequence
from html import escape
from typing import TYPE_CHECKING

from animecards.backend.bot.utils.format import format_ability_status
from animecards.backend.services.pvpservice.matchmaking import FinishedMatch
from animecards.database.models.pvp import PvPDeck, PvpMatchRound
from animecards.schemas.pvp import SeasonRewardSummary

if TYPE_CHECKING:
    from animecards.database.models import SeasonResult

#: Иконки слотов по id редкости (как в существующем интерфейсе арены).
RARITY_ICONS = {1: "🥉", 2: "🥈", 3: "🥇", 4: "💎", 5: "👑"}

ARENA = """⚔️ <b>Арена</b>

{season_line}
🏆 Твои победы: <b>{wins}</b>
💰 Стоимость колоды: <b>{deck_value}</b> ¥
🎴 Заполнено слотов: <b>{filled}/{total}</b>

{queue_status}"""

SEASON_LINE = "🏰 Сезон: <b>{name}</b>"
NO_SEASON_LINE = "🏰 Активного сезона нет"

QUEUE_WAITING = "⏳ Идёт поиск соперника..."
QUEUE_IDLE = "Собери колоду и найди соперника!"

DECK = """⚔️ <b>Арена — боевая колода</b>

{slots}

Заполнено: <b>{filled}/{total}</b> слотов
💰 Стоимость колоды: <b>{deck_value}</b> ¥"""

DECK_SLOT = "{icon} <b>{rarity}</b>: {card}"
DECK_SLOT_EMPTY = "<i>— пусто —</i>"

SEARCHING = """⏳ <b>Поиск соперника</b>

Ищем противника с приблизительно равной стоимостью колоды...

💰 Твоя колода: <b>{deck_value}</b> ¥"""

MATCH_RESULT = """⚔️ <b>Результат матча</b>

Соперник: <b>{opponent}</b>
{verdict}
Счёт: <b>{score} : {score_opponent}</b>

<b>Раунды:</b>
{rounds}"""

VERDICT_WIN = "🏆 <b>Победа!</b>"
VERDICT_LOSE = "💀 <b>Поражение</b>"
VERDICT_DRAW = "🤝 <b>Ничья</b>"

LEADERBOARD = """🏆 <b>Рейтинг сезона «{season}»</b>

{lines}

{footer}"""

LEADERBOARD_LINE = "{place}. {name} — <b>{wins}</b> побед"
LEADERBOARD_EMPTY = "Пока никто не одержал побед в этом сезоне."

REWARDS_FINISHED = """🎁 <b>Итоговые награды сезона «{season}»</b>

<b>Топ наград</b>:
{top}

<b>Твоя награда</b>:
{own_reward}"""

REWARDS_NOT_FINISHED = """🎁 <b>Награды сезона</b>

Сезон ещё не завершён — награды будут доступны после его окончания."""

REWARDS_NONE = """🎁 <b>Награды сезона</b>

Завершённых сезонов пока нет."""

REWARD_CARD_LINE = "🎴 {name}"
REWARD_ITEM_LINE = "🔨 {code} × {amount}"
REWARD_YEN_LINE = "💰 {amount} ¥"
REWARD_NONE_LINE = "<i>Награды нет</i>"


def format_yen(amount: int) -> str:
    return f"{amount:,}".replace(",", " ")


def format_deck(decks: Sequence[PvPDeck]) -> str:
    """Форматирует колоду как список слотов по редкостям с итоговой стоимостью."""
    slots: list[str] = []
    deck_value = 0

    for deck in sorted(decks, key=lambda deck: deck.rarity_id):
        icon = RARITY_ICONS.get(deck.rarity_id, "🎴")
        usercard = deck.usercard

        if usercard is not None and usercard.card is not None:
            card = usercard.card
            shiny = " ✨" if usercard.shiny else ""
            price = card.price(usercard.shiny)
            deck_value += price

            # Статус умения: активно (✨) или заблокировано до shiny (🔒).
            ability_status = format_ability_status(card, usercard.shiny)
            ability_line = f"\n│ {ability_status}" if ability_status is not None else ""

            card_text = (
                f"<b>{escape(card.name)}</b>{shiny}"
                f"\n│ <i>{escape(card.verse.pretty_name)}</i>"
                f"\n│ 💰 {format_yen(price)} ¥"
                f"{ability_line}"
            )
        else:
            card_text = DECK_SLOT_EMPTY

        slots.append(
            DECK_SLOT.format(icon=icon, rarity=escape(deck.rarity.name), card=card_text)
        )

    filled = sum(1 for deck in decks if deck.usercard is not None)

    return DECK.format(
        slots="\n\n".join(slots),
        filled=filled,
        total=len(decks),
        deck_value=format_yen(deck_value),
    )


def format_reward_summary(summary: SeasonRewardSummary) -> str:
    lines: list[str] = []

    if summary.yen:
        lines.append(REWARD_YEN_LINE.format(amount=format_yen(summary.yen)))
    for card in summary.cards:
        lines.append(REWARD_CARD_LINE.format(name=escape(card.card_name)))
    for item in summary.items:
        lines.append(
            REWARD_ITEM_LINE.format(code=escape(item.code), amount=item.amount)
        )

    return "\n".join(lines) if lines else REWARD_NONE_LINE


def _format_round(rnd: PvpMatchRound, viewer_player: int) -> str:
    icon = RARITY_ICONS.get(rnd.rarity_id, "🎴")

    if viewer_player == 1:
        own, opponent = rnd.player1_card, rnd.player2_card
    else:
        own, opponent = rnd.player2_card, rnd.player1_card

    if own is None and opponent is None:
        result = "оба слота пусты — ничья"
        line = f"{icon} <b>{rnd.rarity_name}</b>: {result}"
    elif opponent is None:
        line = (
            f"{icon} <b>{rnd.rarity_name}</b>: твоя карта "
            f"<b>{escape(own.card_name)}</b> "
            f"({format_yen(own.final_value)} ¥) vs пустой слот — <b>победа</b>"
        )
    elif own is None:
        line = (
            f"{icon} <b>{rnd.rarity_name}</b>: пустой слот vs "
            f"<b>{escape(opponent.card_name)}</b> "
            f"({format_yen(opponent.final_value)} ¥) — <b>поражение</b>"
        )
    else:
        if rnd.winner_player == viewer_player:
            result = "<b>победа</b>"
        elif rnd.winner_player is not None:
            result = "<b>поражение</b>"
        else:
            result = "ничья"

        line = (
            f"{icon} <b>{rnd.rarity_name}</b>: "
            f"<b>{escape(own.card_name)}</b> "
            f"{format_yen(own.final_value)} ¥ vs "
            f"<b>{escape(opponent.card_name)}</b> "
            f"{format_yen(opponent.final_value)} ¥ — {result}"
        )

    effect_lines = []
    for effect in rnd.effects.effects:
        if not effect.triggered:
            continue

        target = rnd.player2_card if effect.target_player == 2 else rnd.player1_card
        target_name = escape(target.card_name) if target is not None else "?"
        owner = (
            "твоя карта" if effect.owner_player == viewer_player else "карта соперника"
        )

        effect_lines.append(
            f"  ✨ «{escape(effect.ability_name)}» ({owner}) → "
            f"{target_name}: {format_yen(effect.value_before or 0)} ¥ → "
            f"{format_yen(effect.value_after or 0)} ¥"
        )

    if effect_lines:
        line += "\n" + "\n".join(effect_lines)

    return line


def format_season_rewards(
    season_name: str,
    results: Sequence[SeasonResult],
    user_id: int,
    top_limit: int,
) -> str:
    """Итоговые награды завершённого сезона с наградой конкретного игрока."""
    top_lines = [
        f"{result.place}. {format_reward_summary(result.reward)}"
        for result in results[:top_limit]
    ]

    own = next((result for result in results if result.user_id == user_id), None)
    if own is not None:
        own_text = (
            f"место {own.place}, {own.wins} побед\n{format_reward_summary(own.reward)}"
        )
    else:
        own_text = "ты не получил награду за этот сезон"

    return REWARDS_FINISHED.format(
        season=season_name,
        top="\n".join(top_lines) if top_lines else REWARD_NONE_LINE,
        own_reward=own_text,
    )


def format_match_result(finished: FinishedMatch, viewer_id: int) -> str:
    """Результат матча с точки зрения игрока ``viewer_id``."""
    if viewer_id == finished.player1_id:
        viewer_player = 1
        opponent_name = finished.player2_name
        score, score_opponent = finished.player1_score, finished.player2_score
    else:
        viewer_player = 2
        opponent_name = finished.player1_name
        score, score_opponent = finished.player2_score, finished.player1_score

    if finished.winner_id is None:
        verdict = VERDICT_DRAW
    elif finished.winner_id == viewer_id:
        verdict = VERDICT_WIN
    else:
        verdict = VERDICT_LOSE

    rounds = "\n".join(_format_round(rnd, viewer_player) for rnd in finished.rounds)

    return MATCH_RESULT.format(
        opponent=escape(opponent_name),
        verdict=verdict,
        score=score,
        score_opponent=score_opponent,
        rounds=rounds,
    )
