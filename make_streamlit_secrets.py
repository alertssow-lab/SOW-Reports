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
reg = json.loads((folder / "gsheet_sites.json").read_text())
sheets = dict(reg.get("sheets", reg))
try:                                    # the sheets pinned in config.py (GSHEETS) win, as in the automation
    sys.path.insert(0, str(folder))
    import config as _cfg
    sheets.update({k: v for k, v in getattr(_cfg, "GSHEETS", {}).items() if isinstance(v, str) and v})
except Exception as e:
    print(f"# (config.py not read: {e})", file=sys.stderr)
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
Path(".streamlit").mkdir(exist_ok=True)
Path(".streamlit/secrets.toml").write_text(text)
if reg.get("account"):
    print(f"# sheets of {reg['account']}")
print(text)
print("# ^ paste everything above into Streamlit Cloud > Settings > Secrets. Keep it private.")
