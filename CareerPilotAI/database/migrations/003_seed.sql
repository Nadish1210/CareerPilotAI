insert into cv_templates (id,name,description,accent_color,sort_order) values
 ('modern','Modern Professional','Two-column layout with emerald accents','#10b981',1),
 ('corporate','Corporate','Classic navy header, conservative structure','#1e3a8a',2),
 ('minimalist','Minimalist','Clean typography, lots of white space','#334155',3),
 ('executive','Executive','Serif headings, authoritative tone','#7c2d12',4),
 ('creative','Creative','Bold colour sidebar for design roles','#0d9488',5),
 ('ats','ATS-Friendly','Single column, plain text, no graphics','#000000',6)
on conflict (id) do nothing;
insert into ai_settings (id) values (1) on conflict (id) do nothing;
insert into platform_settings (key,value) values
 ('site_name','"CareerPilot AI"'),('footer_text','"Developed by Nadish"'),
 ('registration_open','true'),('business_logo_path','null'),('admin_avatar_path','null')
on conflict (key) do nothing;
-- The first admin is created by the backend: see docs/SETUP.md (python -m app.create_admin).
