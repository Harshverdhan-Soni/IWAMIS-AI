# Deployment on the shared server (next to SAHAYAK-AI)

IWAMIS-AI never connects to the live IWAMS application. Start in **demo mode** (no database) to review
the UI; switch to **dump mode** after the restore.

## Quick start — demo mode (no database, no restore)
```bash
cd ~/projects/IWAMIS-AI && git pull
cp .env.example .env && nano .env            # set JWT_SECRET (openssl rand -base64 32 | tr -d '/+=')
docker compose -p iwamis up -d --build       # starts backend + frontend only (iwamis-db is profile "db")
docker compose -p iwamis exec iwamis-backend python cli.py create-user admin --role admin --name "Administrator"
docker compose -p iwamis exec iwamis-backend python cli.py create-user ee.demo --role ee --divisions 12,14
```
Open `http://192.168.3.2:3010`. Demo division ids: 12 Jammu South, 14 Kathua, 15 Udhampur, 21 Srinagar,
22 Anantnag, 23 Baramulla, 24 Rajouri, 31 Mechanical Jammu. Users and audit are stored in `./data/iwamis_state.db`.

## Dump mode (real data, offline snapshot)

Server: `192.168.3.2`, user `hwtuser2`. SAHAYAK-AI lives in `~/projects/SAHAYAK-AI` and is **not touched**.

| | SAHAYAK-AI (live) | IWAMIS-AI |
|---|---|---|
| Folder | `~/projects/SAHAYAK-AI` | `~/projects/IWAMIS-AI` |
| Compose project / network | default / `sahayak-net` | `iwamis` / `iwamis-net` |
| Containers | ihrms-postgres, sahayak-postgres, sahayak-backend, sahayak-frontend | iwamis-db, iwamis-backend, iwamis-frontend |
| Ports | 5434, 5436, 8000, 3000 | 5440 (localhost), 8010 (localhost), 3010 |
| DB storage | volumes ihrms_pgdata, sahayak_pgdata, hf_cache | bind folder `/home/hwtuser2/iwamis-data/pgdata` (root disk is ~95% full) |
| Secrets | `~/sahayak-deploy/.env` | `~/iwamis-deploy/.env` |

**Always pass `-p iwamis`** (or run from the IWAMIS-AI folder) so compose can never address SAHAYAK containers.

## 1. Preflight (read-only)
```bash
cd ~/projects && git clone https://github.com/Harshverdhan-Soni/IWAMIS-AI.git && cd IWAMIS-AI
bash scripts/check_server.sh
```
Stop if 5440/8010/3010 are in use or free disk is under ~10 GB.

## 2. Copy the dump (from the laptop, PowerShell)
```powershell
ssh hwtuser2@192.168.3.2 "mkdir -p ~/iwamis-data"
scp D:\wamis-work\jkpwd_2026_05_08_from_local.backup hwtuser2@192.168.3.2:~/iwamis-data/
```

## 3. Secrets
```bash
mkdir -p ~/iwamis-deploy && cp .env.example ~/iwamis-deploy/.env && chmod 600 ~/iwamis-deploy/.env
# fill passwords:  openssl rand -base64 24  (no quotes in values)
nano ~/iwamis-deploy/.env && cp ~/iwamis-deploy/.env .env
```

## 4. Restore (evening; container capped at 2 CPU / 4 GB)
```bash
bash scripts/setup_db.sh
```
Refuses to run if `iwamis_jkpwd` already exists. Produces `logs/rowcounts_*.csv`, `logs/freshness_*.csv`.

## 5. Start the app in dump mode
```bash
sed -i 's/^DATA_MODE=.*/DATA_MODE=dump/' .env
docker compose -p iwamis --profile db up -d --build
docker compose -p iwamis exec iwamis-backend python cli.py create-user admin --role admin --name "Administrator"
curl -s http://127.0.0.1:8010/api/health
```
Open `http://192.168.3.2:3010`. Create officer accounts with
`cli.py create-user ee.jammu --role ee --divisions 12,14` (division ids from `jkpwd.division`).

## LLM (shared host Ollama)
Phase 1 uses `llama3.1:8b`, which the shared Ollama already has — **no new model pull** (Ollama storage is on the nearly full root disk).
IWAMIS uses `keep_alive=5m`, so it never pins GPU memory used by SAHAYAK's 70B model. Set
`LLM_ENABLED=false` to run fully deterministic (no model at all) — answers are still correct,
just less conversational.

## Stop / remove (IWAMIS only)
```bash
docker compose -p iwamis down            # keeps the iwamis_pgdata volume
```

## GIS map base layer
The map's base tiles are loaded by each user's browser from `map.tile_url` in
`domains/wamis/domain.yaml` (default: OpenStreetMap). Browsers on a network without internet will
see the points on a plain grid. OpenStreetMap's public tile servers are for light use only — for
production, host a tile server inside the department network and set `tile_url` to it.

## Switching the server to real figures (figure integrity)

Run on the server as `hwtuser2`, in `~/IWAMIS-AI`. Touches only the `iwamis` compose project.

1. `git pull` · check the dump is there: `ls -lh ~/iwamis-data/` (else copy it — section 2).
2. In `.env` set real values for `IWAMIS_PG_SUPERUSER_PASSWORD`, `IWAMIS_RO_PASSWORD`, `IWAMIS_APP_PASSWORD`
   (`openssl rand -base64 24 | tr -d '/+='`), and check `IWAMIS_DUMP_DIR`, `IWAMIS_DUMP_FILE`, `IWAMIS_PGDATA_DIR`.
3. Restore (evening; 10–40 min; DB capped at 2 CPU / 4 GB): `bash scripts/setup_db.sh`
   — refuses to overwrite an existing restore; grants the read-only role only allow-listed tables and
   only their non-PII columns (`scripts/grants.sql`).
4. Switch to real data and forbid generated figures:
   ```bash
   sed -i 's/^DATA_MODE=.*/DATA_MODE=dump/; s/^REQUIRE_SOURCE_DATA=.*/REQUIRE_SOURCE_DATA=true/' .env
   docker compose -p iwamis --profile db up -d --build
   ```
5. Verify every analysis on the real data:
   `docker compose -p iwamis exec iwamis-backend python cli.py check-data`
   (report saved in `IWAMIS-AI/data/check_data_*.csv`). Any FAIL is fixed in the template — a card
   that cannot be computed shows "Data unavailable", never a made-up number.

Users and the audit log are kept (SQLite in `IWAMIS-AI/data/`).
