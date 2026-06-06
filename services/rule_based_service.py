from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RuleResult:
    intent: str
    confidence: float
    entities: dict
    source: str = 'rule_based'


INTENT_KEYWORDS = {
    'show_initiatives': ['инициатив', 'проект', 'проекты', 'покажи', 'что есть', 'бастама', 'жоба'],
    'leave_feedback': ['предложение', 'идея', 'хочу предложить', 'улучшить', 'ұсыныс', 'идея'],
    'change_district': ['район', 'поменять район', 'изменить район', 'аудан'],
    'help': ['помощь', 'как пользоваться', 'инструкция', 'көмек'],
    'vote': ['голос', 'голосование', 'поддержать', 'дауыс'],
    'survey': ['опрос', 'пройти опрос', 'сауалнама'],
    'status': ['статус', 'мое предложение', 'мой запрос'],
}

DISTRICT_NAMES = [
    'Алмалинский', 'Алатауский', 'Ауэзовский', 'Бостандыкский',
    'Жетысуский', 'Медеуский', 'Наурызбайский', 'Турксибский',
]

CATEGORY_RULES = {
    'Освещение': ['фонарь', 'фонари', 'свет', 'темно', 'освещение', 'жарық'],
    'Озеленение': ['дерево', 'деревья', 'зелень', 'парк', 'озеленение', 'ағаш'],
    'Транспорт': ['автобус', 'остановка', 'дорога', 'транспорт', 'маршрут'],
    'Детские площадки': ['площадка', 'дети', 'детская', 'ойын алаңы'],
    'Санитария': ['мусор', 'урна', 'чистота', 'санитария', 'қоқыс'],
    'Спортивные площадки': ['спорт', 'тренажер', 'турник', 'спорт алаңы'],
    'Благоустройство': ['двор', 'скамейка', 'благоустройство', 'лавочка'],
}


def classify_intent_rule_based(text: str) -> dict:
    normalized = (text or '').lower()
    if not normalized.strip():
        return RuleResult('unknown', 0.0, {}). __dict__

    scores: dict[str, int] = {}
    for intent, keywords in INTENT_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in normalized)
        if score:
            scores[intent] = score

    entities = extract_entities(text)
    if not scores:
        return RuleResult('unknown', 0.0, entities).__dict__

    best_intent, best_score = max(scores.items(), key=lambda item: item[1])
    confidence = min(0.95, 0.55 + best_score * 0.2)
    return RuleResult(best_intent, confidence, entities).__dict__


def extract_entities(text: str) -> dict:
    entities: dict[str, str] = {}
    lowered = (text or '').lower()
    for district in DISTRICT_NAMES:
        if district.lower() in lowered:
            entities['district'] = district
            break
    category = categorize_feedback_rule_based(text)
    if category:
        entities['category'] = category
    return entities


def categorize_feedback_rule_based(text: str) -> str | None:
    normalized = (text or '').lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(keyword in normalized for keyword in keywords):
            return category
    return None
