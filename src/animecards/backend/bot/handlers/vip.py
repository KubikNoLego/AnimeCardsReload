import logging
from html import escape

from aiogram import F, Router
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from animecards.backend.bot.keyboards.data.vip import BuyVipCallback
from animecards.backend.bot.keyboards.vip import vip_kb
from animecards.backend.bot.messages.vip import MAIN
from animecards.backend.bot.middlewares.throttling import ThrottlingMiddleware
from animecards.backend.bot.settings import Settings as settings
from animecards.backend.services.vipservice import VipService

logger = logging.getLogger(__name__)


router = Router()


@router.callback_query(F.data == "vip_shop")
async def _(callback: CallbackQuery):

    await callback.message.answer(
        MAIN.format(
            yen_bonus_percent = int(settings.vip.yen_bonus_percent*100),
            luck_bonus = int(settings.vip.luck_bonus*100),
            seasonal_banner_discount = int(settings.vip.seasonal_banner_discount*100),
            standard_banner_time_reduction = settings.vip.standard_banner_time_reduction
        ),
        reply_markup=vip_kb(settings.vip.prices)
    )

    await callback.message.delete()
    await callback.answer()

@router.callback_query(BuyVipCallback.filter())
async def _(callback: CallbackQuery, callback_data: BuyVipCallback):

    months = callback_data.months
    price = settings.vip.prices.get(months)

    if price is None:
        await callback.answer("Тариф не найден", show_alert=True)
        return

    await callback.message.answer_invoice(
        title=f"VIP на {months} мес.",
        description=f"Покупка VIP-подписки на {months} месяцев.",
        payload=f"vip:{callback.from_user.id}:{months}",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=f"VIP на {months} мес.",
                amount=price,
            )
        ],
    )

    await callback.answer()

@router.pre_checkout_query()
async def vip_pre_checkout(query: PreCheckoutQuery):
    try:
        payment_type, user_id, months = query.invoice_payload.split(":")
        user_id = int(user_id)
        months = int(months)
    except (ValueError, AttributeError):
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
    vip_service: VipService,
):
    payment = message.successful_payment

    try:
        payment_type, user_id, months = payment.invoice_payload.split(":")
        user_id = int(user_id)
        months = int(months)
    except (ValueError, AttributeError):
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