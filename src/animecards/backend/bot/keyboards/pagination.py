from collections.abc import Sequence

from aiogram.types import DisabledButton, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.pagination import (
    PaginationCallback,
    PaginationResetCallback,
    PaginationSortCallback,
    PaginationSortChangeCallback,
    SortCallback,
)
from animecards.backend.bot.models.pagination import OrderEnum
from animecards.backend.bot.pagination import PaginationTarget


def inventories_kb(targets: Sequence[PaginationTarget]):
    builder = InlineKeyboardBuilder()

    for target in targets:
        if not target.show_in_menu:
            continue

        builder.button(
            text=target.menu_label,
            callback_data=PaginationCallback(category=target.category, step=0),
        )

    builder.adjust(1)

    return builder.as_markup()


def inventory_page_kb(target: PaginationTarget, page: int, total_pages: int):
    builder = InlineKeyboardBuilder()

    select_cb = target.select_button(page)
    if select_cb is not None:
        builder.button(
            text=target.select_label,
            callback_data=select_cb,
        )

    navigation = []

    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                text="⬅️",
                callback_data=PaginationCallback(
                    category=target.category, step=-1
                ).pack(),
            )
        )

    if total_pages:
        navigation.append(
            InlineKeyboardButton(
                text=f"{page + 1}/{total_pages}",
                callback_data="ignore",
                disabled=DisabledButton(),
            )
        )

    if page + 1 < total_pages:
        navigation.append(
            InlineKeyboardButton(
                text="➡️",
                callback_data=PaginationCallback(
                    category=target.category, step=1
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
                    category=target.category, step=-10
                ).pack(),
            )
        )

    if page + 10 < total_pages:
        fast_navigation.append(
            InlineKeyboardButton(
                text="10 ⏭️",
                callback_data=PaginationCallback(
                    category=target.category, step=10
                ).pack(),
            )
        )

    if fast_navigation:
        builder.row(*fast_navigation)

    builder.row(
        InlineKeyboardButton(
            text="⚙️ Сортировка",
            callback_data=SortCallback(category=target.category).pack(),
        )
    )

    back_button = target.page_back_button()
    if back_button is not None:
        builder.row(
            InlineKeyboardButton(
                text="🔙 Назад",
                callback_data=back_button.pack(),
            )
        )

    return builder.as_markup()


def inventory_sort_kb(target: PaginationTarget, filters):
    builder = InlineKeyboardBuilder()

    for option in target.filter_options():
        if option.field in filters.model_fields:
            builder.button(
                text=option.label,
                callback_data=PaginationSortCallback(
                    category=target.category,
                    field=option.field,
                    page=0,
                ),
            )

    for option in target.toggle_options():
        active = bool(getattr(filters, option.field, False))

        builder.button(
            text=f"{'🔘' if active else '⚪'} {option.label}",
            callback_data=PaginationSortChangeCallback(
                category=target.category,
                field=option.field,
                value=("false" if active else "true"),
            ),
        )

    for option in target.sort_options():
        selected = filters.sort_by.value == option.value

        builder.button(
            text=f"{'🔘' if selected else '⚪'} {option.label}",
            callback_data=PaginationSortChangeCallback(
                category=target.category,
                field="sort_by",
                value=option.value,
            ),
        )

    builder.button(
        text=(
            "⬇️ По убыванию"
            if filters.sort_order == OrderEnum.DESC
            else "⬆️ По возрастанию"
        ),
        callback_data=PaginationSortChangeCallback(
            category=target.category,
            field="sort_order",
            value=("asc" if filters.sort_order == OrderEnum.DESC else "desc"),
        ),
    )

    builder.button(
        text="♻️ Сбросить фильтры",
        callback_data=PaginationResetCallback(
            category=target.category,
        ),
    )

    builder.attach(
        InlineKeyboardBuilder.from_markup(
            back(PaginationCallback(category=target.category, step=0).pack())
        )
    )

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

    builder.attach(
        InlineKeyboardBuilder.from_markup(
            back(PaginationCallback(category=category, step=0).pack())
        )
    )

    return builder.as_markup()
