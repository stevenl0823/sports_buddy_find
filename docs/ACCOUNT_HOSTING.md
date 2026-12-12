# Hosting Rally & Rep with individual profiles

Use a single FastAPI worker and a durable, writable SQLite disk. The worker maintains an in-memory index of the data. Use a separate database for live players so the local demo never reads their data. The hosted service can serve both the web app and the API. GitHub Pages can also use that API.

## Choose a mode

| Mode | Sign-in | Data |
| --- | --- | --- |
| Local default | Continue as guest | FastAPI uses seeded demo data and sports_buddy.db |
| Pages without an API | Continue as guest | Sample data in the current browser tab |
| Hosted server or connected Pages | Google through Firebase | Profiles, saved availability, active visits, connections and sessions in the live database |
| Guest on a connected site | Continue as guest | Sample data stays in the tab and does not count toward live occupancy |

## Start the authenticated service

Use Python 3.11 or newer. From the repository root, activate a virtual environment and run the commands below. On a host, replace the local database path with a persistent mount. Keep the server limited to one worker and one instance.

```bash
python -m pip install -r requirements.txt
export RALLY_MODE=live
export RALLY_FIREBASE_PROJECT_ID=sportsbuddysignin
export RALLY_DATABASE_PATH="$PWD/players.db"
export RALLY_ALLOWED_ORIGIN=https://stevenl0823.github.io
python -m uvicorn src.main:app --host 127.0.0.1 --port 3000 --workers 1
```

Setting a database path without a Firebase project stops startup. A database is bound to its original app mode and Firebase project. Select a fresh file for the first live deployment. Older, unmarked databases are treated as demo data.

The project ID must match the public Firebase web app configuration in [auth-config.js](../src/web/auth-config.js). The server verifies Firebase ID tokens with Google's public signing certificates. No service-account key belongs in this repository. In Firebase Authentication, enable Google and authorize the domains used to open the app, including `stevenl0823.github.io` and the server hostname if it serves the UI directly. Use `localhost` for a local test.

## Deploy

The optional [Render blueprint](../render.yaml) defines a **billable** starter service and 1 GB disk at `/var/data`. Review workspace and cost before applying. A free service's ephemeral filesystem cannot retain this SQLite database. Another suitable host can run the same launch command with a persistent mount and TLS.

1. Deploy the reviewed branch and verify that `GET /health` returns 200, `GET /me` without a token returns 401 and the live venue list starts with zero check-ins.
2. For GitHub Pages, set the repository Actions variable `RALLY_API_ORIGIN` to the API's exact HTTPS origin with no path. The browser sends Firebase tokens there, so use only a server you control. Run **Deploy Live Web App to GitHub Pages** for the branch with these changes. Without the variable the generated bundle opens in guest-only mode.
3. Sign in from two different browser profiles. Save overlapping availability, check the matches and verify that changing one player's settings leaves the other profile intact. Opt in, check in, reload and check out. Check that withdrawing consent removes the visit. Confirm that guest changes never reach the live account.
4. Restart the server and verify that saved preferences survive and expired check-ins disappear. Keep backups protected as private data and observe the check-in retention period.

## What is shared

The API creates a stable player ID from the Firebase project and subject. A first name and short suffix identify the player. Other signed-in players can see compatible availability, preferred venue and group session details. Guests cannot read player data. Exact GPS coordinates, login email and raw Firebase subject stay out of the public profile.

Occupancy counts opt-in visits, not a facility's turnstile total. A visit stops counting exactly 90 minutes after check-in. The interface refreshes occupancy when the tab opens, on return to the page and every 30 seconds while visible. Checkout and consent withdrawal delete the persisted row immediately. Expired rows are removed at startup or on the next visit or occupancy operation.

The automated account tests use simulated Google responses, real application routing, SQLite, and a browser loading the Pages bundle from a different origin. A live account check still requires an authorized Firebase domain and a deployed API.
