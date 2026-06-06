from __future__ import annotations

import re
from collections import Counter

from database.connection import get_supabase
from database.queries import first, rows, run_db

STOP_WORDS = {
    'и', 'в', 'во', 'на', 'по', 'для', 'что', 'это', 'нужно', 'надо', 'можно', 'бы',
    'наш', 'наша', 'наше', 'двор', 'район', 'возле', 'около', 'сделать', 'чтобы',
    'бар', 'және', 'мен', 'үшін', 'керек', 'қажет', 'осы', 'аудан',
}


async def get_user_district(user_id: int) -> dict | None:
    def op():
        return (
            get_supabase()
            .table('users')
            .select('district_id, districts(name_ru)')
            .eq('user_id', user_id)
            .limit(1)
            .execute()
        )

    return first(await run_db(op))


async def get_district_feedback(district_id: int) -> list[dict]:
    def op():
        return (
            get_supabase()
            .table('feedback')
            .select('feedback_id, feedback_text, category_id, categories(name_ru), created_at')
            .eq('district_id', district_id)
            .order('created_at', desc=True)
            .limit(1000)
            .execute()
        )

    return rows(await run_db(op, default=[]))


async def get_district_initiatives(district_id: int) -> list[dict]:
    def op():
        return (
            get_supabase()
            .table('initiatives')
            .select('initiative_id,title,status,category_id,categories(name_ru)')
            .eq('district_id', district_id)
            .limit(1000)
            .execute()
        )

    return rows(await run_db(op, default=[]))


def extract_keywords(texts: list[str], limit: int = 10) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    for text in texts:
        for token in re.findall(r'[а-яА-ЯёЁa-zA-Z]{4,}', text.lower()):
            if token not in STOP_WORDS:
                counter[token] += 1
    return counter.most_common(limit)


async def build_district_problem_report(district_id: int) -> dict:
    def district_op():
        return get_supabase().table('districts').select('*').eq('district_id', district_id).limit(1).execute()

    district = first(await run_db(district_op)) or {'name_ru': f'ID {district_id}'}
    feedback = await get_district_feedback(district_id)
    initiatives = await get_district_initiatives(district_id)

    category_counts: Counter[str] = Counter()
    for item in feedback:
        category = (item.get('categories') or {}).get('name_ru') or 'Без категории'
        category_counts[category] += 1

    initiative_counts: Counter[str] = Counter()
    for item in initiatives:
        category = (item.get('categories') or {}).get('name_ru') or 'Без категории'
        initiative_counts[category] += 1

    keywords = extract_keywords([item.get('feedback_text') or '' for item in feedback])
    total_feedback = len(feedback)
    top_categories = [
        {
            'category': category,
            'count': count,
            'share_percent': round(count / total_feedback * 100, 2) if total_feedback else 0,
        }
        for category, count in category_counts.most_common(7)
    ]

    return {
        'district_id': district_id,
        'district_name': district.get('name_ru'),
        'total_feedback': total_feedback,
        'total_initiatives': len(initiatives),
        'top_categories': top_categories,
        'initiative_categories': dict(initiative_counts),
        'keywords': [{'word': word, 'count': count} for word, count in keywords],
    }


def format_district_problem_report(report: dict) -> str:
    top_lines = []
    for item in report.get('top_categories', []):
        top_lines.append(f"— {item['category']}: {item['count']} предлож. ({item['share_percent']}%)")
    if not top_lines:
        top_lines.append('— пока нет предложений по району')

    keyword_lines = []
    for item in report.get('keywords', []):
        keyword_lines.append(f"{item['word']} ({item['count']})")
    keywords_text = ', '.join(keyword_lines) if keyword_lines else 'пока недостаточно текстов'

    return (
        f"<b>Аналитический отчёт по району: {report.get('district_name')}</b>\n\n"
        f"<b>Всего предложений:</b> {report.get('total_feedback', 0)}\n"
        f"<b>Инициатив в базе:</b> {report.get('total_initiatives', 0)}\n\n"
        '<b>Топ проблем по категориям:</b>\n'
        + '\n'.join(top_lines)
        + '\n\n<b>Частые слова в предложениях:</b>\n'
        + keywords_text
        + '\n\n<b>Как использовать в диссертации:</b> этот отчёт показывает, что бот не только собирает мнения, но и преобразует feedback в районную аналитику для принятия решений.'
    )
