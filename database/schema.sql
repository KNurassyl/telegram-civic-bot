create table if not exists districts (
    district_id serial primary key,
    name_ru varchar not null,
    name_kz varchar,
    is_active boolean default true
);

create table if not exists categories (
    category_id serial primary key,
    name_ru varchar not null,
    name_kz varchar,
    description text,
    is_active boolean default true
);

create table if not exists users (
    user_id serial primary key,
    telegram_id bigint unique not null,
    username varchar,
    language varchar default 'ru',
    district_id integer references districts(district_id),
    created_at timestamp default now(),
    last_active_at timestamp default now()
);

create table if not exists initiatives (
    initiative_id serial primary key,
    title varchar not null,
    short_description text not null,
    full_description text,
    ai_short_explanation text,
    district_id integer references districts(district_id),
    category_id integer references categories(category_id),
    status varchar default 'active',
    deadline date,
    official_url text,
    created_at timestamp default now(),
    updated_at timestamp default now()
);

create table if not exists feedback (
    feedback_id serial primary key,
    user_id integer references users(user_id),
    initiative_id integer references initiatives(initiative_id),
    district_id integer references districts(district_id),
    category_id integer references categories(category_id),
    feedback_text text not null,
    rule_category varchar,
    ai_summary text,
    ai_tone varchar,
    used_ai boolean default false,
    status varchar default 'new',
    created_at timestamp default now()
);

create table if not exists votes (
    vote_id serial primary key,
    user_id integer references users(user_id),
    initiative_id integer references initiatives(initiative_id),
    vote_type varchar default 'support',
    created_at timestamp default now(),
    unique(user_id, initiative_id, vote_type)
);

create table if not exists nudge_messages (
    nudge_id serial primary key,
    type varchar not null,
    text_ru text not null,
    text_kz text,
    trigger_condition varchar not null,
    is_active boolean default true,
    created_at timestamp default now()
);

create table if not exists user_events (
    event_id serial primary key,
    user_id integer references users(user_id),
    event_type varchar not null,
    initiative_id integer references initiatives(initiative_id),
    nudge_id integer references nudge_messages(nudge_id),
    metadata jsonb,
    created_at timestamp default now()
);

create table if not exists admin_users (
    admin_id serial primary key,
    telegram_id bigint unique not null,
    role varchar default 'admin',
    created_at timestamp default now()
);

create index if not exists idx_users_telegram_id on users(telegram_id);
create index if not exists idx_users_district_id on users(district_id);
create index if not exists idx_initiatives_district_status on initiatives(district_id, status);
create index if not exists idx_feedback_user_id on feedback(user_id);
create index if not exists idx_events_user_id on user_events(user_id);
create index if not exists idx_events_type on user_events(event_type);
create index if not exists idx_events_created_at on user_events(created_at);
