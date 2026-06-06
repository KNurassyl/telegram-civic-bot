from aiogram.fsm.state import State, StatesGroup


class ResearchSurveyStates(StatesGroup):
    answering = State()
