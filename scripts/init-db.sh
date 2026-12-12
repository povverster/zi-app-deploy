#!/bin/sh
# Sourced by the PostgreSQL image only when initializing a fresh volume.
set -eu
psql --username postgres --dbname ziapp_staging --set ON_ERROR_STOP=1 <<'SQL'
\getenv app_password APP_PASSWORD
CREATE ROLE ziapp LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE ziapp_staging TO ziapp;
GRANT USAGE, CREATE ON SCHEMA public TO ziapp;
SQL
