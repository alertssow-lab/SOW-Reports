# SOW Analytics - fleet report – Streamlit (online, for clients)

The same fleet report as the local dashboard, at a web link (`https://<name>.streamlit.app`).
It reads the site sheets of **itechscoutlabs@gmail.com** (filled every day by `RUN_DAILY_REPORT.bat`).
There is no sign-in: the link opens the dashboard straight away with every site.
A link ending in `?site=KIMIN` opens only that site (no Site box).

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
After `SWITCH_GOOGLE_ACCOUNT.bat` / `LOGIN_GOOGLE.bat` as itechscoutlabs@gmail.com:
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
* The list of sites: `dashboard_access.json` on GitHub → the app updates itself.
* New day's data shows within 5 minutes (Refresh: at once).
* The page shows each site's newest 120 days.
* Free Streamlit apps sleep after some days without visitors; the first visit wakes it (about 30 s).


## Fuel drop sheets (09-12-2026 - FPAS removed)
Each site gets its own Google Sheet "<site> Fuel Drop" from the daily run (the portal's
Suspected Fuel Drop report, with the fuel graph at that time). The dashboard finds them in
Google Drive by that name - nothing to set up. (Optional: run `make_streamlit_secrets.py`
again; it adds a `[drop_sheets]` part with their ids.) The old `[fpas_sheets]` part in
Secrets can be deleted.
