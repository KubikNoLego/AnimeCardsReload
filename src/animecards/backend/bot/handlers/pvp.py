import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from pydantic import ValidationError

from animecards.backend.bot.keyboards.data.pagination import (
    SeasonalCardSelectCallback,
)
from animecards.backend.bot.keyboards.data.pvp import PvpCallback
from animecards.backend.bot.keyboards.pvp import arena_kb, deck_kb, queue_kb
from animecards.backend.bot.messages import pvp
from animecards.backend.bot.pagination import get_pagination_target
from animecards.backend.bot.services.pvp import PvPNotifier
from animecards.backend.exceptions import (
    AlreadyInQueueError,
    EmptyDeckError,
    NoActiveSeasonError,
    NotInQueueError,
    PvPError,
)
from animecards.backend.services.pvpservice import (
    PVP_CONFIG,
    PvPDeckService,
    PvPMatchmakingService,
    PvPSeasonService,
)

logger = logging.getLogger(__name__)

router = Router()

# Кнопка главного меню может приходить с ведущим пробелом — матчим оба варианта.
ARENA_BUTTONS = ("⚔️ Арена", " ⚔️ Арена")


async def _safe_edit(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Редактирует сообщение бота или отвечает новым.

    «message is not modified» молча пропускается; сообщения пользователей
    (например, нажатие reply-кнопки «⚔️ Арена») не редактируются Telegram,
    поэтому при такой ошибке отправляется ответное сообщение.
    """
    try:
        await message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return
        await message.answer(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )


async def _render_arena(
    message: Message,
    user_id: int,
    *,
    pvp_deck_service: PvPDeckService,
    pvp_season_service: PvPSeasonService,
    pvp_matchmaking_service: PvPMatchmakingService,
) -> None:
    decks = await pvp_deck_service.get_deck(user_id)
    wins = await pvp_season_service.get_user_wins(user_id)
    season = await pvp_season_service.get_active_season()
    in_queue = await pvp_matchmaking_service.is_in_queue(user_id)

    deck_value = sum(
        slot.usercard.card.price(slot.usercard.shiny)
        for slot in decks
        if slot.usercard is not None and slot.usercard.card is not None
    )
    filled = sum(1 for slot in decks if slot.usercard is not None)

    season_line = (
        pvp.SEASON_LINE.format(name=season.name)
        if season is not None
        else pvp.NO_SEASON_LINE
    )
    queue_status = pvp.QUEUE_WAITING if in_queue else pvp.QUEUE_IDLE

    await _safe_edit(
        message,
        pvp.ARENA.format(
            season_line=season_line,
            wins=wins,
            deck_value=pvp.format_yen(deck_value),
            filled=filled,
            total=len(decks),
            queue_status=queue_status,
        ),
        arena_kb(in_queue),
    )


async def _render_deck(
    message: Message,
    user_id: int,
    *,
    pvp_deck_service: PvPDeckService,
    pvp_matchmaking_service: PvPMatchmakingService,
) -> None:
    decks = await pvp_deck_service.get_deck(user_id)
    in_queue = await pvp_matchmaking_service.is_in_queue(user_id)
    text = pvp.format_deck(decks)
    kb = deck_kb(decks, in_queue)

    if message.photo:
        # Возврат из пагинации выбора карт (фото): убираем фото и
        # отправляем колоду новым сообщением.
        await message.answer(text, parse_mode="HTML", reply_markup=kb)
        await message.delete()
    else:
        await _safe_edit(message, text, kb)


@router.message(F.text.in_(ARENA_BUTTONS))
async def arena_menu(
    message: Message,
    pvp_deck_service: PvPDeckService,
    pvp_season_service: PvPSeasonService,
    pvp_matchmaking_service: PvPMatchmakingService,
):
    await _render_arena(
        message,
        message.from_user.id,
        pvp_deck_service=pvp_deck_service,
        pvp_season_service=pvp_season_service,
        pvp_matchmaking_service=pvp_matchmaking_service,
    )


@router.callback_query(PvpCallback.filter())
async def pvp_callback(
    callback: CallbackQuery,
    callback_data: PvpCallback,
    bot: Bot,
    pvp_deck_service: PvPDeckService,
    pvp_season_service: PvPSeasonService,
    pvp_matchmaking_service: PvPMatchmakingService,
):
    user_id = callback.from_user.id
    action = callback_data.action

    message = callback.message
    if not isinstance(message, Message):
        await callback.answer()
        return

    if action == "menu":
        await _render_arena(
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_season_service=pvp_season_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
        )
        await callback.answer()
        return

    if action == "deck":
        await _render_deck(
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
        )
        await callback.answer()
        return

    if action == "clear":
        if callback_data.rarity_id is None:
            await callback.answer()
            return

        await pvp_deck_service.clear_slot(user_id, callback_data.rarity_id)
        await _render_deck(
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
        )
        await callback.answer("Слот очищен")
        return

    if action == "search":
        await _handle_search(
            callback,
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
            bot=bot,
        )
        return

    if action == "cancel":
        try:
            await pvp_matchmaking_service.cancel(user_id)
        except NotInQueueError:
            await callback.answer("Ты не состоишь в поиске", show_alert=True)
            return

        await _render_arena(
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_season_service=pvp_season_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
        )
        await callback.answer("Поиск отменён")
        return

    if action == "leaderboard":
        await _handle_leaderboard(
            message, user_id, pvp_season_service=pvp_season_service
        )
        await callback.answer()
        return

    if action == "rewards":
        await _handle_rewards(message, user_id, pvp_season_service=pvp_season_service)
        await callback.answer()
        return

    await callback.answer()


async def _handle_search(
    callback: CallbackQuery,
    message: Message,
    user_id: int,
    *,
    pvp_deck_service: PvPDeckService,
    pvp_matchmaking_service: PvPMatchmakingService,
    bot: Bot,
) -> None:
    try:
        result = await pvp_matchmaking_service.enqueue(user_id)
    except NoActiveSeasonError:
        await callback.answer(pvp.NO_SEASON_LINE, show_alert=True)
        return
    except EmptyDeckError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    except AlreadyInQueueError:
        await callback.answer("Ты уже в поиске соперника", show_alert=True)
        return
    except PvPError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    if result.match is not None:
        # Соперник нашёлся сразу: матч сыгран, уведомляем обоих игроков.
        await PvPNotifier(bot).send_match_result(result.match)
        await _render_deck(
            message,
            user_id,
            pvp_deck_service=pvp_deck_service,
            pvp_matchmaking_service=pvp_matchmaking_service,
        )
        await callback.answer("Матч сыгран! Результат отправлен сообщением")
        return

    deck_value = await pvp_deck_service.deck_value(user_id)
    await _safe_edit(
        message,
        pvp.SEARCHING.format(deck_value=pvp.format_yen(deck_value)),
        queue_kb(),
    )
    await callback.answer("Ищем соперника...")


async def _handle_leaderboard(
    message: Message,
    user_id: int,
    *,
    pvp_season_service: PvPSeasonService,
) -> None:
    season = await pvp_season_service.get_active_season()
    season_id = season.id if season is not None else None

    if season_id is None:
        completed = await pvp_season_service.get_latest_completed_season()
        season_id = completed[0].id if completed is not None else None

    if season_id is None:
        await _safe_edit(message, pvp.LEADERBOARD_EMPTY)
        return

    season_name = season.name if season is not None else "прошедшего сезона"

    placed = await pvp_season_service.get_leaderboard(
        season_id,
        limit=PVP_CONFIG.rewards.leaderboard_size,
    )
    user_place = await pvp_season_service.get_user_place(season_id, user_id)

    if placed:
        lines = "\n".join(
            pvp.LEADERBOARD_LINE.format(
                place=place,
                name=entry.user.name if entry.user is not None else "?",
                wins=entry.wins,
            )
            for entry, place in placed
        )
    else:
        lines = pvp.LEADERBOARD_EMPTY

    if user_place is not None:
        place, wins = user_place
        footer = f"🎖 Твоё место: <b>{place}</b> ({wins} побед)"
    else:
        footer = "🎖 Ты пока не одержал побед в этом сезоне"

    await _safe_edit(
        message,
        pvp.LEADERBOARD.format(season=season_name, lines=lines, footer=footer),
    )


async def _handle_rewards(
    message: Message,
    user_id: int,
    *,
    pvp_season_service: PvPSeasonService,
) -> None:
    completed = await pvp_season_service.get_latest_completed_season()

    if completed is None:
        season = await pvp_season_service.get_active_season()
        if season is not None:
            await _safe_edit(message, pvp.REWARDS_NOT_FINISHED)
        else:
            await _safe_edit(message, pvp.REWARDS_NONE)
        return

    season, results = completed

    await _safe_edit(
        message,
        pvp.format_season_rewards(
            season.name,
            results,
            user_id,
            PVP_CONFIG.rewards.leaderboard_size,
        ),
    )


@router.callback_query(SeasonalCardSelectCallback.filter())
async def select_seasonal_card(
    callback: CallbackQuery,
    callback_data: SeasonalCardSelectCallback,
    state: FSMContext,
    pvp_deck_service: PvPDeckService,
):
    """Выбор карты для PvP-колоды со страницы пагинации сезонных карт.

    Слот определяется редкостью карты; карта ставится в соответствующий
    слот, заменяя прежнюю.
    """
    user_id = callback.from_user.id

    target = get_pagination_target("seasonalcards")
    if target is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return

    try:
        filters = await target.load_state(await state.get_data())
    except ValidationError:
        await callback.answer("Ошибка параметров инвентаря", show_alert=True)
        return

    filters.page = callback_data.page
    entries = await target.fetch(user_id, filters)

    if not entries:
        await callback.answer("Карта не найдена", show_alert=True)
        return

    usercard = entries[0]

    try:
        await pvp_deck_service.set_card(user_id, usercard.id)
    except PvPError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    card_name = usercard.card.name if usercard.card is not None else "?"
    rarity_name = usercard.card.rarity.name if usercard.card is not None else "?"

    logger.info(
        "PvP-колода: выбрана карта user=%s usercard_id=%s rarity=%r",
        user_id,
        usercard.id,
        rarity_name,
    )
    await callback.answer(f"Карта «{card_name}» → слот {rarity_name}")
