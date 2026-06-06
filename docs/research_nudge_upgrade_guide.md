# Research Nudge Upgrade Guide

Эта версия усиливает проект как магистерский исследовательский MVP, а не просто Telegram-бот с текстовыми подсказками.

## Что добавлено

1. **Experiment Engine** — пользователи распределяются по группам:
   - `control`
   - `simplification`
   - `social_norm`
   - `reminder`
   - `commitment`
   - `personalization`

2. **nudge_exposures** — отдельная таблица для измерения каждого nudge-показа:
   - тип nudge;
   - экран показа;
   - экспериментальная группа;
   - clicked/skipped;
   - response_time_seconds.

3. **Adaptive Nudge Logic** — подсказки адаптируются к поведению пользователя:
   - `new_user`
   - `observer`
   - `active_participant`
   - `feedback_oriented`
   - `nudge_responsive`
   - `selective_user`

4. **Implementation Intention** — пользователь может сам выбрать время возврата к инициативе:
   - сегодня вечером;
   - завтра;
   - через 2 дня;
   - не напоминать.

5. **Data-driven “Почему это важно?”** — объяснение инициативы по району, категории и фактическим предложениям из базы.

6. **Participation Effect Card** — после поддержки бот показывает, что изменилось: `+1 поддержка`, общее число действий по инициативе.

7. **Mini surveys**:
   - `/pre_survey` — готовность участвовать до использования;
   - `/post_survey` — SUS после использования;
   - кнопка `Мини-анкета`.

8. **Behavioral profile**:
   - `/my_segment`
   - кнопка `Мой поведенческий профиль`.

9. **Admin analytics**:
   - `/nudge_report`
   - `/export_metrics`
   - `/run_action_plans_now`

## Что выполнить в Supabase

Выполнить файл:

```text
 database/research_upgrade.sql
```

Он добавляет таблицы и поля:

- `users.experiment_group`
- `users.behavior_segment`
- `nudge_exposures`
- `user_action_plans`
- `user_segments`
- `usability_surveys`
- дополнительные поля в `reminder_logs`

## Как показывать руководителю

Лучший сценарий:

1. `/start`
2. выбрать район
3. `Посмотреть инициативы`
4. открыть инициативу
5. показать блоки:
   - Experiment group;
   - Simplification;
   - Social norm;
   - Reminder;
   - Personalization;
   - Adaptive Nudge;
   - Implementation intention.
6. нажать `ℹ️ Почему это важно?`
7. нажать `⏰ Напомнить позже`
8. выбрать `Завтра`
9. нажать `✅ Поддержать за 1 минуту`
10. открыть `Мой поведенческий профиль`
11. пройти `Мини-анкета`
12. админ-команды:
    - `/nudge_report`
    - `/export_metrics`

## Что говорить на защите

В проекте реализован не только Telegram-интерфейс, но и экспериментальный nudge-модуль. Он распределяет пользователей по группам, фиксирует каждый показ nudge-механизма в отдельной таблице, измеряет реакцию пользователя и адаптирует подсказки по цифровому поведенческому профилю.

Таким образом, теория подталкивания реализована на уровне архитектуры, базы данных, сценариев взаимодействия, автоматических напоминаний, user profiling и аналитических метрик.
