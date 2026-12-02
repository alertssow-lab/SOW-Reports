# SoW Fleet report – Streamlit (online, for clients)

The same fleet report as the local dashboard, at a web link (`https://<name>.streamlit.app`).
It reads the site sheets of **alerts@techscoutlabs.com** (filled every day by `RUN_DAILY_REPORT.bat`).
Clients sign in with their company domain (`@somika.com`) or e-mail + a 6-digit code
(sent from alerts@'s Gmail) and see only their own sites (`dashboard_access.json`).

## Never put these in GitHub
`gsheet_oauth_client.json`, `gsheet_token.json`, `gsheet_sites.json`, `sow_credentials.txt`,
`smtp_password.txt`, `db_password.txt`, `.streamlit/secrets.toml`. The `.gitignore` here blocks them.
The Google login goes into **Streamlit's Secrets box** instead (private, not in GitHub).

## 1. Put this folder on GitHub (a NEW, clean repository)
1. github.com → **New repository** → name `sow-fleet-report` → **Private** → Create.
2. **Add file → Upload files** → drag in everything from this folder
   (`streamlit_app.py`, `sheet_rows.py`, `report_page.html`, `dashboard_access.json`,
   `requirements.txt`, `make_streamlit_secrets.py`, `README.md`, `.gitignore`, and the `.streamlit`
   folder with `config.toml`) → **Commit changes**.
   Only these files – not the SOW_Daily_Automation folder.

## 2. Make the Secrets text (on your PC)
After `SWITCH_GOOGLE_ACCOUNT.bat` / `LOGIN_GOOGLE.bat` as alerts@:
```
py -3.14 make_streamlit_secrets.py "C:\Users\kamle\Downloads\...\SOW_Daily_Automation"
```
It prints the text (Google login + the 8 sheet ids). Copy it.

## 3. Put it online
1. share.streamlit.io → sign in with GitHub → **Create app** → **Deploy a public app from GitHub**.
2. Repository `sow-fleet-report`, branch `main`, main file `streamlit_app.py`.
3. **Advanced settings → Secrets** → paste the text from step 2 → **Deploy**.
4. Your link: `https://<app-name>.streamlit.app` – send it to clients.

## Later
* Who sees what: edit `dashboard_access.json` on GitHub → the app updates itself.
* New day's data shows within 5 minutes (Refresh: at once).
* The page shows each site's newest 120 days.
* A sign-in lasts 48 hours (`session_hours` in dashboard_access.json). It is kept in the page
  address (`?s=...`), so reloading, reopening the tab or a bookmark stays signed in.
  It is also remembered in the browser, so closing the tab and opening the plain link again
  stays signed in (same person, same sites). Sign out ends it on that browser.
  Do not forward an address with ?s=... : whoever opens it is signed in as you until it expires.
* Free Streamlit apps sleep after some days without visitors; the first visit wakes it (about 30 s).
* `domain_login: true` = anyone who types a listed domain sees that company's sites.
  Safer: `"domain_login_except": ["techscoutlabs.com"]` or `"domain_login": false`.
