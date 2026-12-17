from typing import Any

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka
from pydantic import ValidationError

from animecards.backend.bot.keyboards.data.pagination import (
    PaginationCallback,
    PaginationResetCallback,
    PaginationSelectCallback,
    PaginationSortCallback,
    PaginationSortChangeCallback,
    SortCallback,
)
from animecards.backend.bot.keyboards.pagination import (
    inventories_kb,
    inventory_options_kb,
    inventory_page_kb,
    inventory_sort_kb,
)
from animecards.backend.bot.models.pagination import PaginationState
from animecards.backend.bot.pagination import (
    PaginationTarget,
    RenderContext,
    get_pagination_target,
    pagination_targets,
)
from animecards.backend.bot.states.pagination import Pagination
from animecards.backend.services.profileservice import ProfileService
from animecards.backend.services.rarityservice import RarityService
from animecards.backend.services.verseservice import VerseService

router = Router()


async def _resolve(
    callback: CallbackQuery,
    fsm: FSMContext,
    category: str,
) -> tuple[PaginationTarget[Any], PaginationState] | None:
    """Находит цель по категории и восстанавливает её состояние из FSM.

    При ошибке отвечает пользователю alert-ом и возвращает ``None``.
    """
    target = get_pagination_target(category)
    if target is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return None

    try:
        state = await target.load_state(await fsm.get_data())
    except ValidationError:
        await callback.answer("Ошибка параметров инвентаря", show_alert=True)
        return None

    return target, state


async def _show_page(
    callback: CallbackQuery,
    fsm: FSMContext,
    target: PaginationTarget[Any],
    state: PaginationState,
    notice: str | None = None,
) -> None:
    """Считает записи, ограничивает страницу, рисует её и сохраняет состояние."""
    user_id = callback.from_user.id

    total = await target.count(user_id, state)
    total_pages = (total + state.per_page - 1) // state.per_page if total else 0
    state.page = min(max(state.page, 0), max(total_pages - 1, 0))

    entries = await target.fetch(user_id, state)

    await fsm.set_state(Pagination.browsing)
    await fsm.update_data(**{target.category: state.model_dump(mode="json")})

    await target.render(
        RenderContext(
            callback=callback,
            user_id=user_id,
            state=state,
            entries=entries,
            total=total,
            total_pages=total_pages,
            reply_markup=inventory_page_kb(target, state.page, total_pages),
        )
    )

    if notice:
        await callback.answer(notice)
    else:
        await callback.answer()


@router.callback_query(F.data == "inventory")
async def _(callback: CallbackQuery):
    await callback.message.answer(
        text="Выберите инвентарь:",
        reply_markup=inventories_kb(pagination_targets()),
    )
    await callback.message.delete()
    await callback.answer()


@router.callback_query(PaginationCallback.filter())
async def pagination_handler(
    callback: CallbackQuery,
    callback_data: PaginationCallback,
    state: FSMContext,
):
    resolved = await _resolve(callback, state, callback_data.category)
    if resolved is None:
        return
    target, filters = resolved

    step = callback_data.step
    filters.page = 0 if step == 0 else filters.page + step

    await _show_page(callback, state, target, filters)


@router.callback_query(SortCallback.filter())
async def _(callback: CallbackQuery, callback_data: SortCallback, state: FSMContext):
    resolved = await _resolve(callback, state, callback_data.category)
    if resolved is None:
        return
    target, filters = resolved

    await callback.message.answer(
        "Выберите параметры сортировки",
        reply_markup=inventory_sort_kb(target, filters),
    )
    await callback.message.delete()
    await callback.answer()


@router.callback_query(PaginationSortChangeCallback.filter())
async def sort_change_handler(
    callback: CallbackQuery,
    callback_data: PaginationSortChangeCallback,
    state: FSMContext,
):
    resolved = await _resolve(callback, state, callback_data.category)
    if resolved is None:
        return
    target, filters = resolved

    current_value = getattr(filters, callback_data.field, None)

    if current_value is not None:
        current_value = getattr(current_value, "value", current_value)

        if str(current_value) == callback_data.value:
            await callback.answer("Этот параметр уже выбран")
            return

    try:
        updated_data = filters.model_dump(mode="python")
        updated_data.update(
            {
                callback_data.field: callback_data.value,
                "page": 0,
            }
        )

        filters = target.state_model.model_validate(updated_data)
    except ValidationError:
        await callback.answer("Некорректная сортировка", show_alert=True)
        return

    await state.update_data(**{target.category: filters.model_dump(mode="json")})

    await callback.message.edit_reply_markup(
        reply_markup=inventory_sort_kb(target, filters)
    )
    await callback.answer()


@router.callback_query(PaginationSortCallback.filter())
async def _(
    callback: CallbackQuery,
    callback_data: PaginationSortCallback,
    state: FSMContext,
    rarity_service: FromDishka[RarityService],
    verse_service: FromDishka[VerseService],
):
    category = callback_data.category
    field = callback_data.field

    match field:
        case "rarity":
            entries = await rarity_service.get_rarities()
        case "verse":
            entries = await verse_service.get_verses()
        case _:
            await callback.answer()
            return

    per_page = 8
    total = len(entries)
    total_pages = (total + per_page - 1) // per_page if total else 0

    page = max(0, min(callback_data.page, total_pages - 1)) if total_pages else 0

    entries = entries[page * per_page : (page + 1) * per_page]

    data = await state.get_data()
    selected = data.get(category, {}).get(field)

    keyboard = inventory_options_kb(
        category=category,
        field=field,
        entries=entries,
        page=page,
        total_pages=total_pages,
        selected=selected,
    )

    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()


@router.callback_query(PaginationResetCallback.filter())
async def reset_inventory_filters(
    callback: CallbackQuery,
    callback_data: PaginationResetCallback,
    state: FSMContext,
):
    target = get_pagination_target(callback_data.category)
    if target is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return

    await _show_page(
        callback,
        state,
        target,
        target.default_state(),
        notice="Фильтры сброшены",
    )


@router.callback_query(PaginationSelectCallback.filter())
async def _(
    callback: CallbackQuery,
    callback_data: PaginationSelectCallback,
    state: FSMContext,
    profile_service: FromDishka[ProfileService],
):
    # Действие выбора работает для целей с кнопкой ``select_button``.
    # Пока единственная цель с такой кнопкой — титулы: запись с позиции
    # страницы становится титулом пользователя.
    resolved = await _resolve(callback, state, callback_data.category)
    if resolved is None:
        return
    target, filters = resolved

    filters.page = callback_data.page

    user_id = callback.from_user.id

    total = await target.count(user_id, filters)
    if total == 0:
        await callback.answer("Не хватает предметов для выбора", show_alert=True)
        return

    total_pages = (total + filters.per_page - 1) // filters.per_page
    filters.page = max(0, min(filters.page, total_pages - 1))

    entries = await target.fetch(user_id, filters)
    if not entries:
        await callback.answer("Предмет не найден", show_alert=True)
        return

    title = entries[0].title

    await profile_service.set_title(user_id, title.id)

    await callback.answer(f"Выбран титул: {title.name}")

    await callback.message.delete()
