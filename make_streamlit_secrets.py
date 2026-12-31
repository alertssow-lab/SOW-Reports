"""Prints the text to paste into Streamlit Cloud > Settings > Secrets, made from the
files in your SOW_Daily_Automation folder (after LOGIN_GOOGLE.bat as itechscoutlabs@gmail.com):
    gsheet_oauth_client.json   gsheet_token.json   gsheet_sites.json

    py -3.14 make_streamlit_secrets.py "C:\\...\\SOW_Daily_Automation"

The text is also saved as .streamlit/secrets.toml here, for running the app on
this PC. Both are private: never upload them to GitHub (.gitignore blocks them)."""
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
client = json.loads((folder / "gsheet_oauth_client.json").read_text())
client = client.get("installed") or client.get("web") or client
token = json.loads((folder / "gsheet_token.json").read_text())
_reg_file = folder / "gsheet_sites.json"       # may be missing in a fresh copy of the folder (18-12-2026)
reg = json.loads(_reg_file.read_text()) if _reg_file.exists() else {}
sheets = dict(reg.get("sheets", {}) if "sheets" in reg else {k: v for k, v in reg.items() if isinstance(v, str)})
try:                                    # the sheets pinned in config.py (GSHEETS) win, as in the automation
    sys.path.insert(0, str(folder))
    import config as _cfg
    sheets.update({k: v for k, v in getattr(_cfg, "GSHEETS", {}).items() if isinstance(v, str) and v})
except Exception as e:
    print(f"# (config.py not read: {e})", file=sys.stderr)


def _drive_lookup(names):
    """{site: id} of the sheets "<site> <suffix>" in this Google account, the one in
    SOW_Portal_Archive / <site> first (the new ones), else the newest. {} if Drive cannot be asked."""
    try:
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.credentials import Credentials
        cr = Credentials(None, refresh_token=token["refresh_token"], token_uri=token.get("token_uri", "https://oauth2.googleapis.com/token"),
                         client_id=token.get("client_id") or client["client_id"],
                         client_secret=token.get("client_secret") or client["client_secret"])
        s = AuthorizedSession(cr)
        url = "https://www.googleapis.com/drive/v3/files"
        out = {}
        for site, title in names:
            r = s.get(url, params={"q": "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false and 'me' in owners "
                                        f"and name = '{title.replace(chr(39), chr(92) + chr(39))}'",
                                   "fields": "files(id,parents,modifiedTime)", "orderBy": "modifiedTime desc"}).json()
            files = r.get("files", [])
            best = None
            for f in files:
                for par in f.get("parents", []):
                    pf = s.get(f"{url}/{par}", params={"fields": "name,parents"}).json()
                    if pf.get("name") == site:
                        best = best or f
            best = best or (files[0] if files else None)
            if best:
                out[site] = best["id"]
        return out
    except Exception as e:
        print(f"# (Google Drive not asked: {type(e).__name__}: {e})", file=sys.stderr)
        return {}


def _login_check():
    """Is the Google login in gsheet_token.json alive, and whose is it? (user 26-12-2026)
    -> (email or None, error text or None)"""
    try:
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.credentials import Credentials
        cr = Credentials(None, refresh_token=token["refresh_token"], token_uri=token.get("token_uri", "https://oauth2.googleapis.com/token"),
                         client_id=token.get("client_id") or client["client_id"],
                         client_secret=token.get("client_secret") or client["client_secret"])
        r = AuthorizedSession(cr).get("https://www.googleapis.com/drive/v3/about", params={"fields": "user(emailAddress)"})
        return (r.json().get("user", {}).get("emailAddress") if r.ok else None), (None if r.ok else f"HTTP {r.status_code}")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


_who, _err = _login_check()
if _err and ("invalid_grant" in _err or "RefreshError" in _err):
    print("STOPPED: the Google login in gsheet_token.json has expired or was revoked.\n"
          "Delete gsheet_token.json, run LOGIN_GOOGLE.bat (choose itechscoutlabs@gmail.com), then run this again.")
    sys.exit(1)
if _who and _who.lower() != "itechscoutlabs@gmail.com":
    print(f"STOPPED: gsheet_token.json is the login of {_who}, not itechscoutlabs@gmail.com.\n"
          "Delete gsheet_token.json, run LOGIN_GOOGLE.bat (choose itechscoutlabs@gmail.com), then run this again.")
    sys.exit(1)
if _who:
    print(f"# Google login checked: {_who} (working)")

for _key, _suffix in (("overspeed", "Overspeed"), ("alerts", "Alerts"), ("overstoppage", "Overstoppage"),
                      ("fuel_drop", "Fuel Drop")):
    _have = dict(reg.get(_key) or {})
    _missing = [(site, f"{site} {_suffix}") for site in sorted(sheets) if site not in _have]
    if _missing:
        _have.update(_drive_lookup(_missing))
    if _have:
        reg[_key] = _have

q = lambda s: json.dumps(str(s))
lines = ["[google]",
         f"client_id = {q(token.get('client_id') or client['client_id'])}",
         f"client_secret = {q(token.get('client_secret') or client['client_secret'])}",
         f"refresh_token = {q(token['refresh_token'])}",
         f"token_uri = {q(token.get('token_uri', 'https://oauth2.googleapis.com/token'))}",
         "", "[sheets]"] + [f"{q(k)} = {q(v)}" for k, v in sorted(sheets.items()) if isinstance(v, str)]
if reg.get("overspeed"):                   # each site's own "<site> Overspeed" sheet
    lines += ["", "[overspeed_sheets]"] + [f"{q(k)} = {q(v)}" for k, v in sorted(reg["overspeed"].items()) if isinstance(v, str)]
if reg.get("alerts"):                      # "<site> Alerts" (the SOW API alert reports)
    lines += ["", "[alerts_sheets]"] + [f"{q(k)} = {q(v)}" for k, v in sorted(reg["alerts"].items()) if isinstance(v, str)]
if reg.get("overstoppage"):                # "<site> Overstoppage" (KIMIN, HEMM)
    lines += ["", "[overstoppage_sheets]"] + [f"{q(k)} = {q(v)}" for k, v in sorted(reg["overstoppage"].items()) if isinstance(v, str)]
if reg.get("fuel_drop"):                   # each site's own "<site> Fuel Drop" sheet
    lines += ["", "[drop_sheets]"] + [f"{q(k)} = {q(v)}" for k, v in sorted(reg["fuel_drop"].items()) if isinstance(v, str)]
text = "\n".join(lines) + "\n"
if Path("streamlit_app.py").exists():       # only next to the dashboard (local test), not in the automation folder
    Path(".streamlit").mkdir(exist_ok=True)
    Path(".streamlit/secrets.toml").write_text(text)
if reg.get("account"):
    print(f"# sheets of {reg['account']}")
print(text)
print("# ^ paste everything above into Streamlit Cloud > Settings > Secrets. Keep it private.")
