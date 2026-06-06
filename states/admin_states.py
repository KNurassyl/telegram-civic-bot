from aiogram.fsm.state import State, StatesGroup


class AddInitiativeStates(StatesGroup):
    title = State()
    short_description = State()
    full_description = State()
    district = State()
    category = State()
    status = State()
    deadline = State()
    official_url = State()
