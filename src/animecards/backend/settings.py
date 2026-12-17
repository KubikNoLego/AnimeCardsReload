from typing import ClassVar


class Settings:
    rarities: ClassVar[dict[str, int]] = {
        "C": 1,
        "B": 2,
        "S": 3,
        "SR": 4,
        "SSR": 5,
    }

    class info:
        channel = "https://t.me/animcrds"
        chat = "https://t.me/+iuuTbq5hnVlkZTFi"

    class referral:
        cards_required = 20
        reward_amount = 350

    class shop:
        items = (1, 2, 3, 4, 5)

    class vip:
        prices: ClassVar[dict[int, int]] = {1: 100, 3: 270, 12: 900}
        title = 100
        unique_title_id = 100
        yen_bonus_percent = 0.15
        luck_bonus = 0.1
        standard_banner_time_reduction = 10
        seasonal_banner_discount = 0.2
