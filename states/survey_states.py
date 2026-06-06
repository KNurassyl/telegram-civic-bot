from aiogram.fsm.state import State, StatesGroup


class SurveyStates(StatesGroup):
    choosing_answer = State()
    asking_details = State()
