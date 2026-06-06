-- Research/Nudge upgrade for the master's MVP
-- Run this file in Supabase SQL Editor after schema.sql, seed.sql, nudge/reminder upgrades.

-- 1) User-level experimental and behavioral fields.
alter table users
add column if not exists experiment_group varchar default 'control';

alter table users
add column if not exists behavior_segment varchar default 'new_user';

alter table users
add column if not exists last_segmented_at timestamp;

-- Fill experiment groups deterministically for existing users.
update users
set experiment_group = case
    when mod(user_id, 6) = 0 then 'control'
    when mod(user_id, 6) = 1 then 'simplification'
    when mod(user_id, 6) = 2 then 'social_norm'
    when mod(user_id, 6) = 3 then 'reminder'
    when mod(user_id, 6) = 4 then 'commitment'
    else 'personalization'
end
where experiment_group is null or experiment_group = '';

-- 2) Dedicated nudge exposure table.
create table if not exists nudge_exposures (
    exposure_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    initiative_id integer references initiatives(initiative_id) on delete set null,
    nudge_type varchar not null,
    experiment_group varchar default 'control',
    screen varchar not null,
    shown_at timestamp default now(),
    clicked_at timestamp,
    skipped_at timestamp,
    response_action varchar,
    response_time_seconds integer,
    metadata jsonb default '{}'::jsonb
);

create index if not exists idx_nudge_exposures_user_id on nudge_exposures(user_id);
create index if not exists idx_nudge_exposures_initiative_id on nudge_exposures(initiative_id);
create index if not exists idx_nudge_exposures_type on nudge_exposures(nudge_type);
create index if not exists idx_nudge_exposures_group on nudge_exposures(experiment_group);

-- 3) Implementation intention / planned action table.
create table if not exists user_action_plans (
    plan_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    initiative_id integer references initiatives(initiative_id) on delete cascade,
    planned_action varchar default 'return_to_initiative',
    planned_at timestamp not null,
    status varchar default 'planned',
    created_at timestamp default now(),
    completed_at timestamp,
    metadata jsonb default '{}'::jsonb
);

create index if not exists idx_user_action_plans_user_id on user_action_plans(user_id);
create index if not exists idx_user_action_plans_status_time on user_action_plans(status, planned_at);

-- 4) Digital behavioral segments.
create table if not exists user_segments (
    segment_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    segment varchar not null,
    reason text,
    metrics jsonb default '{}'::jsonb,
    created_at timestamp default now()
);

create index if not exists idx_user_segments_user_id on user_segments(user_id);
create index if not exists idx_user_segments_segment on user_segments(segment);

-- 5) Pre/post and SUS survey results.
create table if not exists usability_surveys (
    survey_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    survey_type varchar not null, -- pre, post_sus, post_perception
    answers jsonb not null default '{}'::jsonb,
    sus_score numeric,
    created_at timestamp default now()
);

create index if not exists idx_usability_surveys_user_id on usability_surveys(user_id);
create index if not exists idx_usability_surveys_type on usability_surveys(survey_type);

-- 6) Make reminder_logs compatible with the latest automatic reminder code.
create table if not exists reminder_logs (
    reminder_id serial primary key,
    user_id integer references users(user_id) on delete cascade,
    initiative_id integer references initiatives(initiative_id) on delete cascade,
    telegram_id bigint,
    reminder_type varchar default 'deadline',
    days_left integer,
    status varchar default 'sent',
    error_text text,
    sent_at timestamp,
    message_id bigint,
    initiative_title text,
    metadata jsonb default '{}'::jsonb,
    created_at timestamp default now()
);

alter table reminder_logs add column if not exists telegram_id bigint;
alter table reminder_logs add column if not exists error_text text;
alter table reminder_logs add column if not exists sent_at timestamp;
alter table reminder_logs add column if not exists message_id bigint;
alter table reminder_logs add column if not exists initiative_title text;
alter table reminder_logs add column if not exists metadata jsonb default '{}'::jsonb;

create unique index if not exists reminder_logs_unique_deadline
on reminder_logs(user_id, initiative_id, reminder_type);

-- 7) Optional RLS enablement. Use service key in backend.
alter table nudge_exposures enable row level security;
alter table user_action_plans enable row level security;
alter table user_segments enable row level security;
alter table usability_surveys enable row level security;
alter table reminder_logs enable row level security;

-- 8) Additional nudge templates.
insert into nudge_messages(type, text_ru, text_kz, trigger_condition)
values
('implementation_intention', 'Вы можете выбрать удобное время, чтобы вернуться к инициативе позже.', 'Бастамаға кейін оралу үшін ыңғайлы уақытты таңдауға болады.', 'initiative_card'),
('adaptive_observer', 'Вы можете сначала узнать, почему эта инициатива важна, а решение принять позже.', 'Алдымен бастаманың неге маңызды екенін біліп, шешімді кейін қабылдай аласыз.', 'adaptive'),
('adaptive_skipper', 'Вы можете выбирать только те темы, которые действительно важны для вас.', 'Сіз өзіңіз үшін маңызды тақырыптарды ғана таңдай аласыз.', 'adaptive'),
('district_relevance', 'Эта инициатива относится к вашему району и похожим темам, которые пользователи уже отмечали в предложениях.', 'Бұл бастама сіздің ауданыңызға және пайдаланушылар ұсыныстарда белгілеген ұқсас тақырыптарға қатысты.', 'why_important')
on conflict do nothing;
