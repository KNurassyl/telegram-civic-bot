from services.analytics_service import log_event
from services.openai_service import classify_intent_ai
from services.rule_based_service import classify_intent_rule_based


async def classify_intent(text: str, user_id: int | None = None) -> dict:
    rule_result = classify_intent_rule_based(text)
    if rule_result['intent'] != 'unknown' and rule_result['confidence'] >= 0.75:
        await log_event(user_id, 'fallback_used', metadata={'source': 'rule_based', 'intent': rule_result['intent']})
        return rule_result

    ai_result = await classify_intent_ai(text)
    if ai_result.get('used_ai'):
        await log_event(user_id, 'openai_used', metadata={'task': 'classify_intent'})
    else:
        await log_event(user_id, 'openai_error', metadata={'task': 'classify_intent', 'error': ai_result.get('error')})
        await log_event(user_id, 'fallback_used', metadata={'source': 'rule_based_after_ai_error'})
        return rule_result

    if ai_result.get('intent') == 'unknown':
        await log_event(user_id, 'unknown_intent', metadata={'text_sample': text[:80]})
    return ai_result
