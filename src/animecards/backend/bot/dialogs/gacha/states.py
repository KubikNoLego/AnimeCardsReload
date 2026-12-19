from aiogram.fsm.state import State, StatesGroup


class GachaSG(StatesGroup):
    main = State()
    standard_banner = State()
    season_banner = State()
    info = State()
    open_result = State()
