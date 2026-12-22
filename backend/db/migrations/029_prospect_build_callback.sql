-- A chat build reports back through the API with a token that is good for
-- this one build only, instead of raw SQL through a database connector
-- (which could read and change every table, and always pointed at
-- production). Only the token's SHA-256 is stored. See
-- routes/prospector_chat_routes.py.

alter table prospect_builds add column if not exists callback_hash text;
alter table prospect_builds add column if not exists callback_expires_at timestamptz;
