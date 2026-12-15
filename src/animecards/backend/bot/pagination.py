"""Реестр целей пагинации.

Чтобы добавить новую пагинируемую цель:

1. Создайте модель состояния, унаследовавшись от
   :class:`~animecards.backend.bot.models.pagination.PaginationState`.
2. Создайте подкласс ``PaginationTarget`` и реализуйте методы ``count``,
   ``fetch`` и ``render`` (при необходимости — метаданные сортировки
   и фильтров через ``sort_options``/``filter_options``/``toggle_options``,
   кнопку выбора над пагинацией — через ``select_button``/``select_label``).
3. Зарегистрируйте цель через :func:`register_pagination_target`
   или добавьте её в :func:`register_default_targets`.

Навигация, сортировка и сброс фильтров обрабатываются обобщённо в
``animecards.backend.bot.handlers.pagination`` и работают с любой
зарегистрированной целью без изменений в хендлерах.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from typing import Any, ClassVar, Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    InputMediaPhoto,
)

from animecards.backend.bot.keyboards.data.pagination import (
    PaginationSelectCallback,
    SeasonalCardSelectCallback,
)
from animecards.backend.bot.keyboards.data.pvp import PvpCallback
from animecards.backend.bot.models.pagination import (
    ItemState,
    PaginationState,
    SeasonalCardState,
    TitleState,
    UserCardState,
)
from animecards.backend.bot.utils.format import (
    format_ability_status,
    format_title_buffs,
)
from animecards.backend.services.inventoryservice import InventoryService


@dataclass(frozen=True, slots=True)
class SortOption:
    """Одно значение поля ``sort_by``."""

    value: str
    label: str


@dataclass(frozen=True, slots=True)
class FilterOption:
    """Фильтр с выпадающим списком выбора (редкость, вселенная и т.п.)."""

    field: Literal["rarity", "verse"]
    label: str


@dataclass(frozen=True, slots=True)
class ToggleOption:
    """Булев фильтр-переключатель (например, «только shiny»).

    ``field`` — имя булева поля в модели состояния цели; оно же передаётся
    в ``PaginationSortChangeCallback.field``.
    """

    field: str
    label: str


@dataclass(slots=True)
class RenderContext:
    """Всё, что нужно цели для отрисовки одной страницы."""

    callback: CallbackQuery
    user_id: int
    state: PaginationState
    entries: Sequence[Any]
    total: int
    total_pages: int
    reply_markup: InlineKeyboardMarkup


class PaginationTarget[S: PaginationState](ABC):
    """Один пагинируемый список (категория инвентаря)."""

    category: ClassVar[str]
    title: ClassVar[str]
    menu_label: ClassVar[str] = ""
    state_model: ClassVar[type[S]]
    select_label: ClassVar[str] = "🏷 Выбрать"
    show_in_menu: ClassVar[bool] = True

    @abstractmethod
    async def count(self, user_id: int, state: S) -> int:
        """Общее число записей на всех страницах."""

    @abstractmethod
    async def fetch(self, user_id: int, state: S) -> Sequence[Any]:
        """Записи текущей страницы."""

    @abstractmethod
    async def render(self, context: RenderContext) -> None:
        """Отрисовывает страницу пользователю."""

    def sort_options(self) -> tuple[SortOption, ...]:
        """Доступные значения поля ``sort_by``."""
        return ()

    def filter_options(self) -> tuple[FilterOption, ...]:
        """Фильтры, открывающие список выбора."""
        return ()

    def toggle_options(self) -> tuple[ToggleOption, ...]:
        """Булевые фильтры-переключатели в меню сортировки."""
        return ()

    def select_button(self, page: int) -> CallbackData | None:
        """Callback-данные кнопки выбора над пагинацией.

        ``None`` — кнопка не рисуется. Подклассы переопределяют метод,
        чтобы получить собственную кнопку (со своим коллбэком и хендлером).
        """
        return None

    def page_back_button(self) -> CallbackData | None:
        """Кнопка «Назад» на странице пагинации.

        ``None`` — кнопка не рисуется. Подклассы переопределяют метод,
        чтобы вернуть пользователя на предыдущий экран (например, из
        выбора карт в PvP-колоду — обратно в колоду).
        """
        return None

    async def load_state(self, data: dict[str, Any]) -> S:
        """Восстанавливает состояние из FSM-хранилища."""
        return self.state_model.model_validate(data.get(self.category, {}))

    def default_state(self) -> S:
        """Свежее состояние, используемое при сбросе фильтров."""
        return self.state_model()


_TARGETS: dict[str, PaginationTarget[Any]] = {}


def register_pagination_target(
    target: PaginationTarget[Any],
) -> PaginationTarget[Any]:
    _TARGETS[target.category] = target
    return target


def get_pagination_target(category: str) -> PaginationTarget[Any] | None:
    return _TARGETS.get(category)


def pagination_targets() -> tuple[PaginationTarget[Any], ...]:
    return tuple(_TARGETS.values())


class UserCardsTarget(PaginationTarget[UserCardState]):
    category = "usercards"
    title = "🗃️ Карты"
    menu_label = "🗃️ Карты"
    state_model = UserCardState
    empty_text: ClassVar[str] = "🗃️ Инвентарь карт пуст."

    def __init__(self, inventory_service: InventoryService) -> None:
        self._inventory = inventory_service

    async def count(self, user_id: int, state: UserCardState) -> int:
        return await self._inventory.count_user_cards(user_id, state)

    async def fetch(self, user_id: int, state: UserCardState) -> Sequence[Any]:
        return list(await self._inventory.get_user_cards(user_id, state))

    def sort_options(self) -> tuple[SortOption, ...]:
        return (
            SortOption(value="obtained", label="📅 Дата получения"),
            SortOption(value="quantity", label="📦 Количество"),
        )

    def filter_options(self) -> tuple[FilterOption, ...]:
        return (
            FilterOption(field="rarity", label="🎨 Редкость"),
            FilterOption(field="verse", label="🌐 Вселенная"),
        )

    def toggle_options(self) -> tuple[ToggleOption, ...]:
        return (ToggleOption(field="shiny", label="✨ Только shiny"),)

    async def render(self, context: RenderContext) -> None:
        callback = context.callback

        if not context.entries:
            await callback.message.edit_text(
                self.empty_text,
                reply_markup=context.reply_markup,
            )
            return

        usercard = context.entries[0]
        card = usercard.card

        # Статус умения карты: есть/нет, активно или заблокировано до shiny.
        ability_block = ""
        ability_line = format_ability_status(card, usercard.shiny)
        if ability_line is not None:
            ability_block = f"\n{ability_line}"
            description = card.ability.description if card.ability else ""
            if description:
                ability_block += f"\n<blockquote>{escape(description)}</blockquote>"

        text = f"""<b>{card.name}</b>
💰 Цена: <b>{card.price(usercard.shiny)} ¥</b>
📦 Количество: <i>{usercard.quantity}</i>
🌐 Вселенная: <blockquote>{card.verse.pretty_name}</blockquote>
🎨 Редкость: <b>{card.rarity.name}</b>{ability_block}
"""

        media = InputMediaPhoto(
            media=FSInputFile(card.icon_path(usercard.shiny)),
            caption=text,
            parse_mode="HTML",
        )

        if callback.message.photo:
            await callback.message.edit_media(
                media=media,
                reply_markup=context.reply_markup,
            )
        else:
            await callback.message.answer_photo(
                media.media,
                caption=text,
                parse_mode="HTML",
                reply_markup=context.reply_markup,
            )
            await callback.message.delete()


class TitlesTarget(PaginationTarget[TitleState]):
    category = "titles"
    title = "👑 Титулы"
    menu_label = "👑 Титулы"
    state_model = TitleState

    def __init__(self, inventory_service: InventoryService) -> None:
        self._inventory = inventory_service

    async def count(self, user_id: int, state: TitleState) -> int:
        return await self._inventory.count_user_titles(user_id, state)

    async def fetch(self, user_id: int, state: TitleState) -> Sequence[Any]:
        return list(await self._inventory.get_user_titles(user_id, state))

    def sort_options(self) -> tuple[SortOption, ...]:
        return (
            SortOption(value="rarity", label="💎 Редкость"),
            SortOption(value="obtained", label="📅 Дата получения"),
        )

    def filter_options(self) -> tuple[FilterOption, ...]:
        return (FilterOption(field="rarity", label="🎨 Редкость"),)

    def select_button(self, page: int) -> CallbackData:
        return PaginationSelectCallback(category=self.category, page=page)

    async def render(self, context: RenderContext) -> None:
        if not context.entries:
            await context.callback.message.edit_text(
                "👑 У вас пока нет титулов.",
                reply_markup=context.reply_markup,
            )
            return

        title = context.entries[0].title

        await context.callback.message.edit_text(
            f"👑 Титулы\n<b>{title.name}</b>\n"
            f"<blockquote>{format_title_buffs(title.buffs)}</blockquote>",
            parse_mode="HTML",
            reply_markup=context.reply_markup,
        )


class ItemsTarget(PaginationTarget[ItemState]):
    category = "items"
    title = "🔨 Предметы"
    menu_label = "🔨 Предметы"
    state_model = ItemState

    def __init__(self, inventory_service: InventoryService) -> None:
        self._inventory = inventory_service

    async def count(self, user_id: int, state: ItemState) -> int:
        return await self._inventory.count_user_items(user_id, state)

    async def fetch(self, user_id: int, state: ItemState) -> Sequence[Any]:
        return list(await self._inventory.get_user_items(user_id, state))

    def sort_options(self) -> tuple[SortOption, ...]:
        return (
            SortOption(value="quantity", label="📦 Количество"),
            SortOption(value="obtained", label="📅 Дата получения"),
        )

    async def render(self, context: RenderContext) -> None:
        lines = [
            f"{entry.item.name} × {entry.amount}{' (активен)' if entry.active else ''}"
            for entry in context.entries
        ]

        page_text = (
            f" — страница {context.state.page + 1}/{context.total_pages}"
            if context.total
            else ""
        )
        text = f"{self.title} ({context.total}){page_text}:\n\n" + (
            "\n".join(lines) if lines else "Пусто"
        )

        await context.callback.message.edit_text(
            text,
            reply_markup=context.reply_markup,
        )


class SeasonalCardsTarget(UserCardsTarget):
    """Пагинация только по сезонным картам пользователя.

    Полностью повторяет обычную пагинацию карт: по одной карте на
    страницу с фото, сортировка по количеству и дате получения,
    фильтры по редкости и вселенной. Отличия: ``card_type`` всегда
    ``SEASONAL``, цель скрыта из общего меню инвентаря, а над пагинацией
    стоит кнопка «🎴 Выбрать карту» — её логика живёт в
    ``animecards.backend.bot.handlers.pvp``.
    """

    category = "seasonalcards"
    title = "🎴 Сезонные карты"
    menu_label = "🎴 Сезонные карты"
    state_model = SeasonalCardState
    empty_text = "🎴 Сезонных карт нет."
    select_label = "🎴 Выбрать карту"
    show_in_menu = False

    def select_button(self, page: int) -> CallbackData:
        return SeasonalCardSelectCallback(page=page)

    def page_back_button(self) -> CallbackData:
        """Возврат из выбора карт обратно в PvP-колоду."""
        return PvpCallback(action="deck")


def register_default_targets(inventory_service: InventoryService) -> None:
    """Регистрирует стандартные цели пагинации инвентаря."""
    for target in (
        UserCardsTarget(inventory_service),
        TitlesTarget(inventory_service),
        ItemsTarget(inventory_service),
        SeasonalCardsTarget(inventory_service),
    ):
        register_pagination_target(target)
