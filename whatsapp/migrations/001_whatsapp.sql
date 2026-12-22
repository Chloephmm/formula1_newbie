-- Run once as the migration owner in a dedicated WhatsApp database.
CREATE TABLE owner_state (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 consent_state text NOT NULL DEFAULT 'off' CHECK (consent_state IN ('off','on','stopped')),
 disclosure_version text, consent_at timestamptz, stopped_at timestamptz,
 changed_at timestamptz, offered_at timestamptz, last_inbound_at timestamptz,
 context jsonb, context_until timestamptz
);
INSERT INTO owner_state DEFAULT VALUES;
CREATE TABLE consent_event (
 message_id text PRIMARY KEY, action text NOT NULL, disclosure_version text NOT NULL,
 occurred_at timestamptz NOT NULL
);
CREATE TABLE inbox (
 message_id text PRIMARY KEY, state text NOT NULL, lease_until timestamptz, reply_id text UNIQUE,
 received_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
);
CREATE TABLE reminder (
 season int NOT NULL, round_no int NOT NULL, kind text NOT NULL CHECK(kind IN ('weekend','race')),
 due_at timestamptz NOT NULL, state text NOT NULL, generation int NOT NULL DEFAULT 1,
 start_at timestamptz NOT NULL, circuit_id text NOT NULL, race_name text NOT NULL,
 hint uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(), verified_at timestamptz,
 PRIMARY KEY(season,round_no,kind), CHECK (due_at<start_at)
);
CREATE TABLE preparation (
 hint uuid PRIMARY KEY, state text NOT NULL, variant text, trace jsonb,
 created_at timestamptz DEFAULT now()
);
CREATE TABLE delivery (
 attempt_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), logical_key text NOT NULL,
 generation int NOT NULL, provider_message_id text UNIQUE, state text NOT NULL, error_code text,
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(logical_key,generation)
);
CREATE TABLE source_cache (
 cache_key text PRIMARY KEY, payload jsonb NOT NULL, fetched_at timestamptz NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE usage_counter (bucket text PRIMARY KEY, used int NOT NULL, expires_at timestamptz NOT NULL);
CREATE TABLE receipt (nonce text PRIMARY KEY, created_at timestamptz DEFAULT now());

-- Use an EXECUTE-only role at the edge. Restrict name lookup to trusted objects.
CREATE FUNCTION stop_owner(mid text, occurred timestamptz) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
 PERFORM 1 FROM owner_state FOR UPDATE;
 INSERT INTO consent_event VALUES(mid,'STOP','v1',occurred) ON CONFLICT DO NOTHING;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE owner_state SET consent_state='stopped', stopped_at=occurred,changed_at=occurred,
 offered_at=NULL,context=NULL,context_until=NULL
 WHERE changed_at IS NULL OR changed_at<=occurred;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE reminder SET state='cancelled',verified_at=NULL WHERE state='pending';
 RETURN true;
END $$;
CREATE FUNCTION known_delivery(mid text) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT EXISTS(SELECT 1 FROM delivery WHERE provider_message_id=mid)
$$;
REVOKE ALL ON FUNCTION stop_owner(text,timestamptz), known_delivery(text) FROM PUBLIC;
CREATE VIEW eligible_preparation AS
 SELECT r.* FROM reminder r, owner_state o
 WHERE r.state='pending' AND r.verified_at IS NOT NULL AND o.consent_state='on'
 AND o.consent_at<=r.due_at;
