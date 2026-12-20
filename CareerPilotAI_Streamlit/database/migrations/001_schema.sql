-- CareerPilot AI schema. Run in Supabase SQL Editor (in order: 001, 002, 003).
create extension if not exists "pgcrypto";

create or replace function set_updated_at() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;

create table if not exists profiles (
  id uuid primary key default gen_random_uuid(),
  username text not null unique check (char_length(username) between 3 and 40),
  password_hash text not null,
  full_name text,
  email text,
  phone text,
  headline text,
  bio text,
  avatar_path text,
  is_active boolean not null default true,
  reset_token_hash text,
  reset_token_expires timestamptz,
  last_login_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists profiles_username_lower on profiles (lower(username));

create table if not exists user_roles (
  user_id uuid primary key references profiles(id) on delete cascade,
  role text not null default 'user' check (role in ('user','admin')),
  created_at timestamptz not null default now()
);

create table if not exists cv_templates (
  id text primary key,
  name text not null,
  description text,
  accent_color text default '#10b981',
  is_enabled boolean not null default true,
  sort_order int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists cvs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references profiles(id) on delete cascade,
  title text not null default 'Untitled CV',
  template_id text not null default 'modern' references cv_templates(id),
  personal jsonb not null default '{}'::jsonb,
  settings jsonb not null default '{"margin":18}'::jsonb,
  photo_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists cvs_user_idx on cvs(user_id);

create table if not exists cv_sections (
  id uuid primary key default gen_random_uuid(),
  cv_id uuid not null references cvs(id) on delete cascade,
  section_type text not null check (section_type in
    ('summary','education','experience','skills','projects','certifications','languages','achievements')),
  content jsonb not null default '[]'::jsonb,
  position int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (cv_id, section_type)
);
create index if not exists cv_sections_cv_idx on cv_sections(cv_id);

create table if not exists uploaded_documents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references profiles(id) on delete cascade,
  filename text not null,
  storage_path text not null,
  mime_type text,
  size_bytes bigint,
  extracted_text text,
  parsed_data jsonb,
  status text not null default 'uploaded' check (status in ('uploaded','parsed','approved','failed')),
  created_at timestamptz not null default now()
);
create index if not exists uploaded_documents_user_idx on uploaded_documents(user_id);

create table if not exists ai_conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references profiles(id) on delete cascade,
  title text not null default 'New conversation',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ai_conversations_user_idx on ai_conversations(user_id);

create table if not exists ai_messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references ai_conversations(id) on delete cascade,
  user_id uuid not null references profiles(id) on delete cascade,
  role text not null check (role in ('user','assistant','tool')),
  content text not null,
  tokens int,
  created_at timestamptz not null default now()
);
create index if not exists ai_messages_conv_idx on ai_messages(conversation_id, created_at);

create table if not exists ai_settings (
  id int primary key default 1 check (id = 1),
  provider text not null default 'gemini',
  model text not null default 'gemini-3.5-flash-lite',
  api_key_encrypted text,
  enabled boolean not null default false,
  system_instructions text not null default 'You are CareerPilot AI, a professional career coach. Use the tools to read the user''s real CV before answering. Be concise, specific and honest.',
  daily_limit_per_user int not null default 50,
  last_error text,
  last_error_at timestamptz,
  total_requests bigint not null default 0,
  total_errors bigint not null default 0,
  updated_at timestamptz not null default now()
);

create table if not exists ai_usage_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references profiles(id) on delete set null,
  kind text not null,
  success boolean not null default true,
  error text,
  created_at timestamptz not null default now()
);
create index if not exists ai_usage_user_day on ai_usage_log(user_id, created_at);

create table if not exists announcements (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  body text not null,
  is_published boolean not null default false,
  created_by uuid references profiles(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists admin_activity_logs (
  id uuid primary key default gen_random_uuid(),
  admin_id uuid references profiles(id) on delete set null,
  action text not null,
  target text,
  details jsonb,
  created_at timestamptz not null default now()
);
create index if not exists admin_logs_created on admin_activity_logs(created_at desc);

create table if not exists user_activity_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references profiles(id) on delete cascade,
  action text not null,
  details jsonb,
  created_at timestamptz not null default now()
);
create index if not exists user_logs_created on user_activity_logs(created_at desc);

create table if not exists platform_settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);

do $$ declare t text; begin
  foreach t in array array['profiles','cv_templates','cvs','cv_sections','ai_conversations','announcements','ai_settings','platform_settings']
  loop execute format('drop trigger if exists trg_%1$s_updated on %1$s; create trigger trg_%1$s_updated before update on %1$s for each row execute function set_updated_at();', t); end loop;
end $$;
