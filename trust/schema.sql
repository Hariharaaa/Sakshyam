-- Sakshyam trust-layer tables (Harishram B). Other teams' tables (reviews, watch_zones, official_stats, ...)
-- belong to their owners. No raw article text and no personal names are ever stored here.
create extension if not exists vector with schema extensions;

create table if not exists reports (
  report_id text primary key,
  publisher text not null,
  source_type text not null check (source_type in ('news', 'official_press_note', 'official_statistics')),
  url text,
  published_at timestamptz not null,
  headline text,                      -- always empty: headlines can carry names, so they are not stored
  is_crime_event boolean not null,
  crime_type text not null,
  kind text not null check (kind in ('incident', 'enforcement')),
  summary text not null,              -- name-scrubbed
  incident_date date,
  location_text text,
  police_station_text text,
  district_or_commissionerate text,
  quantity jsonb,
  attribution text not null,
  hedging boolean not null,
  denial boolean not null,
  method jsonb,
  extracted_by text not null,         -- model id, or 'rules' for the fallback
  validation_flags text[] not null default '{}',
  data_label text not null,           -- 'MOCK' or 'replayed_official'
  embedding extensions.vector(384),
  created_at timestamptz not null default now()
);

create table if not exists events (
  event_id text primary key,
  crime_type text not null,
  kind text not null,
  summary text not null,
  incident_date date not null,
  location_name text,
  police_station text,
  commissionerate text,
  lat double precision,               -- filled by the geocoder (Guru)
  lng double precision,
  geo_precision text,
  h3_cell text,
  evidence_label text not null check (evidence_label in
    ('Unverified', 'Reported', 'Corroborated', 'Officially confirmed', 'Debunked')),
  independent_origins int not null,
  origin_publishers text[] not null,
  report_count int not null,
  kind_mix jsonb not null,
  trust_reasons text[] not null,
  has_denial boolean not null,
  latest_published_at timestamptz not null,
  sources jsonb not null,
  data_label text not null,
  created_at timestamptz not null default now()
);

create table if not exists event_sources (
  event_id text not null references events on delete cascade,
  report_id text not null references reports on delete cascade,
  primary key (event_id, report_id)
);

-- Passport output only. Review decisions live in the review team's own table, so a re-run never
-- overwrites a reviewer's decision.
create table if not exists alerts (
  alert_id text primary key,
  area text not null,
  crime_type text not null,
  week_start date not null,
  observed int not null,
  baseline double precision not null,
  p_value double precision not null,
  event_ids text[] not null,
  passport_status text not null check (passport_status in ('held', 'needs_review')),
  flags text[] not null,
  checks jsonb not null,
  history jsonb,                      -- Passport inputs from earlier periods; send back on a re-run
  as_of date,                         -- replay date the Passport was computed for
  data_label text not null,
  created_at timestamptz not null default now()
);

create index if not exists events_area_week on events (commissionerate, crime_type, incident_date);
create index if not exists event_sources_report on event_sources (report_id);

-- RLS on with no policies: only the service role (backend) can read or write. Public and police views
-- are served through the backend API, which applies the view rules.
alter table reports enable row level security;
alter table events enable row level security;
alter table event_sources enable row level security;
alter table alerts enable row level security;
