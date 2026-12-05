#!/bin/bash
# Creates the unprivileged roles and both databases on first start.
set -euo pipefail

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres \
  -v owner_pw="$FINANCE_OWNER_PASSWORD" \
  -v app_pw="$FINANCE_APP_PASSWORD" \
  -v query_pw="$FINANCE_QUERY_PASSWORD" <<'SQL'
CREATE ROLE finance_owner LOGIN PASSWORD :'owner_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE finance_app   LOGIN PASSWORD :'app_pw'   NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE finance_query LOGIN PASSWORD :'query_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
ALTER ROLE finance_query SET default_transaction_read_only = on;
CREATE DATABASE finance OWNER finance_owner;
CREATE DATABASE finance_test OWNER finance_owner;
SQL

for database in finance finance_test; do
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$database" <<SQL
REVOKE ALL ON DATABASE $database FROM PUBLIC;
GRANT CONNECT ON DATABASE $database TO finance_app, finance_query;
ALTER SCHEMA public OWNER TO finance_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO finance_app, finance_query;
SQL
done
