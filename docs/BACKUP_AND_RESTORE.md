# Fresh Bites Gaming Zone — PostgreSQL Backup & Restore Guide

All player registrations, payments, timer attempts, leaderboard scores, spin results, coupons, quiz attempts, rewards, and admin audit logs are stored permanently in PostgreSQL.

## 1. Create a Backup (Dump)

Run this command from PowerShell (replace `freshbites_db` and `postgres` if you customized `.env`):

```powershell
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
pg_dump -U postgres -h localhost -F c -b -v -f "freshbites_backup_$timestamp.dump" freshbites_db
```

For a plain SQL backup (human-readable):

```powershell
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
pg_dump -U postgres -h localhost -f "freshbites_backup_$timestamp.sql" freshbites_db
```

## 2. Restore from a Backup

### Custom-format `.dump` file:
```powershell
createdb -U postgres -h localhost freshbites_db_restored
pg_restore -U postgres -h localhost -d freshbites_db_restored -v "freshbites_backup_YYYYMMDD_HHMMSS.dump"
```

### Plain `.sql` file:
```powershell
createdb -U postgres -h localhost freshbites_db_restored
psql -U postgres -h localhost -d freshbites_db_restored -f "freshbites_backup_YYYYMMDD_HHMMSS.sql"
```

## 3. Recommended Backup Schedule During Event Days
- Take a quick dump every 4 hours during the 3-day event.
- Save a final dump after each event day to a separate drive or cloud folder.
- Also back up `backend/media/` (which holds uploaded UPI QR images).

