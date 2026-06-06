-- Automatic deadline reminder upgrade for Telegram Civic Bot.
-- Run this file once in Supabase SQL Editor after schema.sql and seed.sql.

create table if not exists reminder_logs (
    reminder_id serial primary key,
    user_id integer references users(user_id),
    initiative_id integer references initiatives(initiative_id),
    telegram_id bigint not null,
    reminder_type varchar not null default 'deadline',
    status varchar not null default 'sent',
    days_left integer,
    error_text text,
    created_at timestamp default now(),
    unique(user_id, initiative_id, reminder_type)
);

create index if not exists idx_reminder_logs_user_id on reminder_logs(user_id);
create index if not exists idx_reminder_logs_initiative_id on reminder_logs(initiative_id);
create index if not exists idx_reminder_logs_created_at on reminder_logs(created_at);
create index if not exists idx_reminder_logs_status on reminder_logs(status);

insert into nudge_messages (type, text_ru, text_kz, trigger_condition, is_active)
values
(
    'reminder',
    'До завершения участия осталось немного времени. Вы можете поддержать инициативу, оставить мнение или пропустить сообщение.',
    'Қатысу мерзімі жақында аяқталады. Бастаманы қолдауға, пікір қалдыруға немесе хабарламаны өткізіп жіберуге болады.',
    'automatic_deadline_reminder',
    true
)
on conflict do nothing;
