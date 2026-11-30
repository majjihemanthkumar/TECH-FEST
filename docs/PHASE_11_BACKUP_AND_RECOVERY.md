# POLYTECHFEST 2026–27 — PHASE 11 BACKUP AND DISASTER RECOVERY

**Document:** Operational Backup, Integrity Verification & Disaster Recovery Plan  
**Phase:** 11 — Final System Hardening, Production Readiness & Deployment Preparation  
**RPO Target:** <= 6 Hours  
**RTO Target:** <= 30 Minutes  

---

## 1. Backup Strategy Overview

| Component | Backup Frequency | Method / Tool | Storage Destination | Retention Policy |
|---|---|---|---|---|
| **Production PostgreSQL Database** | Every 6 hours & prior to major events | `pg_dump` via `scripts/backup_database.py` | Local disk `/app/backups` + encrypted offsite S3 bucket | Keep 7 rolling daily backups, 4 weekly snapshots |
| **Development SQLite Database** | Nightly | SQLite Online Backup API (`scripts/backup_database.py`) | `./backups` | Keep 7 backups |
| **Uploads Directory (Attachments & QR codes)** | Daily | Tar archive (`tar -czf`) via `scripts/backup_database.py` | Offsite S3/MinIO bucket | Keep 14 daily archives |
| **Configuration & Secrets** | On every change | Encrypted password manager / secure key vault | Offline encrypted cold storage | Versioned |

---

## 2. Automated Backup Execution

### 2.1 Scheduled Cron Job Configuration
Add to system crontab (`crontab -e` on host):
```bash
# Execute automated backup every 6 hours (00:00, 06:00, 12:00, 18:00 IST)
0 */6 * * * docker compose -f /var/www/polyfest/docker-compose.yml exec -T app python scripts/backup_database.py >> /var/log/polyfest_backup.log 2>&1
```

### 2.2 Backup Verification & Manifest
Every backup run generates:
1. Database dump file: `database_YYYYMMDD_HHMMSS.db` (or `.sql`).
2. Uploads archive: `uploads_YYYYMMDD_HHMMSS.tar.gz`.
3. Manifest metadata: `manifest.json` recording:
   - Creation timestamp
   - Database engine (`postgresql` or `sqlite`)
   - File byte sizes
   - SHA256 integrity hashes for each archive file.

---

## 3. Disaster Recovery & Restoration Procedure

### 3.1 Non-Destructive Test Restoration
To test a backup archive without touching the active production database:
```bash
python scripts/restore_database.py /var/www/polyfest/backups/backup_20261030_103656
```
This script:
1. Re-computes SHA256 of the backup file and compares against `manifest.json`.
2. Restores into a temporary isolated test database (`./test_restored.db`).
3. Executes verification queries across `editions`, `users`, and `projects`.
4. Cleans up temporary test files.

### 3.2 Production Database Emergency Recovery
In case of catastrophic database corruption or server failure:
```bash
# 1. Stop web application to freeze state
docker compose stop app

# 2. Identify latest verified backup directory
LATEST_BACKUP=$(ls -d /var/www/polyfest/backups/backup_* | tail -n 1)

# 3. Restore PostgreSQL database
cat $LATEST_BACKUP/database_*.sql | docker compose exec -T db psql -U polyfest_user -d polyfest_db

# 4. Restore Uploads Directory
tar -xzf $LATEST_BACKUP/uploads_*.tar.gz -C /var/www/polyfest/

# 5. Restart application stack
docker compose start app

# 6. Verify health check
curl -f http://localhost:8000/api/health
```

---

## 4. Operational Recovery Targets

- **Recovery Point Objective (RPO):** Maximum 6 hours of data loss in a worst-case disaster scenario between automated backup cycles.
- **Recovery Time Objective (RTO):** Complete service restoration within 30 minutes using the documented Docker Compose restore workflow.
