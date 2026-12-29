#!/bin/sh
# Sourced by the PostgreSQL image only when initializing a fresh volume.
set -eu
psql --username postgres --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 <<'SQL'
\getenv app_password APP_PASSWORD
CREATE ROLE ziapp LOGIN PASSWORD :'app_password';
SELECT format('GRANT CONNECT ON DATABASE %I TO ziapp', current_database()) \gexec
GRANT USAGE, CREATE ON SCHEMA public TO ziapp;
SQL
