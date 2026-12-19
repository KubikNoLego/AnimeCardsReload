from aiogram.fsm.state import State, StatesGroup


class ShopSG(StatesGroup):
    main = State()
    daily = State()
    titles = State()
    titles_result = State()
    vip = State()
