-- Sakshyam backend tables (Harish Ram S) for project qwoopzpfkeqwuqnqizjs.
-- Creates ONLY these 7 tables. Does not touch reports, events, event_sources or alerts.
-- Row-level security on with no policies: only the service-role key can read or write.
-- Idempotent (IF NOT EXISTS): safe to run twice.

BEGIN;

CREATE TABLE IF NOT EXISTS sources (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	url TEXT NOT NULL, 
	source_type VARCHAR(30) NOT NULL, 
	active BOOLEAN NOT NULL, 
	last_fetched_at TIMESTAMP WITH TIME ZONE, 
	last_ok_at TIMESTAMP WITH TIME ZONE, 
	last_error TEXT, 
	consecutive_failures INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
ALTER TABLE sources ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS articles (
	id SERIAL NOT NULL, 
	record_id VARCHAR(100) NOT NULL, 
	source_id INTEGER, 
	outlet VARCHAR(200) NOT NULL, 
	url TEXT NOT NULL, 
	title TEXT NOT NULL, 
	published_at TIMESTAMP WITH TIME ZONE, 
	fetched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	source_type VARCHAR(30) NOT NULL, 
	raw_text TEXT, 
	status VARCHAR(30) NOT NULL, 
	data_label VARCHAR(30) NOT NULL, 
	commissionerate_hint VARCHAR(100), 
	origin_key VARCHAR(200), 
	report_id VARCHAR(100), 
	exported_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (record_id), 
	FOREIGN KEY(source_id) REFERENCES sources (id), 
	UNIQUE (url)
);
ALTER TABLE articles ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS areas (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	commissionerate VARCHAR(100), 
	police_station VARCHAR(200), 
	lat FLOAT, 
	lng FLOAT, 
	h3_cell VARCHAR(20), 
	active BOOLEAN NOT NULL, 
	PRIMARY KEY (id)
);
ALTER TABLE areas ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS official_stats (
	id SERIAL NOT NULL, 
	crime_type VARCHAR(40) NOT NULL, 
	area VARCHAR(100) NOT NULL, 
	period_start DATE NOT NULL, 
	period_end DATE NOT NULL, 
	count INTEGER NOT NULL, 
	source_name VARCHAR(300) NOT NULL, 
	source_url TEXT, 
	verified BOOLEAN NOT NULL, 
	is_mock BOOLEAN NOT NULL, 
	notes TEXT, 
	PRIMARY KEY (id)
);
ALTER TABLE official_stats ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS watch_zones (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	area VARCHAR(200) NOT NULL, 
	crime_types JSON NOT NULL, 
	view VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
ALTER TABLE watch_zones ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS reviews (
	id SERIAL NOT NULL, 
	alert_id VARCHAR(100) NOT NULL, 
	decision VARCHAR(10) NOT NULL, 
	reason TEXT NOT NULL, 
	reviewer VARCHAR(100) NOT NULL, 
	publish_public BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_reviews_alert_id ON reviews (alert_id);
ALTER TABLE reviews ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS change_log (
	id SERIAL NOT NULL, 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	actor VARCHAR(100) NOT NULL, 
	action VARCHAR(60) NOT NULL, 
	entity VARCHAR(40) NOT NULL, 
	entity_id VARCHAR(100) NOT NULL, 
	payload JSON NOT NULL, 
	prev_hash VARCHAR(64) NOT NULL, 
	hash VARCHAR(64) NOT NULL, 
	PRIMARY KEY (id)
);
ALTER TABLE change_log ENABLE ROW LEVEL SECURITY;

COMMIT;
