-- Optional provisioning after 001_whatsapp.sql in the dedicated database.
-- Create the three least-privileged logins separately. Never use the project owner.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO wa_edge, wa_service, wa_job;
GRANT EXECUTE ON FUNCTION stop_owner(text,timestamptz), known_delivery(text) TO wa_edge;
GRANT EXECUTE ON FUNCTION stop_owner(text,timestamptz) TO wa_service;
GRANT SELECT,UPDATE ON owner_state TO wa_service;
GRANT INSERT,SELECT ON consent_event TO wa_service;
GRANT SELECT,INSERT,UPDATE ON reminder TO wa_service;
GRANT SELECT,INSERT,UPDATE,DELETE ON inbox,delivery TO wa_service;
GRANT SELECT ON preparation TO wa_service;
GRANT SELECT,INSERT,UPDATE,DELETE ON usage_counter,receipt TO wa_service,wa_job;
GRANT SELECT,INSERT,UPDATE ON source_cache TO wa_service,wa_job;
GRANT SELECT ON eligible_preparation TO wa_job;
GRANT SELECT (hint,kind) ON reminder TO wa_job;
GRANT SELECT,INSERT,UPDATE ON preparation TO wa_job;
