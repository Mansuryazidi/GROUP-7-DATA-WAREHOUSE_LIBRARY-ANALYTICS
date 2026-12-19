#!/usr/bin/env bash
# backup_recovery.sh - MySQL backup strategy for library_dw. Usage: ./backup_recovery.sh full|incremental|restore <file> | verify
# Schedule (cron):  0 1 * * 0  full  | 0 1 * * 1-6 differential (binlogs since last full) | */30 * * * * incremental (rotate binlog)
# Requires: log_bin=ON, binlog_expire_logs_seconds=1209600, credentials in ~/.my.cnf (chmod 600) of a backup-only account.
set -euo pipefail
DB=library_dw; DEST=${BACKUP_DIR:-/var/backups/library_dw}; TS=$(date +%Y%m%d_%H%M%S); mkdir -p "$DEST"/{full,binlog}
case "${1:-}" in
  full)  mysqldump --single-transaction --routines --triggers --events --set-gtid-purged=OFF "$DB" | gzip > "$DEST/full/${DB}_full_$TS.sql.gz"
         mysql -e "FLUSH BINARY LOGS"; sha256sum "$DEST/full/${DB}_full_$TS.sql.gz" > "$DEST/full/${DB}_full_$TS.sha256"
         find "$DEST/full" -name '*.sql.gz' -mtime +35 -delete ;;
  incremental) mysql -e "FLUSH BINARY LOGS"; cp -n /var/lib/mysql/binlog.[0-9]* "$DEST/binlog/" 2>/dev/null || true ;;
  restore) f=${2:?backup file}; sha256sum -c "${f%.sql.gz}.sha256"
         mysql -e "DROP DATABASE IF EXISTS ${DB}_restore; CREATE DATABASE ${DB}_restore"
         gunzip -c "$f" | mysql "${DB}_restore"
         echo "Restored into ${DB}_restore - verify, then RENAME/swap; replay binlogs with: mysqlbinlog $DEST/binlog/binlog.* --start-datetime='<full backup time>' --stop-datetime='<failure time>' | mysql ${DB}_restore" ;;
  verify) for t in fact_book_loan fact_digital_download fact_room_booking dim_student; do
            echo "$t: live=$(mysql -N -e "SELECT COUNT(*) FROM $DB.$t") restored=$(mysql -N -e "SELECT COUNT(*) FROM ${DB}_restore.$t")"; done ;;
  *) echo "usage: $0 full|incremental|restore <file>|verify"; exit 1 ;;
esac
