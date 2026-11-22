from aiogram.types import DisabledButton, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.pagination import PaginationCallback, PaginationResetCallback, PaginationSelectCallback, PaginationSortCallback, PaginationSortChangeCallback, SortCallback
from animecards.backend.bot.models.pagination import OrderEnum


def inventories_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="🗃️ Карты", callback_data=PaginationCallback(category="usercards", step=0))
    builder.button(text="👑 Титулы", callback_data=PaginationCallback(category="titles", step=0))
    builder.button(text="🔨 Предметы", callback_data=PaginationCallback(category="items", step=0))

    builder.adjust(1)

    return builder.as_markup()

def inventory_page_kb(category: str, page: int, total_pages: int):
    builder = InlineKeyboardBuilder()

    if category in ("titles"):
        builder.button(
            text="🏷 Выбрать",
            callback_data=PaginationSelectCallback(
                category=category,
                page=page
            )
        )

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                text="⬅️",
                callback_data=PaginationCallback(
                    category=category, step=-1
                ).pack(),
            )
        )

    if total_pages:
        navigation.append(
            InlineKeyboardButton(
                text=f"{page + 1}/{total_pages}",
                callback_data="ignore",
                disabled=DisabledButton()
            )
        )

    if page + 1 < total_pages:
        navigation.append(
            InlineKeyboardButton(
                text="➡️",
                callback_data=PaginationCallback(
                    category=category, step=1
                ).pack(),
            )
        )

    if navigation:
        builder.row(*navigation)

    fast_navigation = []

    if page >= 10:
        fast_navigation.append(
            InlineKeyboardButton(
                text="⏮️ 10",
                callback_data=PaginationCallback(
                    category=category, step=-10
                ).pack(),
            )
        )

    if page + 10 < total_pages:
        fast_navigation.append(
            InlineKeyboardButton(
                text="10 ⏭️",
                callback_data=PaginationCallback(
                    category=category, step=10
                ).pack(),
            )
        )

    if fast_navigation:
        builder.row(*fast_navigation)

    builder.row(
        InlineKeyboardButton(
            text="⚙️ Сортировка",
            callback_data=SortCallback(
                category=category
            ).pack()
        )
    )

    return builder.as_markup()

def inventory_sort_kb(category: str, filters):
    builder = InlineKeyboardBuilder()

    special_fields = [("rarity", "🎨 Редкость"), ("verse", "🌐 Вселенная")]

    for field, text in special_fields:
        if field in filters.model_fields:
            builder.button(
                text=text, 
                callback_data=PaginationSortCallback(
                    category=category,
                    field=field,
                    page=0
                )
            )
        

    sort_options = {
        "usercards": {
            "obtained": "📅 Дата получения",
            "quantity": "📦 Количество",
        },
        "items": {
            "quantity": "📦 Количество",
            "obtained": "📅 Дата получения",
        },
        "titles": {
            "rarity": "💎 Редкость",
            "obtained": "📅 Дата получения",
        }
    }

    for value, label in sort_options[category].items():
        selected = filters.sort_by.value == value

        builder.button(
            text=f"{'🔘' if selected else '⚪'} {label}",
            callback_data=PaginationSortChangeCallback(
                category=category,
                field="sort_by",
                value=value,
            )
        )

    builder.button(
        text=(
            "⬇️ По убыванию"
            if filters.sort_order == OrderEnum.DESC
            else "⬆️ По возрастанию"
        ),
        callback_data=PaginationSortChangeCallback(
            category=category,
            field="sort_order",
            value=(
                "asc"
                if filters.sort_order == OrderEnum.DESC
                else "desc"
            )
        )
    )

    builder.button(
        text="♻️ Сбросить фильтры",
        callback_data=PaginationResetCallback(
            category=category,
        )
    )

    builder.attach(InlineKeyboardBuilder.from_markup(back(PaginationCallback(
            category=category,
            step=0
        ).pack())))


    builder.adjust(1)

    return builder.as_markup()

def inventory_options_kb(
    category: str,
    field: str,
    entries: list,
    page: int,
    total_pages: int,
    selected: int | None = None,
):
    builder = InlineKeyboardBuilder()

    for entry in entries:
        builder.button(
            text=f"{'🔘' if entry.id == selected else '⚪'} {entry.name}",
            callback_data=PaginationSortChangeCallback(
                category=category,
                field=field,
                value=str(entry.id),
            ),
        )

    builder.adjust(2)

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                text="⬅️",
                callback_data=PaginationSortCallback(
                    category=category,
                    field=field,
                    page=page - 1,
                ).pack(),
            )
        )

    navigation.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total_pages}",
            callback_data="ignore",
        )
    )

    if page + 1 < total_pages:
        navigation.append(
            InlineKeyboardButton(
                text="➡️",
                callback_data=PaginationSortCallback(
                    category=category,
                    field=field,
                    page=page + 1,
                ).pack(),
            )
        )

    if total_pages:
        builder.row(*navigation)

    builder.attach(InlineKeyboardBuilder.from_markup(back(PaginationCallback(
            category=category,
            step=0
        ).pack())))


    return builder.as_markup()

