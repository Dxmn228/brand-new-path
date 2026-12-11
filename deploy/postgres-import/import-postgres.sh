#!/bin/sh
set -eu

dump=/data/brand_new_path-20261211-201332.sql
test -s "$dump" || { echo 'Import stopped: dump missing or empty.' >&2; exit 1; }

export PGHOST=cnpg-brand-rw
export PGPORT=5432
export PGDATABASE=brandnewpath
export PGUSER=brandpathuser
export PGPASSWORD="${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in Amvera runtime secrets}"
export PGCONNECT_TIMEOUT=10

tables=$(psql -X -w -At --set ON_ERROR_STOP=1 --command "SELECT count(*) FROM pg_catalog.pg_tables WHERE schemaname = 'public';")
if [ "$tables" != 0 ]; then
    echo 'Import skipped: the target database already contains tables in public.'
else
    psql -X -w --set ON_ERROR_STOP=1 --single-transaction --file "$dump"
    echo 'Import complete. Excursions in database:'
    psql -X -w --set ON_ERROR_STOP=1 --command 'SELECT count(*) FROM public.excursions;'
fi

unset PGPASSWORD POSTGRES_PASSWORD
status_handler=$(mktemp)
cat > "$status_handler" <<'EOF'
#!/bin/sh
printf 'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n'
EOF
chmod 700 "$status_handler"
exec busybox nc -lk -p 8000 -e "$status_handler"
