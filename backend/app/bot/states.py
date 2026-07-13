from aiogram.fsm.state import State, StatesGroup


class ShopStates(StatesGroup):
    waiting_quantity = State()
    waiting_coupon = State()
