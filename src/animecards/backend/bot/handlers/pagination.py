from pydantic import ValidationError
from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto
from aiogram.fsm.context import FSMContext

from animecards.backend.bot.keyboards.data.pagination import PaginationCallback, PaginationResetCallback, PaginationSelectCallback, PaginationSortCallback, PaginationSortChangeCallback, SortCallback
from animecards.backend.bot.keyboards.pagination import (
    inventories_kb,
    inventory_options_kb,
    inventory_page_kb,
    inventory_sort_kb,
)
from animecards.backend.bot.models.pagination import ItemState, TitleState, UserCardState
from animecards.backend.bot.states.pagination import Pagination
from animecards.backend.bot.utils.format import format_title_buffs
from animecards.backend.services.inventoryservice import InventoryService
from animecards.backend.services.profileservice import ProfileService
from animecards.backend.services.rarityservice import RarityService
from animecards.backend.services.titleservice import TitleService
from animecards.backend.services.verseservice import VerseService


router = Router()


PAGINATION_MODELS = {
    "usercards": UserCardState,
    "items": ItemState,
    "titles": TitleState,
}

@router.callback_query(F.data == "inventory")
async def _(callback: CallbackQuery):
    await callback.message.answer(
        text="Выберите инвентарь:",
        reply_markup=inventories_kb(),
    )
    await callback.message.delete()
    await callback.answer()

async def render_inventory(
    callback: CallbackQuery,
    category: str,
    filters: UserCardState | ItemState | TitleState,
    inventory_service: InventoryService,
    total: int,
) -> None:
    total_pages = (total + filters.per_page - 1) // filters.per_page
    match category:
        case "usercards":
            usercards = await inventory_service.get_user_cards(
                callback.from_user.id, filters
            )
            if not usercards:
                await callback.message.edit_text(
                    "🗃️ Инвентарь карт пуст.",
                    reply_markup=inventory_page_kb(
                        category, filters.page, total_pages
                    ),
                )
                return

            usercard = usercards[0]
            card = usercard.card
            text = f"""<b>{card.name}</b>
💰 Цена: <b>{card.price(usercard.shiny)} ¥</b>
📦 Количество: <i>{usercard.quantity}</i>
🌐 Вселенная: <blockquote>{card.verse.pretty_name}</blockquote>
🎨 Редкость: <b>{card.rarity.name}</b>
"""
            media = InputMediaPhoto(
                media=FSInputFile(card.icon_path(usercard.shiny)),
                caption=text,
                parse_mode="HTML",
            )
            reply_markup = inventory_page_kb(
                category, filters.page, total_pages
            )
            if callback.message.photo:
                await callback.message.edit_media(
                    media=media,
                    reply_markup=reply_markup,
                )
            else:
                await callback.message.answer_photo(
                    media.media,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
                await callback.message.delete()
            await callback.answer()
            return
        case "items":
            entries = await inventory_service.get_user_items(
                callback.from_user.id, filters
            )
            lines = [
                f"{entry.item.name} × {entry.amount}"
                f"{' (активен)' if entry.active else ''}"
                for entry in entries
            ]
            title = "🔨 Предметы"
        case "titles":
            entries = await inventory_service.get_user_titles(
                callback.from_user.id, filters
            )
            title = entries[0].title
            await callback.message.edit_text(
                f"👑 Титулы\n<b>{title.name}</b>\n<blockquote>{format_title_buffs(title.buffs)}</blockquote>",
                reply_markup=inventory_page_kb(
                    category, filters.page, total_pages
                )
            )
            await callback.answer()
            return
        case _:
            await callback.answer("Неизвестный инвентарь", show_alert=True)
            return

    total_pages = (total + filters.per_page - 1) // filters.per_page
    page_text = f" — страница {filters.page + 1}/{total_pages}" if total else ""
    text = f"{title} ({total}){page_text}:\n\n" + (
        "\n".join(lines) if lines else "Пусто"
    )
    await callback.message.edit_text(
        text,
        reply_markup=inventory_page_kb(
            category, filters.page, total_pages
        ),
    )
    await callback.answer()


@router.callback_query(PaginationCallback.filter())
async def pagination_handler(
    callback: CallbackQuery,
    callback_data: PaginationCallback,
    state: FSMContext,
    inventory_service: InventoryService,
):
    category = callback_data.category
    step = callback_data.step

    model = PAGINATION_MODELS.get(category)

    if model is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return

    data = await state.get_data()
    saved_filters = data.get(category, {})

    try:
        filters = model.model_validate(saved_filters)
    except ValidationError:
        await callback.answer(
            "Ошибка параметров инвентаря",
            show_alert=True,
        )
        return

    match category:
        case "usercards":
            total = await inventory_service.count_user_cards(
                callback.from_user.id,
                filters,
            )
        case "items":
            total = await inventory_service.count_user_items(
                callback.from_user.id,
                filters,
            )
        case "titles":
            total = await inventory_service.count_user_titles(
                callback.from_user.id,
                filters,
            )

    if total == 0:
        filters.page = 0
        await state.set_state(Pagination.browsing)
        await state.update_data(
            **{category: filters.model_dump(mode="json")}
        )
        await render_inventory(
            callback=callback,
            category=category,
            filters=filters,
            inventory_service=inventory_service,
            total=total,
        )
        await callback.answer("Ничего не найдено")
        return

    total_pages = (total + filters.per_page - 1) // filters.per_page

    if step == 0:
        filters.page = 0
    else:
        filters.page += step

    filters.page = min(
        max(filters.page, 0),
        total_pages - 1,
    )

    await state.set_state(Pagination.browsing)

    await state.update_data(
        **{category: filters.model_dump(mode="json")}
    )

    await render_inventory(
        callback=callback,
        category=category,
        filters=filters,
        inventory_service=inventory_service,
        total=total,
    )

@router.callback_query(SortCallback.filter())
async def _(callback: CallbackQuery, callback_data: SortCallback, state: FSMContext):

    category = callback_data.category

    model = PAGINATION_MODELS.get(category)
    data = await state.get_data()
    filters = model.model_validate(data.get(category, {}))

    await callback.message.answer("Выберите параметры сортировки", reply_markup=inventory_sort_kb(category, filters))
    await callback.message.delete()
    await callback.answer()

@router.callback_query(PaginationSortChangeCallback.filter())
async def sort_change_handler(
    callback: CallbackQuery,
    callback_data: PaginationSortChangeCallback,
    state: FSMContext,
):
    category = callback_data.category
    model = PAGINATION_MODELS.get(category)

    if model is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return

    data = await state.get_data()
    filters = model.model_validate(data.get(category, {}))

    current_value = getattr(filters, callback_data.field)
    
    if current_value is not None:
        current_value = getattr(current_value, "value", current_value)

        if str(current_value) == callback_data.value:
            await callback.answer("Этот параметр уже выбран")
            return

    try:
        updated_data = filters.model_dump(mode="python")

        updated_data.update({
            callback_data.field: callback_data.value,
            "page": 0,
        })
        
        filters = model.model_validate(updated_data)

        filters = model.model_validate(filters.model_dump())

    except ValidationError:
        await callback.answer("Некорректная сортировка", show_alert=True)
        return

    await state.update_data(
        **{category: filters.model_dump(mode="json")}
    )

    keyboard = inventory_sort_kb(category, filters)

    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()

@router.callback_query(PaginationSortCallback.filter())
async def _(
    callback: CallbackQuery, 
    callback_data: PaginationSortCallback,
    state: FSMContext,
    rarity_service: RarityService,
    verse_service: VerseService
):
    category = callback_data.category
    field = callback_data.field
    page = callback_data.page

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
    total_pages = (total + per_page - 1) // per_page

    page = max(0, min(page, total_pages - 1)) if total_pages else 0

    entries = entries[page * per_page:(page + 1) * per_page]

    data = await state.get_data()
    selected = data.get(category, {}).get(field)

    keyboard = inventory_options_kb(
        category=category,
        field=field,
        entries=entries,
        page=page,
        total_pages=total_pages,
        selected=selected
    )

    await callback.message.edit_reply_markup(reply_markup=keyboard)
    await callback.answer()

@router.callback_query(PaginationResetCallback.filter())
async def reset_inventory_filters(
    callback: CallbackQuery,
    callback_data: PaginationResetCallback,
    state: FSMContext,
    inventory_service: InventoryService,
):
    category = callback_data.category
    model = PAGINATION_MODELS[category]

    filters = model()

    await state.update_data({
        category: filters.model_dump(mode="json")
    })

    match category:
        case "usercards":
            total = await inventory_service.count_user_cards(
                callback.from_user.id,
                filters,
            )
        case "items":
            total = await inventory_service.count_user_items(
                callback.from_user.id,
                filters,
            )
        case "titles":
            total = await inventory_service.count_user_titles(
                callback.from_user.id,
                filters,
            )

    await render_inventory(
        callback=callback,
        category=category,
        filters=filters,
        inventory_service=inventory_service,
        total=total
    )

    await callback.answer("Фильтры сброшены")

@router.callback_query(PaginationSelectCallback.filter())
async def _(
    callback: CallbackQuery,
    callback_data: PaginationSelectCallback,
    state: FSMContext,
    profile_service: ProfileService,
    inventory_service: InventoryService
):
    category, page = callback_data.category, callback_data.page

    model = PAGINATION_MODELS.get(category)
    if model is None:
        await callback.answer("Неизвестный инвентарь", show_alert=True)
        return

    data = await state.get_data()
    filters = model.model_validate(data.get(category, {}))

    filters.page = page

    total = await inventory_service.count_user_titles(callback.from_user.id,filters)

    if total == 0:
        await callback.answer("Не хватает предетов для выбора", show_alert=True)
        return

    total_pages = total

    filters.page = max(0, min(page, total_pages - 1))

    match category:
        case "titles":
            titles = await inventory_service.get_user_titles(callback.from_user.id, filters)

            if not titles:
                await callback.answer("Титул не найден", show_alert=True)
                return

            title = titles[0].title

            await profile_service.set_title(callback.from_user.id, title.id)

            await callback.answer(f"Выбран титул: {title.name}")

            await callback.message.delete()