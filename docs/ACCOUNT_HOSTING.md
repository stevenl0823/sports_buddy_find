# Free hosting for Rally & Rep

GitHub Pages serves the website. Render Free runs the FastAPI service in Ohio. Neon Free stores player data in PostgreSQL. Firebase handles Google sign-in.

The [Render service](https://rally-rep-memphis.onrender.com/) also serves the web app directly. Before the database is connected it serves an isolated guest demo. The server cannot store player accounts on Render's temporary filesystem.

## Connect Neon

1. Use a dedicated database in a [Neon](https://console.neon.tech/) **Free** project. For a new database, the owner can initialize the schema once. The existing Memphis deployment already has its five tables.
2. Select **Connect**, choose the app's restricted read/write role, enable **Connection pooling**, then copy the PostgreSQL connection string with its TLS parameters. It contains a password. Keep it out of Git, screenshots, issue descriptions and chat.
3. In [Render Environment](https://dashboard.render.com/web/srv-dcee9bnf3r2c73ceg1p0/env), add the key `DATABASE_URL`, paste the URL as its value and select **Save and deploy**. Keep the public Firebase project ID `sportsbuddysignin` and allowed origin `https://stevenl0823.github.io`. Leave `RALLY_DATABASE_PATH` unset on Render.
4. Wait for [the health check](https://rally-rep-memphis.onrender.com/health) to report `ok`. The initial `waiting_for_database` state means only guest mode is available. Confirm a signed-out request to `/me` returns HTTP 401 and `/venues` responds with the venue catalog. A fresh database has zero player check-ins.
5. In [Firebase Authentication](https://console.firebase.google.com/project/sportsbuddysignin/authentication/providers), enable Google. Add `stevenl0823.github.io` and `rally-rep-memphis.onrender.com` to the authorized domains for the UIs you use. The domain list contains hostnames without protocols or paths. Google ID tokens are verified by FastAPI against the configured project. No Firebase administrator key is needed.
6. Once the service is ready and CI passes, merge the reviewed pull request into `main`. The Pages workflow publishes [the website](https://stevenl0823.github.io/sports_buddy_find/). This repository defaults to the Render API above. The optional Actions variable `RALLY_API_ORIGIN` overrides that address. Use only a trusted HTTPS origin because the client sends Firebase tokens there. Forks default to guest mode.

The existing API service uses manual deploys from the feature branch. After merging, set the service branch to `main` in Render settings before deleting the feature branch or deploying future updates. Do not create a second service from the blueprint for this deployment. The [blueprint](../render.yaml) describes the free configuration for a fresh deployment.

## Database permissions

The service login uses `USAGE` on the `rally_rep` schema and `SELECT`, `INSERT`, `UPDATE` and `DELETE` on its five tables. It does not need permission to create schemas, tables, databases or roles. Apply schema changes separately as the owner.

To set up a **new** database, run the PostgreSQL initialization in [src/database.py](../src/database.py) once as the owner, using the intended Firebase project. Then create a Neon read/write role scoped to `rally_rep` and use its pooled URL for Render. An empty installation needs `app_scope`, `users`, `team_sessions`, `active_checkins` and `buddy_connections`. Startup validates the Firebase project against `app_scope` even when the service login cannot create tables.

## Limits and privacy

- [Render Free](https://render.com/docs/free) sleeps after 15 minutes of inactivity. Waking up can take around one minute. The 750 monthly free instance hours are shared across the workspace. Other services count toward shared limits. Check the workspace's bandwidth and build-minute allowances before expanding use.
- [Neon Free](https://neon.com/pricing) limits monthly compute, data transfer and project storage. The application releases idle connections and uses transaction-local settings compatible with the pooled endpoint. API health checks do not hold a database connection open.
- Select only free plans and monitor usage. The configuration creates no paid disk, managed Render database or paid compute plan.
- The local demo uses SQLite. It is separate from Neon. Historical demo profiles are never imported into real accounts. Live profiles are scoped to one Firebase project.
- The server publishes a first name with a short suffix and the availability used in matches. Venue occupancy counts opt-in visits. Checkout and consent withdrawal immediately delete the stored visit. Visits stop counting at 90 minutes. Expired rows are removed on startup or the next occupancy or visit operation.
- Guest activity stays in the browser tab on hosted sites. A transient profile load can be retried. Check-ins, roster changes and preference updates are never automatically replayed.

## Verify with two players

Sign in from two browser profiles. Save overlapping availability and check the match cards. Opt in, check in and reload. Verify checkout remains available and that turning off sharing removes the visit. Join a session together and check that neither player can edit the other's settings. Restart the API and confirm preferences and session rosters survive. Google sign-in on the real domains requires a separate live verification.

## Development and CI

The tests simulate Firebase verification. GitHub Actions runs the browser tests and provisions PostgreSQL 16 for the database suite. To run those tests locally, set `RALLY_TEST_DATABASE_URL` to a disposable local PostgreSQL instance. The test administrator needs to create temporary databases and roles and switch to the temporary role. The tests remove these resources afterward. Never use a live connection string for testing.

```bash
source .venv/bin/activate
export RALLY_TEST_DATABASE_URL=postgresql://localhost/postgres
bash scripts/run_ci.sh
```

Without that test variable, the PostgreSQL integration tests are skipped locally. The default local app stores demo data in `sports_buddy.db`. For a separate local account-mode instance, set `RALLY_FIREBASE_PROJECT_ID` and either `DATABASE_URL` for PostgreSQL or `RALLY_DATABASE_PATH` for a separate SQLite file. Keep these values out of source control.
