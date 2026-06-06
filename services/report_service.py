from __future__ import annotations

import csv
import io
import zipfile
from typing import Iterable

from database.connection import get_supabase
from database.queries import rows, run_db
from services.nudge_tracking_service import nudge_report_data


async def table_rows(table: str, limit: int = 5000) -> list[dict]:
    def op():
        return get_supabase().table(table).select('*').limit(limit).execute()

    return rows(await run_db(op, default=[]))


def rows_to_csv_bytes(items: list[dict]) -> bytes:
    output = io.StringIO()
    if not items:
        output.write('empty\n')
        return output.getvalue().encode('utf-8-sig')

    fieldnames: list[str] = []
    for item in items:
        for key in item.keys():
            if key not in fieldnames:
                fieldnames.append(key)

    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(items)
    return output.getvalue().encode('utf-8-sig')


async def build_metrics_export_zip() -> bytes:
    tables = [
        'users',
        'user_events',
        'nudge_exposures',
        'feedback',
        'votes',
        'user_action_plans',
        'user_segments',
        'usability_surveys',
        'reminder_logs',
        'civic_readiness_scores',
        'ethical_nudge_checks',
    ]

    mem = io.BytesIO()
    with zipfile.ZipFile(mem, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for table in tables:
            data = await table_rows(table)
            zf.writestr(f'{table}.csv', rows_to_csv_bytes(data))

        report = await nudge_report_data()
        summary_rows = [
            {'metric': 'nudge_shown_total', 'value': report['total']},
            {'metric': 'nudge_clicked_total', 'value': report['clicked']},
            {'metric': 'nudge_skipped_total', 'value': report['skipped']},
            {'metric': 'nudge_response_rate_percent', 'value': report['response_rate']},
            {'metric': 'nudge_skip_rate_percent', 'value': report['skip_rate']},
        ]
        zf.writestr('nudge_summary.csv', rows_to_csv_bytes(summary_rows))

    mem.seek(0)
    return mem.getvalue()


def format_breakdown(title: str, data: dict[str, dict[str, int]]) -> str:
    if not data:
        return f'<b>{title}</b>\nпока нет данных'

    lines = [f'<b>{title}</b>']
    for key, values in sorted(data.items()):
        shown = values.get('shown', 0)
        clicked = values.get('clicked', 0)
        skipped = values.get('skipped', 0)
        rate = round(clicked / shown * 100, 2) if shown else 0
        skip_rate = round(skipped / shown * 100, 2) if shown else 0
        lines.append(f'{key}: показано {shown}, действие {clicked} ({rate}%), пропуск {skipped} ({skip_rate}%)')
    return '\n'.join(lines)
