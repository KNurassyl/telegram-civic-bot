-- =====================================================
-- UNIQUE NUDGE MODEL UPGRADE
-- Civic Readiness Score + Adaptive Nudge Selection
-- Explainable Nudge + Ethical Guardrail + District Report
-- =====================================================

-- 1. Дополнительные поля пользователя
alter table users
add column if not exists civic_readiness_score integer default 0;

alter table users
add column if not exists last_readiness_at timestamp;

alter table users
add column if not exists preferred_nudge_type varchar;

-- 2. История расчёта Civic Readiness Score
create table if not exists civic_readiness_scores (
    score_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    score integer not null,
    level varchar not null,
    metrics jsonb default '{}'::jsonb,
    explanation text,
    created_at timestamp default now()
);

create index if not exists idx_civic_readiness_scores_user_id
on civic_readiness_scores(user_id);

create index if not exists idx_civic_readiness_scores_score
on civic_readiness_scores(score);

create index if not exists idx_civic_readiness_scores_level
on civic_readiness_scores(level);

-- 3. Этическая проверка nudge-подсказок
create table if not exists ethical_nudge_checks (
    check_id serial primary key,
    user_id integer references users(user_id) on delete set null,
    initiative_id integer references initiatives(initiative_id) on delete set null,
    nudge_type varchar not null,
    screen varchar,
    passed boolean default false,
    has_skip_option boolean default true,
    uses_real_data boolean default false,
    pressure_level varchar default 'low',
    issues jsonb default '[]'::jsonb,
    message_preview text,
    created_at timestamp default now()
);

create index if not exists idx_ethical_nudge_checks_user_id
on ethical_nudge_checks(user_id);

create index if not exists idx_ethical_nudge_checks_nudge_type
on ethical_nudge_checks(nudge_type);

create index if not exists idx_ethical_nudge_checks_passed
on ethical_nudge_checks(passed);

-- 4. Дополняем nudge_exposures, если таблица уже была создана ранее
create table if not exists nudge_exposures (
    exposure_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    initiative_id integer references initiatives(initiative_id) on delete set null,
    nudge_type varchar not null,
    experiment_group varchar default 'control',
    screen varchar,
    shown_at timestamp default now(),
    clicked_at timestamp,
    skipped_at timestamp,
    response_action varchar,
    response_time_seconds integer,
    metadata jsonb default '{}'::jsonb,
    created_at timestamp default now()
);

alter table nudge_exposures
add column if not exists selected_by_algorithm boolean default true;

alter table nudge_exposures
add column if not exists readiness_score integer;

alter table nudge_exposures
add column if not exists ethical_check_id integer;

-- 5. Шаблоны для новых механизмов
insert into nudge_messages (type, text_ru, text_kz, trigger_condition, is_active)
values
(
    'civic_readiness',
    'Ваш индекс готовности показывает, какие шаги участия уже выполнены и какой следующий шаг можно сделать.',
    'Дайындық индексі қатысу қадамдарын көрсетеді.',
    'readiness_score_opened',
    true
),
(
    'explainable_nudge',
    'Вы можете узнать, почему бот показал именно эту подсказку.',
    'Бот неге дәл осы кеңесті көрсеткенін біле аласыз.',
    'explain_nudge_clicked',
    true
),
(
    'ethical_guardrail',
    'Каждая подсказка проверяется: нет давления, есть возможность пропустить, социальная норма основана на данных.',
    'Әр кеңес этикалық талаптар бойынша тексеріледі.',
    'ethical_nudge_clicked',
    true
),
(
    'district_problem_report',
    'Предложения пользователей преобразуются в аналитический отчёт по проблемам района.',
    'Пайдаланушы ұсыныстары аудан мәселелері бойынша есепке айналады.',
    'district_report_opened',
    true
)
on conflict do nothing;

-- 6. RLS
alter table civic_readiness_scores enable row level security;
alter table ethical_nudge_checks enable row level security;
alter table nudge_exposures enable row level security;
