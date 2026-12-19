import logging

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager, StartMode
from aiogram_dialog.widgets.kbd import Button
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from httpx import HTTPError

from animecards.backend.bot.dialogs.gacha.states import GachaSG
from animecards.backend.bot.messages.banners import OPEN_RESULT
from animecards.backend.bot.services import BannerImageService, ReferralNotifier
from animecards.backend.bot.utils.format import format_cards_to_lines
from animecards.backend.exceptions import AnimeCardsError
from animecards.backend.services import BannerService, GachaService, SeasonService
from animecards.backend.services.gachaservice import GachaConfig

logger = logging.getLogger(__name__)


def save_result_image(user_id: int, picture: bytes) -> str:
    directory = Path(gettempdir()) / "animecards" / "dialog_results"
    directory.mkdir(parents=True, exist_ok=True)

    path = directory / f"{user_id}_{uuid4().hex}.png"
    path.write_bytes(picture)

    return str(path)


async def open_standard(
    callback: CallbackQuery, button: Button, dialog_manager: DialogManager
):
    dialog_manager.dialog_data["banner_id"] = BannerService.STANDARD_BANNER_ID
    await dialog_manager.switch_to(GachaSG.standard_banner)


@inject
async def open_season(
    callback: CallbackQuery,
    button: Button,
    dialog_manager: DialogManager,
    season_service: FromDishka[SeasonService],
):
    banners = await season_service.get_active_banners()

    if len(banners) != 2:
        await callback.answer("Баннер недоступен...", show_alert=True)
        return

    dialog_manager.dialog_data["banner_id"] = banners[1].id
    await dialog_manager.switch_to(GachaSG.season_banner)


@inject
async def open_banner(
    callback: CallbackQuery,
    button: Button,
    dialog_manager: DialogManager,
    config: FromDishka[GachaConfig],
    gacha_service: FromDishka[GachaService],
    season_service: FromDishka[SeasonService],
    banner_service: FromDishka[BannerService],
    banner_image_service: FromDishka[BannerImageService],
):
    data = dialog_manager.dialog_data

    banner_id = data["banner_id"]
    if button.widget_id == "open_again":
        amount = dialog_manager.dialog_data["last_amount"]
    else:
        amount = int(button.widget_id.removeprefix("open_"))
    user_id = callback.from_user.id

    # 1. Проверяем, что баннер сейчас активен.
    active_banners = await season_service.get_active_banners()

    banner = next(
        (banner for banner in active_banners if banner.id == banner_id),
        None,
    )

    if banner is None:
        await callback.answer("Баннер недоступен...", show_alert=True)
        return

    # 2. Предварительно проверяем возможность открытия.
    if not await gacha_service.check_req(banner_id, user_id, amount):
        if banner_id == config.standard_banner_id:
            answer = "Стандартный баннер пока недоступен"
        else:
            answer = "Недостаточно йен"

        await callback.answer(answer, show_alert=True)
        return

    # 3. Открываем баннер.
    try:
        gacha_result = await gacha_service.open_banner(
            banner_id=banner_id,
            user_id=user_id,
            amount=amount,
        )
    except AnimeCardsError as error:
        await callback.answer(error.message, show_alert=True)
        return

    # 4. Уведомляем пригласившего пользователя.
    if gacha_result.referral_reward is not None:
        try:
            await ReferralNotifier(callback.bot).send_reward(
                gacha_result.referral_reward
            )
        except Exception:
            logger.exception(
                "Не удалось отправить реферальную награду: user=%s",
                user_id,
            )

    # 5. Получаем актуальный гарант.
    pity = await banner_service.find_pity(user_id, banner_id)

    if pity is None:
        logger.error(
            "Счётчик гаранта не найден после открытия: user=%s banner=%s",
            user_id,
            banner_id,
        )
        await callback.answer(
            "Баннер открыт, но не удалось получить данные гаранта.",
            show_alert=True,
        )
        return

    # 6. Формируем текст результата.
    result_text = OPEN_RESULT.format(
        cards=format_cards_to_lines(gacha_result.cards),
        pities=(
            f"SSR - {pity.ssr} / {config.pity_ssr}\n"
            f"SR - {pity.sr} / {config.pity_sr}\n"
            f"S - {pity.s} / {config.pity_s}\n"
        ),
        yens=gacha_result.base_yens,
        bonus=gacha_result.buff_yens,
    )

    # 7. Генерируем изображение.
    try:
        picture = await banner_image_service.get_cards_picture(
            user_id=user_id,
            banner_name=banner.name,
            cards=gacha_result.cards,
            pity=pity,
        )
        image_path = save_result_image(user_id, picture)

    except HTTPError:
        logger.exception(
            "Не удалось создать изображение открытых карт: user=%s banner=%s",
            user_id,
            banner_id,
        )
        image_path = None

    # 8. Передаём данные в общее окно результатов.
    await callback.answer()
    dialog_manager.dialog_data.update(
        {
            "result_text": result_text,
            "result_image_path": image_path,
            "last_amount": amount,
            "banner_id": banner_id,
        }
    )

    await dialog_manager.switch_to(GachaSG.open_result)
