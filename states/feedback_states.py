from aiogram.fsm.state import State, StatesGroup


class FeedbackStates(StatesGroup):
    choosing_category = State()
    writing_text = State()
