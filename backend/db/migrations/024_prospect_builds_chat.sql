-- "Build website" can also run as a Claude Code chat (a scheduled task with
-- an API trigger) instead of a Managed Agent. Such a build has mode 'chat',
-- a link to the chat, and is finished by the chat itself: it writes the demo
-- into prospect_demos and sets this row to done through the Supabase
-- connector. See backend/services/site_builder_chat.py.

alter table prospect_builds add column if not exists mode text not null default 'api';
alter table prospect_builds add column if not exists session_url text;
alter table prospect_builds drop constraint if exists prospect_builds_mode_check;
alter table prospect_builds add constraint prospect_builds_mode_check check (mode in ('api', 'chat'));
