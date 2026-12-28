#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -v app_password="$APP_DB_PASSWORD" -v reader_password="$QUERY_READER_PASSWORD" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE querypilot_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE querypilot TO querypilot_app;
GRANT USAGE, CREATE ON SCHEMA public TO querypilot_app;
CREATE ROLE querypilot_reader LOGIN PASSWORD :'reader_password';
GRANT CONNECT ON DATABASE querypilot TO querypilot_reader;
GRANT USAGE ON SCHEMA public TO querypilot_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE querypilot_app IN SCHEMA public GRANT SELECT ON TABLES TO querypilot_reader;
SQL
