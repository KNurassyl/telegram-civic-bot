# Telegram Civic Bot MVP

MVP-прототип Telegram-чат-бота для магистерской диссертации на тему:

**«Разработка интеллектуального чат-бота на основе теории подталкивания для повышения гражданского участия в городских инициативах»**.

Проект показывает не просто использование Telegram и OpenAI, а полноценную программную систему с авторской логикой: сценарии, FSM, база данных, nudge-механизмы, аналитика событий, rule-based fallback и административные функции.

---

## 1. Описание проекта

Бот помогает жителям Алматы:

- выбрать язык;
- выбрать район;
- посмотреть городские инициативы по району;
- поддержать инициативу;
- оставить мнение или предложение;
- пройти короткий опрос;
- получить этичные nudge-сообщения;
- взаимодействовать с ботом через кнопки и свободный текст.

Администратор может:

- добавить инициативу;
- посмотреть последние предложения;
- посмотреть статистику и метрики активности.

---

## 2. Польза для магистерской диссертации

В проекте демонстрируются:

1. проектирование архитектуры;
2. разработка схемы БД;
3. проектирование пользовательских сценариев;
4. FSM-диалоги;
5. nudge-движок;
6. rule-based обработка интентов;
7. fallback без OpenAI;
8. аналитика пользовательских событий;
9. админ-функции;
10. методика тестирования и расчет метрик.

OpenAI API используется только как дополнительный AI-модуль, а не как основа проекта.

---

## 3. Как создать Telegram-бота через BotFather

1. Откройте Telegram.
2. Найдите `@BotFather`.
3. Выполните команду `/newbot`.
4. Введите название бота.
5. Введите username бота, который заканчивается на `bot`.
6. Скопируйте `BOT_TOKEN`.
7. Вставьте токен в `.env`.

---

## 4. Как создать Supabase-проект

1. Перейдите в Supabase.
2. Создайте новый проект.
3. Откройте Project Settings → API.
4. Скопируйте:
   - `SUPABASE_URL`;
   - `SUPABASE_KEY`.
5. Вставьте их в `.env`.

---

## 5. Как выполнить schema.sql

1. Откройте Supabase Dashboard.
2. Перейдите в SQL Editor.
3. Создайте новый query.
4. Скопируйте содержимое `database/schema.sql`.
5. Нажмите Run.

---

## 6. Как выполнить seed.sql

После выполнения схемы:

1. Откройте SQL Editor.
2. Скопируйте содержимое `database/seed.sql`.
3. Нажмите Run.

Seed добавляет:

- 8 районов Алматы;
- категории;
- 24 тестовые инициативы;
- шаблонные nudge-сообщения.

---

## 7. Как получить и безопасно хранить OPENAI_API_KEY

1. Создайте ключ API в личном кабинете OpenAI.
2. Вставьте его только в `.env`.
3. Не вставляйте ключ в код.
4. Не выводите ключ в консоль.
5. Не сохраняйте ключ в БД.
6. Не отправляйте ключ пользователям.

Если `OPENAI_API_KEY` оставить пустым, бот продолжит работать через fallback.

---

## 8. Как заполнить .env

Создайте файл `.env` на основе `.env.example`:

```env
BOT_TOKEN=ваш_telegram_bot_token
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=ваш_supabase_key
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
ADMIN_TELEGRAM_IDS=123456789
```

`ADMIN_TELEGRAM_IDS` — это Telegram ID администраторов через запятую.

---

## 9. Как установить зависимости

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Установка:

```bash
pip install -r requirements.txt
```

---

## 10. Как запустить bot.py

```bash
python bot.py
```

Бот работает через long polling.

---

## 11. Как протестировать функции

Пользовательский сценарий:

1. `/start`
2. выбрать язык;
3. выбрать район;
4. открыть главное меню;
5. нажать «Посмотреть инициативы»;
6. открыть карточку инициативы;
7. нажать «Поддержать инициативу»;
8. оставить мнение;
9. пройти опрос;
10. проверить свободный текст: `покажи инициативы`, `хочу предложить идею`, `помощь`.

Админ-сценарий:

1. Добавить свой Telegram ID в `.env`.
2. Перезапустить бота.
3. Выполнить `/admin`.
4. Выполнить `/add_initiative`.
5. Выполнить `/list_feedback`.
6. Выполнить `/stats`.

---

## 12. Где реализован авторский вклад

| Авторский компонент | Где находится |
|---|---|
| Архитектура проекта | структура папок `handlers`, `services`, `database`, `states`, `keyboards` |
| База данных | `database/schema.sql` |
| Наполнение тестовыми данными | `database/seed.sql` |
| FSM-сценарии | `states/`, `handlers/feedback.py`, `handlers/admin.py`, `handlers/survey.py` |
| Rule-based классификация | `services/rule_based_service.py` |
| Гибридная маршрутизация | `services/intent_service.py`, `handlers/text_router.py` |
| Nudge-движок | `services/nudge_service.py` |
| Аналитика событий | `services/analytics_service.py`, таблица `user_events` |
| Админ-функции | `handlers/admin.py`, `services/admin_service.py` |
| Fallback без OpenAI | `services/rule_based_service.py`, `services/intent_service.py` |

---

## 13. Где используется OpenAI API

OpenAI API используется только в файле:

```text
services/openai_service.py
```

Функции:

- `classify_intent_ai(text)`;
- `categorize_feedback_ai(text)`;
- `simplify_initiative_ai(description)`;
- `generate_nudge_ai(nudge_type, context)`.

OpenAI не получает:

- telegram_id;
- username;
- номер телефона;
- ИИН;
- точный адрес;
- другие личные идентификаторы.

В OpenAI отправляется только текст сообщения или описание инициативы.

---

## 14. Как отключить OpenAI и проверить fallback-режим

1. Откройте `.env`.
2. Оставьте пустым:

```env
OPENAI_API_KEY=
```

3. Запустите бота:

```bash
python bot.py
```

4. Напишите свободный текст:

```text
хочу предложить поставить фонари во дворе
```

Бот должен определить интент и категорию через rule-based fallback.

В таблице `user_events` появятся события:

- `fallback_used`;
- при ошибке OpenAI — `openai_error`.

---

## 15. Как использовать user_events для раздела 3.6 диссертации

Таблица `user_events` позволяет считать:

| Метрика | Формула |
|---|---|
| Completion Rate | district_selected / bot_started |
| Initiative View Rate | initiative_viewed / initiatives_list_viewed |
| Feedback Submission Rate | feedback_submitted / feedback_started |
| Nudge Response Rate | действие после nudge_sent / nudge_sent |
| Unknown Intent Rate | unknown_intent / все события |
| OpenAI Usage Rate | openai_used / все события |
| Fallback Usage Rate | fallback_used / все события |

Команда `/stats` показывает часть этих метрик автоматически.

---

## 16. Как показать проект на защите

План демонстрации:

1. Показать архитектуру папок.
2. Показать `schema.sql` как доказательство проектирования БД.
3. Показать `rule_based_service.py` как авторский алгоритм.
4. Показать `nudge_service.py` как реализацию теории подталкивания.
5. Показать `openai_service.py` и объяснить, что AI — дополнительный модуль.
6. Запустить бота.
7. Пройти пользовательский сценарий.
8. Отключить OpenAI и показать, что бот работает.
9. Открыть `/stats` и показать метрики.
10. Объяснить, как `user_events` используется в главе 3.6 диссертации.

---

## 17. Ограничения MVP

- Нет полноценной веб-админки.
- Нет авторизации через официальный городской сервис.
- Нет реальной интеграции с городской платформой голосования.
- Инициативы загружаются вручную через seed или админ-команду.
- Метрики считаются на уровне прототипа.

---

## 18. Что можно развивать дальше

- веб-админка;
- личный кабинет пользователя;
- статус предложения;
- карта инициатив;
- A/B-тестирование nudge-сообщений;
- интеграция с официальными открытыми данными;
- автоматическая аналитика по районам;
- выгрузка отчетов для диссертации.

## Автоматические nudge-напоминания

В проект добавлен автоматический механизм напоминаний о сроках участия в инициативах. Он работает как фоновая задача вместе с long polling и не требует отдельного cron-сервера.

### Что нужно выполнить

1. В Supabase SQL Editor выполнить:

```text
database/reminder_upgrade.sql
```

2. В `.env` добавить:

```env
REMINDERS_ENABLED=true
REMINDER_CHECK_INTERVAL_MINUTES=60
REMINDER_DAYS_BEFORE=3
REMINDER_MAX_PER_RUN=50
REMINDER_STARTUP_DELAY_SECONDS=10
```

3. Перезапустить бота:

```bash
python bot.py
```

### Как протестировать быстро

Для теста можно временно поставить:

```env
REMINDER_CHECK_INTERVAL_MINUTES=1
REMINDER_DAYS_BEFORE=365
REMINDER_MAX_PER_RUN=5
```

Затем администратор может отправить команду:

```text
/run_reminders_now
```

Статистика доступна через:

```text
/reminder_stats
```

### Какие события фиксируются

```text
automatic_reminder_sent
automatic_reminder_error
automatic_reminder_skipped
nudge_shown
nudge_action_clicked
nudge_skipped
```

Этот механизм можно использовать в диссертации как явную реализацию nudge-типа `reminder / salience`: бот делает дедлайн участия заметным, предлагает простые действия и оставляет возможность пропустить сообщение.
