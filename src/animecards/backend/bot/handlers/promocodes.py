from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types.message import Message
from dishka.integrations.aiogram import FromDishka

from animecards.backend.bot.messages.promo import USE, USED
from animecards.backend.bot.utils.reward import format_rewards
from animecards.backend.exceptions import PromoError
from animecards.backend.services import CardService, ItemService, PromoService
from animecards.backend.settings import Settings
from animecards.schemas.promo import CardReward, ItemReward

router = Router()


@router.message(
    Command(commands=["promo", "промо", "promocode", "промокод"], prefix=".")
)
async def _(
    message: Message,
    command: CommandObject,
    service: FromDishka[PromoService],
    card_service: FromDishka[CardService],
    item_service: FromDishka[ItemService],
):
    if not command.args:
        await message.answer(USE)
        return

    try:
        rewards = await service.use_promo(
            user_id=message.from_user.id, code=command.args
        )
    except PromoError as _ex:
        await message.answer(str(_ex))
        return

    card_ids: set[int] = set()
    item_codes: set[str] = set()

    for reward in rewards.rewards:
        match reward:
            case CardReward():
                card_ids.add(reward.card_id)
            case ItemReward():
                item_codes.add(reward.code)

    card_names = await card_service.get_names(card_ids)
    item_names = await item_service.get_names(item_codes)

    await message.answer(
        USED.format(
            rewards=format_rewards(
                rewards, card_names=card_names, item_names=item_names
            ),
            channel=Settings.info.channel,
        ),
        disable_web_page_preview=True,
    )
