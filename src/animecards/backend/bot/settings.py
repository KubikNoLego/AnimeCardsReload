class Settings:
    rarities = {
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
        reward_amount = 350

    class gacha:
        open_cost = 150
        title_open_cost = 50
        soft_pity = 80
        soft_step = 0.001
        pity_s = 10
        pity_sr = 30
        pity_ssr = 100
        shiny_chance = 0.1
        bonus_yen = 0.3
        standard_banner_id = 1

    class shop:
        items = (1, 2, 3, 4, 5)

    class vip:
        prices = {1: 100, 3: 270, 12: 900}
        title = 100
        unique_title_id = 100
        yen_bonus_percent = 0.15
        luck_bonus = 0.1
        standard_banner_time_reduction = 10
        seasonal_banner_discount = 0.2
