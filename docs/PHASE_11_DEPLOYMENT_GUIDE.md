# POLYTECHFEST 2026–27 — PHASE 11 DEPLOYMENT GUIDE

**Phase:** 11 — Final System Hardening, Production Readiness & Deployment Preparation  
**Target Environment:** Linux (Ubuntu 22.04 LTS / Debian 12), Docker & Docker Compose  
**Database:** PostgreSQL 16  
**Proxy:** Nginx with TLS Termination  

---

## 1. Hosting Architecture Evaluation

Before selecting a deployment option, three low-cost hosting models were evaluated:

| Infrastructure Option | Estimated Monthly Cost | Performance & Scalability | High Availability / Backups | Recommendation |
|---|---|---|---|---|
| **Option A: Single Cloud VPS (e.g. Hetzner / DigitalOcean 8GB RAM, 4 vCPU)** | ~$20–$35 / month | Dedicated CPU/RAM, runs Docker Compose (FastAPI, PostgreSQL, Redis, Nginx) with ease. | Automated nightly disk snapshots, daily local DB dumps. | **Recommended for Initial Production Launch** |
| **Option B: Managed App Platform (e.g. Render / Railway + Managed Postgres)** | ~$45–$80 / month | Auto-scaling web containers, managed PostgreSQL connection pooling. | Managed automated daily backups, zero OS maintenance. | Viable alternative for minimal sysadmin overhead |
| **Option C: Free Tiers (e.g. Render Free + Supabase Free)** | $0 / month | Severe limitations: Cold-start latency (50s), connection pooling limits, 500MB DB limit, no SLA. | Lack point-in-time recovery and SLA. | **Not Recommended for Live State Events** |

---

## 2. Production Deployment Steps

### 2.1 Server Provisioning & Prerequisites
On the target production host (Ubuntu 22.04 LTS):
```bash
# 1. Update OS and install Docker & Docker Compose
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git ufw fail2ban
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# 2. Configure Firewall (UFW)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 2.2 Clone Repository & Configure Environment
```bash
# Clone to /var/www/polyfest
sudo git clone https://github.com/dte-karnataka/polyfest.git /var/www/polyfest
cd /var/www/polyfest

# Copy production environment template
cp .env.production.example .env.production

# Generate secure cryptographic key
export SECRET_KEY=$(openssl rand -hex 32)
sed -i "s/REPLACE_WITH_CRYPTOGRAPHICALLY_SECURE_64_CHAR_KEY/$SECRET_KEY/" .env.production

# Set strong PostgreSQL password
export DB_PASS=$(openssl rand -base64 24)
sed -i "s/REPLACE_WITH_STRONG_DB_PASSWORD/$DB_PASS/" .env.production
```

### 2.3 SSL / TLS Certificate Setup (Let's Encrypt)
```bash
sudo apt install -y certbot
sudo certbot certonly --standalone -d techfest.dtek.karnataka.gov.in

# Link certificates into nginx/ssl directory
mkdir -p nginx/ssl
sudo cp /etc/letsencrypt/live/techfest.dtek.karnataka.gov.in/fullchain.pem nginx/ssl/
sudo cp /etc/letsencrypt/live/techfest.dtek.karnataka.gov.in/privkey.pem nginx/ssl/
```

### 2.4 Deploying Application Stack
```bash
# Build and launch Docker Compose services in background
docker compose up -d --build

# Verify running containers
docker compose ps

# Verify database migrations executed cleanly
docker compose exec app alembic current
```

---

## 3. Post-Deployment Verification

Execute the live health-check and verification suite:
```bash
# 1. Health check
curl -f http://localhost:8000/api/health

# 2. Verify security response headers
curl -I https://techfest.dtek.karnataka.gov.in/api/health

# 3. Execute Phase 11 acceptance verification inside container
docker compose exec app python scripts/verify_phase11_live.py
```

---

## 4. Rollback Procedure

If a deployment encounters critical issues:
```bash
# 1. Revert to previous Git release commit
git checkout <PREVIOUS_STABLE_COMMIT>

# 2. Revert database migration if necessary
docker compose exec app alembic downgrade -1

# 3. Rebuild and restart containers
docker compose up -d --build
```
