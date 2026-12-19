import logging

from aiogram import F, Router
from aiogram.types import Message, PreCheckoutQuery
from aiogram_dialog import DialogManager, StartMode
from dishka import FromDishka

from animecards.backend.bot.dialogs.shop.states import ShopSG
from animecards.backend.services.vipservice import VipService
from animecards.backend.settings import Settings

router = Router()

logger = logging.getLogger(__name__)


@router.message(F.text == "🛒 Магазин")
async def _(message: Message, dialog_manager: DialogManager):
    await dialog_manager.start(
        ShopSG.main,
        mode=StartMode.RESET_STACK,
    )


@router.pre_checkout_query()
async def vip_pre_checkout(query: PreCheckoutQuery, settings: FromDishka[Settings]):
    try:
        payment_type, user_id, months = query.invoice_payload.split(":")
        user_id = int(user_id)
        months = int(months)
    except ValueError, AttributeError:
        await query.answer(
            ok=False,
            error_message="Некорректные данные платежа.",
        )
        return

    price = settings.vip.prices.get(months)

    if (
        payment_type != "vip"
        or user_id != query.from_user.id
        or price is None
        or query.currency != "XTR"
        or query.total_amount != price
    ):
        logger.warning(
            "Отклонён некорректный VIP-платёж: user=%s payload=%r",
            query.from_user.id,
            query.invoice_payload,
        )

        await query.answer(
            ok=False,
            error_message="Не удалось проверить платёж. Попробуйте ещё раз.",
        )
        return

    await query.answer(ok=True)


@router.message(F.successful_payment)
async def vip_successful_payment(
    message: Message,
    vip_service: FromDishka[VipService],
    settings: FromDishka[Settings],
):
    payment = message.successful_payment

    try:
        payment_type, user_id, months = payment.invoice_payload.split(":")
        user_id = int(user_id)
        months = int(months)
    except ValueError, AttributeError:
        logger.error(
            "Некорректный payload успешного платежа: %s",
            payment.invoice_payload,
        )
        return

    price = settings.vip.prices.get(months)

    if (
        payment_type != "vip"
        or user_id != message.from_user.id
        or price is None
        or payment.currency != "XTR"
        or payment.total_amount != price
    ):
        logger.error(
            "Несоответствие данных успешного VIP-платежа: "
            "user=%s payload=%r amount=%s currency=%s",
            message.from_user.id,
            payment.invoice_payload,
            payment.total_amount,
            payment.currency,
        )
        return

    vip = await vip_service.grant_vip(
        user_id=user_id,
        months=months,
    )

    logger.info(
        "VIP оплачен: user=%s months=%s charge_id=%s end_date=%s",
        user_id,
        months,
        payment.telegram_payment_charge_id,
        vip.end_date,
    )

    await message.answer(
        f"👑 <b>Поздравляем с покупкой VIP!</b>\n\n"
        f"Подписка успешно активирована на <b>{months} мес.</b>\n"
        f"Действует до: <b>{vip.end_date:%d.%m.%Y}</b>\n\n"
        "Спасибо за поддержку AnimeCards! ❤️"
    )
