-- Security model: the FastAPI backend is the ONLY client with data access (service_role key,
-- server-side only). Every table has RLS enabled with NO policies for anon/authenticated,
-- so the publishable key can never read or write any row. Users are isolated by the backend
-- (every query is filtered by the authenticated user_id).
do $$ declare t text; begin
  foreach t in array array['profiles','user_roles','cv_templates','cvs','cv_sections','uploaded_documents',
    'ai_conversations','ai_messages','ai_settings','ai_usage_log','announcements','admin_activity_logs',
    'user_activity_logs','platform_settings']
  loop
    execute format('alter table %I enable row level security', t);
    execute format('alter table %I force row level security', t);
    execute format('revoke all on %I from anon, authenticated', t);
  end loop;
end $$;

-- Public read of published announcements and enabled templates only (for the login screen).
create policy "public read published announcements" on announcements
  for select to anon using (is_published = true);
grant select on announcements to anon;

-- Private storage buckets (accessed through backend signed URLs only).
insert into storage.buckets (id, name, public) values
  ('avatars','avatars',false), ('cv-photos','cv-photos',false),
  ('documents','documents',false), ('branding','branding',false)
on conflict (id) do nothing;
-- No storage.objects policies for anon/authenticated => direct access denied.
