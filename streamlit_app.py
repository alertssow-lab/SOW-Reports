"""SOW Analytics - fleet report, Streamlit version (to share with clients by a web link).

Reads each site's Google Sheet (filled every day by RUN_DAILY_REPORT.bat in the
itechscoutlabs@gmail.com account) and shows the fleet report. No sign-in: the
link opens the dashboard straight away. A link ending in ?site=KIMIN opens only
that site.

Sites: dashboard_access.json. Google login + sheet ids: Streamlit Secrets
(never in GitHub) - see README.md.
"""
import datetime as dt
import json
import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import sheet_rows as sr

HERE = Path(__file__).resolve().parent
ACCESS = json.loads((HERE / "dashboard_access.json").read_text(encoding="utf-8"))
PAGE = (HERE / "report_page.html").read_text(encoding="utf-8")
SITE_NAMES = {"KIMIN": "KIMIN", "Somika 50k": "SOMIKA 50K", "TSF Ponds": "TSF Ponds", "HEMM": "SOMIKA HEMM (LUPOTO)",
              "Lupoto(SMC)": "LUPOTO (SMC)", "Congo Investment": "Congo Investment", "MSL": "CHEMBE - MSL", "MES": "MES"}
SCOPES = ["https://www.googleapis.com/auth/spreadsheets",                     # read the sheets
          "https://www.googleapis.com/auth/drive.metadata.readonly"]           # find them by name (no Gmail: 17-12-2026)
CACHE_SECONDS = int(os.environ.get("SOW_CACHE_SECONDS", 300))   # a sheet is read again after 5 minutes
MAX_DAYS = 120
WATCH_EVERY = os.environ.get("SOW_WATCH_EVERY", "5m")            # an open page checks for a new day this often
DEMO_FILE = os.environ.get("SOW_DEMO_FILE")          # testing only: sheet values from a file

_LOGO = Path(__file__).with_name("sow_logo.png")       # SOW - Sense of Wheels (17-12-2026)
try:
    from PIL import Image as _Img
    _ICON = _Img.open(_LOGO)
except Exception:
    _ICON = "🚚"
st.set_page_config(page_title="SOW Analytics", page_icon=_ICON, layout="wide", initial_sidebar_state="collapsed")
try:
    import base64 as _b64
    _LOGO_TAG = f'<img src="data:image/png;base64,{_b64.b64encode(_LOGO.read_bytes()).decode()}" alt="SOW">'
except Exception:
    _LOGO_TAG = "🚚"
st.markdown("""<style>
#MainMenu, footer, header[data-testid="stHeader"] {visibility:hidden;height:0}
.block-container {padding:0.35rem 0.9rem 0 0.9rem !important; max-width:100% !important}
/* the style-only blocks take no room (their spacing made an empty band above the header) */
[data-testid="stElementContainer"]:has(style) {display:none}
[data-testid="stElementContainer"]:has(> iframe) {height:auto !important; flex:0 0 auto !important}   /* the report sets its own height: no blank space under it */
.stMainBlockContainer > div > [data-testid="stVerticalBlock"] {gap:0.45rem}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {display:none}
iframe[title="st.iframe"], [data-testid="stIFrame"] {width:100% !important; border:0}
.sow-brand {display:flex;align-items:center;gap:10px;font:800 19px "Segoe UI",Arial,sans-serif;color:inherit;margin:2px 0 4px}
.st-key-site_choice {margin-left:auto}
.st-key-site_choice [data-baseweb="select"] > div {min-height:36px}
[data-testid="stSelectboxVirtualDropdown"] {min-width:225px !important}   /* the open list fits every name */
[data-testid="stSelectboxVirtualDropdown"] [role="listbox"], [data-testid="stSelectboxVirtualDropdown"] [role="option"] {width:auto !important;min-width:100% !important;white-space:nowrap}
.st-key-refresh button {width:40px;height:40px;min-height:40px;border-radius:50%;padding:0;border:0;color:inherit;opacity:.75;background:transparent}
.st-key-refresh button:hover {background:rgba(128,128,128,.18);opacity:1}
.st-key-refresh button span, .st-key-refresh button p {font-size:26px !important;line-height:1 !important}
.sow-brand span {width:48px;height:48px;border-radius:50%;background:#fff;display:inline-grid;place-items:center;font-size:17px;flex:none}
.sow-brand span img {width:100%;height:100%;object-fit:contain;border-radius:50%}
</style>""", unsafe_allow_html=True)


def page_theme():
    """'dark' or 'light' as Streamlit shows it right now (it follows the computer unless
    someone picked a theme in the app menu); None while not known yet."""
    try:
        t = st.context.theme.type
        return t if t in ("dark", "light") else None
    except Exception:
        return None


# the space around the report: the same background as the report in both themes
_t = page_theme()
st.markdown(f"<style>.stApp {{background:{'#0e1117' if _t == 'dark' else '#eef1f6' if _t == 'light' else 'inherit'}}}</style>",
            unsafe_allow_html=True)
# the Site box: clearly visible on both backgrounds (Streamlit's theme when known, else the computer's)
_LIGHT_BOX = "background:#ffffff !important;border:1px solid #c5ccd6 !important;color:#101828 !important"
_DARK_BOX = "background:#1d242d !important;border:1px solid #5b6b80 !important;color:#f1f5f9 !important"
_SEL = ['.st-key-site_choice [data-baseweb="select"] > div',          # older Streamlit
        '.st-key-site_choice [data-testid="stSelectbox"] div:has(> input)']   # Streamlit 1.68: the box holds the text field
_box_sel = ", ".join(_SEL)
_txt_sel = ", ".join(f"{x} *" for x in _SEL)


def _box_css(box, ink):
    return f"{_box_sel} {{{box};border-radius:9px !important}} {_txt_sel} {{color:{ink} !important}}"


if _t == "dark":
    _css = _box_css(_DARK_BOX, "#f1f5f9")
elif _t == "light":
    _css = _box_css(_LIGHT_BOX, "#101828")
else:
    _css = _box_css(_LIGHT_BOX, "#101828") + "@media (prefers-color-scheme: dark){" + _box_css(_DARK_BOX, "#f1f5f9") + "}"
st.markdown(f"<style>{_css}</style>", unsafe_allow_html=True)


# the order of the sites in the Site box (sites not listed here come after, A-Z)
SITE_ORDER = ['Lupoto(SMC)', 'Somika 50k', 'HEMM', 'LUPOTO (HEMM)', 'TSF Ponds', 'KIMIN', 'Congo Investment', 'MES', 'MSL']


def _site_rank(k):
    return (SITE_ORDER.index(k) if k in SITE_ORDER else len(SITE_ORDER), k.lower())


def all_sites():
    sheets = sheet_ids()
    mine = sorted([k for k in ACCESS.get("sites", {}) if k in sheets], key=_site_rank)
    # a link ending in ?site=KIMIN (site name, any case) opens only that site, without the Site box
    want = str(st.query_params.get("site", "")).strip().lower()
    if want:
        one = [k for k in mine if want in (k.lower(), SITE_NAMES.get(k, k).lower())]
        if one:
            return one
    return mine


# ------------------------------------------------------------------ Google (itechscoutlabs@gmail.com login from Streamlit Secrets)
def sheet_ids():
    if DEMO_FILE:
        return {k: k for k in json.loads(Path(DEMO_FILE).read_text()) if not k.endswith((" Fuel Drop", " Overspeed", " Overstoppage", " Alerts"))}
    return dict(st.secrets.get("sheets", {}))


def own_sheet_ids(suffix, secret):
    """Each site's own "<site> <suffix>" sheet (made by the daily run in the itechscoutlabs@gmail.com
    account): Secrets part [<secret>] if given, else found in Google Drive by its name."""
    if DEMO_FILE:
        tail = " " + suffix
        return {k[:-len(tail)]: k for k in json.loads(Path(DEMO_FILE).read_text()) if k.endswith(tail)}
    try:
        ids = dict(st.secrets.get(secret, {}))
    except Exception:
        ids = {}
    return {**_own_sheets_in_drive(suffix), **ids}


def drop_sheet_ids():
    return own_sheet_ids("Fuel Drop", "drop_sheets")


def overspeed_sheet_ids():
    return own_sheet_ids("Overspeed", "overspeed_sheets")


def overstoppage_sheet_ids():
    """Only KIMIN and HEMM have one (user 11-12-2026)."""
    return own_sheet_ids("Overstoppage", "overstoppage_sheets")


def _norm(t):
    import re
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(t).lower()).split())


@st.cache_data(ttl=300, show_spinner=False)          # 5 min: a newly made "<site> Alerts" sheet shows soon
def _own_sheets_in_drive(suffix):
    """{site: id} for the sheets named "<site> <suffix>" in the signed-in account's Drive."""
    try:
        r = google_session().get("https://www.googleapis.com/drive/v3/files", params={
            "q": "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false "
                 f"and name contains '{suffix}' and 'me' in owners",
            "fields": "files(id,name,modifiedTime)", "orderBy": "modifiedTime desc", "pageSize": 200})
        if r.status_code != 200:
            print(f"{suffix.upper()} DRIVE SEARCH:", r.status_code, r.text[:300], flush=True)
            return {}
        files = r.json().get("files", [])
    except Exception as e:
        print(f"{suffix.upper()} DRIVE SEARCH:", type(e).__name__, e, flush=True)
        return {}
    out = {}
    for site in sheet_ids():
        names = {_norm(site + " " + suffix), _norm(SITE_NAMES.get(site, site) + " " + suffix)}
        hit = next((f for f in files if _norm(f["name"]) in names), None)
        if hit:
            out[site] = hit["id"]
    return out


def google_session():
    """The Google login from the Secrets. Cached per refresh token, so new Secrets are used at once
    (no app reboot needed) (user 26-12-2026)."""
    g = st.secrets["google"]
    return _google_session(g["refresh_token"], g["client_id"], g["client_secret"],
                           g.get("token_uri", "https://oauth2.googleapis.com/token"))


@st.cache_resource(max_entries=2)
def _google_session(refresh_token, client_id, client_secret, token_uri):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    creds = Credentials(None, refresh_token=refresh_token, token_uri=token_uri,
                        client_id=client_id, client_secret=client_secret, scopes=SCOPES)
    return AuthorizedSession(creds)


def _values(sheet_id):
    """The tabs of a site's sheet (unformatted; real date cells as numbers):
    fuel consumption, utlization, tips - missing tabs come back empty."""
    if DEMO_FILE:
        tabs = json.loads(Path(DEMO_FILE).read_text())[sheet_id]
        fix = lambda v: (dt.date.fromisoformat(v["__date"]) - dt.date(1899, 12, 30)).days if isinstance(v, dict) else v
        return [[[fix(c) for c in row] for row in tabs.get(t, [])] for t in ("fuel consumption", "utlization", "tips")]
    return _core_values(sheet_id)


def _drop_values(site):
    """Tab "Fuel drop" of the site's own "<site> Fuel Drop" sheet ([] when it has none)."""
    fid = drop_sheet_ids().get(site)
    if not fid:
        return []
    if DEMO_FILE:
        return json.loads(Path(DEMO_FILE).read_text())[fid].get("Fuel drop", [])
    return _optional_values(fid, ["Fuel drop"])[0]


def _overspeed_values(site):
    """Tab "Overspeed" of the site's own "<site> Overspeed" sheet ([] when it has none)."""
    fid = overspeed_sheet_ids().get(site)
    if not fid:
        return []
    if DEMO_FILE:
        return json.loads(Path(DEMO_FILE).read_text())[fid].get("Overspeed", [])
    return _optional_values(fid, ["Overspeed"])[0]


def alerts_sheet_ids():
    """Each site's "<site> Alerts" sheet (the SOW API alert reports, user 14-12-2026)."""
    return own_sheet_ids("Alerts", "alerts_sheets")


ALERT_TABS = ["Fuel_drop", "Dispense_V2", "Harsh_Breaking", "Harsh_Acceleration", "Rash_Turning", "Reckless_Driving",
              "Battery_disconnect", "Box_open", "Offline_fleets", "Fuel_level_0", "Low_fuel", "Fleets"]


def _alerts_values(site):
    """{tab: values} of the site's Alerts sheet (only the tabs it has); None = no sheet."""
    fid = alerts_sheet_ids().get(site)
    if not fid:
        return None
    if DEMO_FILE:
        book = json.loads(Path(DEMO_FILE).read_text())[fid]
        return {t: v for t, v in book.items() if t in ALERT_TABS}
    return _alerts_values_of(fid)


def _alerts_values_of(fid):
    """{tab: values} of one Alerts sheet (live or month sheet)."""
    s = google_session()
    try:
        meta = s.get(f"https://sheets.googleapis.com/v4/spreadsheets/{fid}", params={"fields": "sheets.properties.title"}).json()
        have = [x["properties"]["title"] for x in meta.get("sheets", [])]
        tabs = [t for t in ALERT_TABS if t in have]
        if not tabs:
            return {}
        r = s.get(f"https://sheets.googleapis.com/v4/spreadsheets/{fid}/values:batchGet",
                  params={"ranges": [f"'{t}'!A:Z" for t in tabs], "valueRenderOption": "UNFORMATTED_VALUE"})
        if r.status_code != 200:
            DROP_PROBLEM[fid] = f"Google answered {r.status_code}"
            return {}
        return {t: v.get("values", []) for t, v in zip(tabs, r.json().get("valueRanges", []))}
    except Exception as e:
        DROP_PROBLEM[fid] = f"{type(e).__name__}: {str(e)[:150]}"
        return {}


def _overstoppage_values(site):
    """Tab "Overstoppage" of the site's own "<site> Overstoppage" sheet ([] when it has none)."""
    fid = overstoppage_sheet_ids().get(site)
    if not fid:
        return []
    if DEMO_FILE:
        return json.loads(Path(DEMO_FILE).read_text())[fid].get("Overstoppage", [])
    return _optional_values(fid, ["Overstoppage"])[0]


def _optional_values(sheet_id, tabs):
    """Tabs only some sites have: [] when the tab does not exist."""
    s = google_session()
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values:batchGet"
    params = {"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"}
    out = []
    for t in tabs:
        try:
            r = s.get(url, params={**params, "ranges": [f"'{t}'!A:Z"]})
            if r.status_code != 200:
                print(f"FUEL DROP READ {sheet_id} {t}: {r.status_code} {r.text[:300]}", flush=True)
                DROP_PROBLEM[sheet_id] = f"Google answered {r.status_code} for tab '{t}'"
            out.append(r.json().get("valueRanges", [{}])[0].get("values", []) if r.status_code == 200 else [])
        except Exception as e:
            DROP_PROBLEM[sheet_id] = f"{type(e).__name__}: {str(e)[:150]}"
            out.append([])
    return out


DROP_PROBLEM = {}


def _google_error(r, what):
    """A short, readable reason for a failed Google call (shown on the page)."""
    try:
        msg = r.json().get("error", {}).get("message", "")
    except Exception:
        msg = r.text[:200]
    why = {403: "no access - this Google login cannot open it (share it with the account in the Secrets, or check the login)",
           404: "not found - wrong sheet id, or the sheet was deleted",
           401: "the Google login in the Secrets has expired - make the Secrets again (MAKE_STREAMLIT_SECRETS.bat)",
           400: "bad request"}.get(r.status_code, f"HTTP {r.status_code}")
    print(f"GOOGLE {what}: {r.status_code} {msg}", flush=True)
    return RuntimeError(f"{what}: {why}. Google says: {msg[:160]}")


def _tab_names(sheet_id):
    s = google_session()
    r = s.get(f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}", params={"fields": "sheets.properties.title"})
    if r.status_code != 200:
        raise _google_error(r, f"sheet {sheet_id}")
    return [x["properties"]["title"] for x in r.json().get("sheets", [])]


def _pick_tab(names, *words):
    """The tab whose name is the wanted one, ignoring case and spaces (e.g. 'Fuel Consumption',
    'Utilization' / 'utlization'); None if there is none."""
    n = lambda t: "".join(ch for ch in t.lower() if ch.isalnum())
    for w in words:
        hit = next((t for t in names if n(t) == n(w)), None)
        if hit:
            return hit
    for w in words:
        hit = next((t for t in names if n(w) in n(t)), None)
        if hit:
            return hit
    return None


def _core_values(sheet_id):
    """[fuel consumption, utlization, tips] values of a fuel utilization sheet; a tab the sheet
    does not have is empty (18-12-2026: the new sheets may name their tabs a little differently)."""
    names = _tab_names(sheet_id)
    tabs = [_pick_tab(names, "fuel consumption", "fuelconsumption", "consumption"),
            _pick_tab(names, "utlization", "utilization", "utilisation"),
            _pick_tab(names, "tips", "trips")]
    want = [t for t in tabs if t]
    if not want:
        print(f"SHEET {sheet_id}: no fuel consumption / utlization / tips tab - it has {names}", flush=True)
        return [[], [], []]
    r = google_session().get(f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values:batchGet",
                             params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER",
                                     "ranges": [f"'{t.replace(chr(39), chr(39) * 2)}'!A:Z" for t in want]})
    if r.status_code != 200:
        raise _google_error(r, f"sheet {sheet_id}")
    got = dict(zip(want, [v.get("values", []) for v in r.json().get("valueRanges", [])]))
    return [got.get(t, []) if t else [] for t in tabs]


# ---- month sheets (user 17-12-2026): early each month the automation MOVES the finished month's rows
# from the live sheets to "<site> <part> YYYY-MM" in SOW_Portal_Archive; the dashboard reads them back.
MONTH_PARTS = ["fuel utilization", "Overspeed", "Fuel Drop", "Overstoppage", "Alerts"]


@st.cache_data(ttl=300, show_spinner=False)
def _month_sheets(site):
    """{part: {YYYY-MM: sheet id}} - the site's month sheets in the signed-in account's Drive."""
    import re
    if DEMO_FILE:
        return {}
    pat = re.compile(r"^" + re.escape(site) + r" (" + "|".join(re.escape(p) for p in MONTH_PARTS) + r") (\d{4}-\d{2})$")
    out, page = {}, None
    try:
        while True:
            prm = {"q": "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false "
                        f"and name contains '{site.replace(chr(39), chr(92) + chr(39))} ' and 'me' in owners",
                   "fields": "nextPageToken,files(id,name)", "pageSize": 1000}
            if page:
                prm["pageToken"] = page
            r = google_session().get("https://www.googleapis.com/drive/v3/files", params=prm)
            if r.status_code != 200:
                print("MONTH SHEETS SEARCH:", r.status_code, r.text[:300], flush=True)
                return out
            for f in r.json().get("files", []):
                m = pat.match(f["name"].strip())
                if m:
                    out.setdefault(m.group(1), {}).setdefault(m.group(2), f["id"])
            page = r.json().get("nextPageToken")
            if not page:
                return out
    except Exception as e:
        print("MONTH SHEETS SEARCH:", type(e).__name__, e, flush=True)
        return out


def _month_values(site, months):
    """The month sheets of `months` (YYYY-MM), read side by side:
    {"fuel": [fuel, util, tips values lists...], "drop": [...], "over": [...], "stops": [...], "alerts": [...]}"""
    from concurrent.futures import ThreadPoolExecutor
    ms = _month_sheets(site)
    jobs = []
    for part, kind in (("fuel utilization", "fuel"), ("Fuel Drop", "drop"), ("Overspeed", "over"),
                       ("Overstoppage", "stops"), ("Alerts", "alerts")):
        for m, sid in sorted((ms.get(part) or {}).items()):
            if m in months:
                jobs.append((kind, sid))

    def read(job):
        kind, sid = job
        try:
            if kind == "fuel":
                return kind, _core_values(sid)
            if kind == "alerts":
                return kind, _alerts_values_of(sid)
            tab = {"drop": "Fuel drop", "over": "Overspeed", "stops": "Overstoppage"}[kind]
            return kind, _optional_values(sid, [tab])[0]
        except Exception as e:
            print("MONTH SHEET READ", sid, type(e).__name__, e, flush=True)
            return kind, None
    out = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for kind, v in ex.map(read, jobs):
            if v is not None:
                out.setdefault(kind, []).append(v)
    return out


def _with_months(live, old):
    """Rows of the month sheets first, minus any day the live sheet has (it was written again)."""
    days = {r.get("date") for r in live}
    return [r for r in old if r.get("date") not in days] + live


def _window_months(newest_iso):
    """The YYYY-MM months inside the newest MAX_DAYS days (newest_iso: newest day, else today)."""
    end = dt.date.fromisoformat(newest_iso) if newest_iso else dt.date.today()
    d, out = end - dt.timedelta(days=MAX_DAYS + 31), set()
    while d <= end:
        out.add(f"{d.year:04d}-{d.month:02d}")
        d += dt.timedelta(days=27)
    out.add(f"{end.year:04d}-{end.month:02d}")
    return out


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False, max_entries=12)
def site_data(site):
    """One site's rows (newest MAX_DAYS days); read again after CACHE_SECONDS or on Refresh."""
    fuel_v, util_v, tips_v = _values(sheet_ids()[site])
    drop = sr.shape_drop(sr._records(_drop_values(site)))
    over = sr.shape_overspeed(sr._records(_overspeed_values(site)))
    stops = sr.shape_overstoppage(sr._records(_overstoppage_values(site)))
    alerts = sr.shape_alerts(_alerts_values(site))
    fuel, util, tips = (sr.shape_fuel(sr._records(fuel_v)), sr.shape_util(sr._records(util_v)), sr.shape_tips(sr._records(tips_v)))
    # older days: the month sheets in SOW_Portal_Archive (user 17-12-2026)
    live_last = max([r["date"] for r in fuel] or [""]) or None
    old = _month_values(site, _window_months(live_last))
    for fv, uv, tv in old.get("fuel", []):
        fuel = _with_months(fuel, sr.shape_fuel(sr._records(fv)))
        util = _with_months(util, sr.shape_util(sr._records(uv)))
        tips = _with_months(tips, sr.shape_tips(sr._records(tv)))
    for v in old.get("drop", []):
        drop = _with_months(drop, sr.shape_drop(sr._records(v)))
    for v in old.get("over", []):
        over = _with_months(over, sr.shape_overspeed(sr._records(v)))
    for v in old.get("stops", []):
        stops = _with_months(stops, sr.shape_overstoppage(sr._records(v)))
    if old.get("alerts"):
        alerts = alerts if alerts is not None else {"tabs": {}, "fleets": [], "msl": False}
        for v in old["alerts"]:
            a = sr.shape_alerts(v)
            for t, rs in a["tabs"].items():
                live_days = {str(r.get("_Date", ""))[:10] for r in alerts["tabs"].get(t, [])}
                alerts["tabs"][t] = [r for r in rs if str(r.get("_Date", ""))[:10] not in live_days] + alerts["tabs"].get(t, [])
    dates = sorted({r["date"] for r in fuel})
    if dates:
        first = (dt.date.fromisoformat(dates[-1]) - dt.timedelta(days=MAX_DAYS - 1)).isoformat()
        fuel, util, tips, drop, over, stops = ([r for r in rows if r["date"] >= first] for rows in (fuel, util, tips, drop, over, stops))
    for r in fuel + util + tips + drop + over + stops:
        r["site"] = site
    if alerts is not None:
        alerts["site"] = site
        if dates:          # the same newest MAX_DAYS days (alerts are a few days newer than the fuel)
            alerts["tabs"] = {t: [r for r in rs if str(r.get("_Date", ""))[:10] >= first] for t, rs in alerts["tabs"].items()}
    fid = drop_sheet_ids().get(site)
    note = f"Fuel Drop sheet could not be read ({DROP_PROBLEM[fid]})" if fid and fid in DROP_PROBLEM else ""
    oid = overspeed_sheet_ids().get(site)
    onote = f"Overspeed sheet could not be read ({DROP_PROBLEM[oid]})" if oid and oid in DROP_PROBLEM else ""
    return {"fuel": fuel, "util": util, "tips": tips, "drop": drop, "drop_note": note,
            "overspeed": over, "overspeed_note": onote,
            # None = this site has no Over Stoppage report (only KIMIN and HEMM)
            "overstop": stops if site in overstoppage_sheet_ids() else None,
            # None = no "<site> Alerts" sheet yet
            "alerts": alerts,
            # UTC; the page shows it in the viewer's own time zone (IST in India)
            "read_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def setup_problem():
    """What is missing in Streamlit Secrets (never shows the secret values)."""
    if DEMO_FILE:
        return None
    try:
        sec = st.secrets
        g, sh = sec.get("google", {}), sec.get("sheets", {})
    except Exception as e:
        print("SECRETS CHECK:", type(e).__name__, e, flush=True)
        return "The Secrets box of this app is empty."
    missing = [k for k in ("client_id", "client_secret", "refresh_token") if not g.get(k)]
    if missing:
        return "The [google] part of the Secrets is missing: " + ", ".join(missing) + "."
    if not sh:
        return "The [sheets] part of the Secrets is empty (no sheet ids)."
    unknown = [k for k in list(sh) + list(sec.get("drop_sheets", {})) + list(sec.get("overspeed_sheets", {})) + list(sec.get("overstoppage_sheets", {})) + list(sec.get("alerts_sheets", {})) if k not in ACCESS.get("sites", {})]
    if unknown:
        return ("These [sheets] names are not in dashboard_access.json: " + ", ".join(unknown)
                + ". Use the site folder names, e.g. \"Lupoto(SMC)\", \"Somika 50k\".")
    return None


@st.fragment(run_every=WATCH_EVERY)
def watch_for_new_day(site, shown_last):
    """Runs quietly in the background of an open page: when the sheet has a newer
    day than the one shown (e.g. after the 11:00 run), the page reloads itself."""
    try:
        d = site_data(site)
    except Exception:
        return
    last = max((r["date"] for r in d["fuel"]), default="")
    if last and last != shown_last:
        st.rerun()


# ------------------------------------------------------------------ the page
def report_page():
    mine = all_sites()
    names = [SITE_NAMES.get(k, k) for k in mine]
    # brand on the left; site box (moderate width) and a round refresh icon on the right
    top = st.columns([7, 2.0, 0.36], vertical_alignment="center", gap="small")
    top[0].markdown(f'<div class="sow-brand"><span>{_LOGO_TAG}</span>SOW Analytics</div>', unsafe_allow_html=True)
    if not mine:
        st.warning("No sites to show yet. Sites appear once their daily data has been written.")
        return
    pick = mine[0]
    if len(mine) > 1:
        # the box keeps its own choice (key), so one click changes the site
        if st.session_state.get("site_choice") not in names:
            st.session_state.site_choice = names[0]
        # the box hugs the chosen name (about 8.3 px a letter + the arrow)
        w = int(len(st.session_state.site_choice) * 8.3 + 50)
        st.markdown(f"<style>.st-key-site_choice{{width:{w}px !important;max-width:{w}px}}</style>", unsafe_allow_html=True)
        label = top[1].selectbox("Site", names, key="site_choice", label_visibility="collapsed")
        pick = mine[names.index(label)]
    if top[2].button(":material/refresh:", key="refresh", help="Refresh: read the Google Sheet again", type="tertiary"):
        site_data.clear()
    try:
        with st.spinner("Reading the sheet ..."):
            d = site_data(pick)
    except Exception as e:
        if "invalid_grant" in str(e) or type(e).__name__ == "RefreshError":
            _google_session.clear()                     # the next Refresh tries the Secrets again
            st.cache_data.clear()
            # the Google login in the Secrets expired or was revoked (user 26-12-2026)
            st.error("The Google login of the dashboard has expired. On the automation PC run "
                     "LOGIN_GOOGLE.bat (choose itechscoutlabs@gmail.com), then MAKE_STREAMLIT_SECRETS.bat, and paste the text it opens "
                     "into Streamlit > Settings > Secrets and save. Then press Refresh here.")
        else:
            st.error(f"The data could not be read just now. Please try Refresh. ({type(e).__name__}: {str(e)[:300]})")
        print("read failed:", pick, e, flush=True)
        return
    data = {**d, "site": pick, "sites": [{"key": pick, "name": SITE_NAMES.get(pick, pick)}], "staff": False,
            "error": None, "site_errors": {}, "waiting": [], "waiting_why": {}}
    me = {"user": "", "staff": False, "open": True}
    safe = lambda o: json.dumps(o, separators=(",", ":")).replace("</", "<\\/")
    html = (PAGE.replace("/*__DATA__*/null", safe(data)).replace("/*__ME__*/null", safe(me))
            .replace("/*__THEME__*/null", safe(page_theme())))   # the report uses Streamlit's own light / dark
    # starting height; the report then sets its own exact height (no inner scroll bar)
    est = 1200 + 700 * (2 + (2 if d["tips"] else 0))      # first guess only: the report sets its exact height
    components.html(html, height=est, scrolling=False)
    if d.get("drop_note"):
        st.caption("⚠ " + d["drop_note"])     # why the Fuel drop section is missing
    watch_for_new_day(pick, max((r["date"] for r in d["fuel"]), default=""))


problem = setup_problem()
if problem:
    st.markdown(f'<div class="sow-brand"><span>{_LOGO_TAG}</span>SOW Analytics</div>', unsafe_allow_html=True)
    st.error("This dashboard is not connected to Google yet. " + problem)
    st.info("Fix: on your PC run  py -3.14 make_streamlit_secrets.py \"<your SOW_Daily_Automation folder>\"  "
            "(after LOGIN_GOOGLE.bat as itechscoutlabs@gmail.com), then in Streamlit: Manage app > Settings > Secrets, "
            "paste the whole text, Save. The app restarts by itself.")
else:
    report_page()
