#!/bin/bash
# The vector extension needs a superuser to install; migrations then only check that it is there.
set -euo pipefail

for database in finance finance_test; do
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$database" -c "CREATE EXTENSION IF NOT EXISTS vector"
done
