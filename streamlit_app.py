"""SoW Fleet report - Streamlit version (to share with clients by a web link).

Reads each site's Google Sheet (filled every day by RUN_DAILY_REPORT.bat in the
alerts@techscoutlabs.com account) and shows the same fleet report as the local
dashboard. People sign in with their company domain or e-mail + a 6-digit code
(sent from alerts@'s Gmail) and see only their own sites.

Who sees what: dashboard_access.json. Google login + sheet ids: Streamlit Secrets
(never in GitHub) - see README.md.
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from email.message import EmailMessage
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import sheet_rows as sr

HERE = Path(__file__).resolve().parent
ACCESS = json.loads((HERE / "dashboard_access.json").read_text(encoding="utf-8"))
PAGE = (HERE / "report_page.html").read_text(encoding="utf-8")
SITE_NAMES = {"KIMIN": "KIMIN", "Somika 50k": "SOMIKA 50K", "TSF Ponds": "TSF Ponds", "HEMM": "SOMIKA HEMM (LUPOTO)",
              "Lupoto(SMC)": "LUPOTO (SMC)", "Congo Investment": "Congo Investment", "MSL": "CHEMBE - MSL", "MES": "MES"}
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/gmail.send",
          "https://www.googleapis.com/auth/drive.metadata.readonly"]
LG = ACCESS.get("login", {})
CODE_MIN, MAX_TRIES = int(LG.get("code_minutes", 10)), int(LG.get("max_tries", 5))
PER_HOUR, RESEND = int(LG.get("codes_per_hour", 5)), int(LG.get("resend_seconds", 60))
CACHE_SECONDS = int(os.environ.get("SOW_CACHE_SECONDS", 300))   # a sheet is read again after 5 minutes
MAX_DAYS = 120
WATCH_EVERY = os.environ.get("SOW_WATCH_EVERY", "5m")            # an open page checks for a new day this often
DEMO_FILE = os.environ.get("SOW_DEMO_FILE")          # testing only: sheet values from a file, codes not e-mailed

st.set_page_config(page_title="SoW Fleet report", page_icon="🚚", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""<style>
#MainMenu, footer, header[data-testid="stHeader"] {visibility:hidden;height:0}
.block-container {padding:0.6rem 0.9rem 0 0.9rem !important; max-width:100% !important}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {display:none}
iframe[title="st.iframe"], [data-testid="stIFrame"] {width:100% !important; border:0}
.sow-brand {display:flex;align-items:center;gap:10px;font:800 19px "Segoe UI",Arial,sans-serif;color:#13233a;margin:2px 0 4px}
.sow-brand span {width:32px;height:32px;border-radius:9px;background:linear-gradient(135deg,#4472C4,#00B0F0);display:inline-grid;place-items:center;color:#fff;font-size:17px}
.sow-card {max-width:430px;margin:8vh auto 0;background:#fff;border-radius:16px;box-shadow:0 12px 32px rgba(16,24,40,.14);padding:28px 30px}
.sow-card h1 {font:800 23px "Segoe UI",Arial,sans-serif;margin:0 0 4px;color:#101828}
.sow-card p {color:#475467;font-size:14px;margin:0 0 6px}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ who sees what (dashboard_access.json)
def _entries(xs):
    return [str(x).strip().lower().lstrip("@") for x in xs if str(x).strip()]


def _matches(who, entries):
    domain = who.split("@")[-1]
    return any(e == who if "@" in e else e == domain for e in _entries(entries))


def is_staff(who):
    return _matches(who, ACCESS.get("staff", []))


# the order of the sites in the Site box (sites not listed here come after, A-Z)
SITE_ORDER = ['Lupoto(SMC)', 'Somika 50k', 'HEMM', 'LUPOTO (HEMM)', 'TSF Ponds', 'KIMIN', 'Congo Investment', 'MES', 'MSL']


def _site_rank(k):
    return (SITE_ORDER.index(k) if k in SITE_ORDER else len(SITE_ORDER), k.lower())


def sites_for(who):
    sheets = sheet_ids()
    mine = [k for k, v in ACCESS.get("sites", {}).items() if k in sheets and (is_staff(who) or _matches(who, v))]
    return sorted(mine, key=_site_rank)


def allowed(who):
    return is_staff(who) or any(_matches(who, v) for v in ACCESS.get("sites", {}).values())


# ------------------------------------------------------------------ Google (alerts@ login from Streamlit Secrets)
def sheet_ids():
    if DEMO_FILE:
        return {k: k for k in json.loads(Path(DEMO_FILE).read_text())}
    return dict(st.secrets.get("sheets", {}))


@st.cache_resource
def google_session():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    g = st.secrets["google"]
    creds = Credentials(None, refresh_token=g["refresh_token"], token_uri=g.get("token_uri", "https://oauth2.googleapis.com/token"),
                        client_id=g["client_id"], client_secret=g["client_secret"], scopes=SCOPES)
    return AuthorizedSession(creds)


def _values(sheet_id):
    """The three tabs of a site's sheet, in one request (unformatted; real date cells as numbers)."""
    if DEMO_FILE:
        tabs = json.loads(Path(DEMO_FILE).read_text())[sheet_id]
        fix = lambda v: (dt.date.fromisoformat(v["__date"]) - dt.date(1899, 12, 30)).days if isinstance(v, dict) else v
        return [[[fix(c) for c in row] for row in tabs.get(t, [])] for t in ("fuel consumption", "utlization", "tips")]
    s = google_session()
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values:batchGet"
    params = {"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"}
    out = []
    for ranges in (["'fuel consumption'!A:Z", "utlization!A:Z", "tips!A:Z"], ["'fuel consumption'!A:Z", "utlization!A:Z"]):
        r = s.get(url, params={**params, "ranges": ranges})
        if r.status_code == 400 and "Unable to parse range" in r.text and len(ranges) == 3:
            continue                                    # no tips tab on this site
        r.raise_for_status()
        out = [v.get("values", []) for v in r.json().get("valueRanges", [])]
        break
    return out + [[]] * (3 - len(out))


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False, max_entries=12)
def site_data(site):
    """One site's rows (newest MAX_DAYS days); read again after CACHE_SECONDS or on Refresh."""
    fuel_v, util_v, tips_v = _values(sheet_ids()[site])
    fuel, util, tips = (sr.shape_fuel(sr._records(fuel_v)), sr.shape_util(sr._records(util_v)), sr.shape_tips(sr._records(tips_v)))
    dates = sorted({r["date"] for r in fuel})
    if dates:
        first = (dt.date.fromisoformat(dates[-1]) - dt.timedelta(days=MAX_DAYS - 1)).isoformat()
        fuel, util, tips = ([r for r in rows if r["date"] >= first] for rows in (fuel, util, tips))
    for r in fuel + util + tips:
        r["site"] = site
    return {"fuel": fuel, "util": util, "tips": tips, "read_at": dt.datetime.now().strftime("%d-%m-%Y %H:%M")}


def send_code_mail(to, code):
    subject = f"{code} is your Fleet Dashboard sign-in code"
    text = f"Your sign-in code is {code}\n\nIt works once and expires in {CODE_MIN} minutes.\nIf you did not ask for this code, you can ignore this e-mail."
    if DEMO_FILE:
        print(f"*** TEST MODE - sign-in code for {to}: {code}", flush=True)
        return
    msg = EmailMessage()
    msg["To"], msg["From"], msg["Subject"] = to, ACCESS.get("from_name", "Fleet Dashboard"), subject
    msg.set_content(text)
    msg.add_alternative(f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:420px;margin:auto;color:#101828">
      <div style="background:#13233a;color:#fff;padding:18px 22px;border-radius:12px 12px 0 0;font-size:17px;font-weight:700">Fleet Dashboard</div>
      <div style="border:1px solid #e4e7ec;border-top:0;padding:22px;border-radius:0 0 12px 12px"><p style="margin:0 0 12px">Your sign-in code is</p>
      <p style="font-size:32px;letter-spacing:8px;font-weight:800;margin:0 0 16px">{code}</p>
      <p style="margin:0;color:#475467;font-size:13px">It works once and expires in {CODE_MIN} minutes.</p></div></div>""", subtype="html")
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    r = google_session().post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", json={"raw": raw})
    if r.status_code >= 400:
        raise RuntimeError(f"Gmail {r.status_code}: {r.text[:300]}")


# ------------------------------------------------------------------ sign-in codes (kept in the server's memory)
@st.cache_resource
def code_store():
    return {"codes": {}, "sent": {}, "lock": threading.Lock(), "salt": secrets.token_bytes(16)}


def start_code(email):
    if not allowed(email):
        return False, "This e-mail has no access to the dashboard. Ask Techscout Labs to add it."
    cs = code_store()
    with cs["lock"]:
        now = time.time()
        sent = [t for t in cs["sent"].get(email, []) if now - t < 3600]
        if sent and now - sent[-1] < RESEND:
            return False, f"A code was just sent. Please wait {int(RESEND - (now - sent[-1])) + 1} seconds."
        if len(sent) >= PER_HOUR:
            return False, "Too many codes asked. Please try again in an hour."
        code = f"{secrets.randbelow(10 ** 6):06d}"
        cs["codes"][email] = {"h": hmac.new(cs["salt"], f"{email}|{code}".encode(), hashlib.sha256).hexdigest(),
                              "exp": now + CODE_MIN * 60, "tries": 0}
        cs["sent"][email] = sent + [now]
    try:
        send_code_mail(email, code)
    except Exception as e:
        print("sending code failed:", e, flush=True)
        cs["codes"].pop(email, None)
        return False, f"The code could not be e-mailed: {why_mail_failed(e)}."
    return True, f"We sent a 6-digit code to {email}. It works for {CODE_MIN} minutes."


def verify_code(email, code):
    cs = code_store()
    code = re.sub(r"\D", "", code or "")
    with cs["lock"]:
        e = cs["codes"].get(email)
        if not e or e["exp"] < time.time():
            cs["codes"].pop(email, None)
            return False, "The code has expired. Please ask for a new code."
        if hmac.compare_digest(e["h"], hmac.new(cs["salt"], f"{email}|{code}".encode(), hashlib.sha256).hexdigest()):
            cs["codes"].pop(email, None)
            return True, "ok"
        e["tries"] += 1
        left = MAX_TRIES - e["tries"]
        if left <= 0:
            cs["codes"].pop(email, None)
            return False, "Too many wrong codes. Please ask for a new code."
        return False, f"Wrong code. {left} tr{'y' if left == 1 else 'ies'} left."


def domain_ok(domain):
    if not ACCESS.get("domain_login", True):
        return False, "Please enter your full e-mail address. We will send you a code."
    if domain in _entries(ACCESS.get("domain_login_except", [])):
        return False, f"For @{domain} please enter your full e-mail address. We will send you a code."
    if not allowed("@" + domain):
        return False, "This domain has no access to the dashboard. Ask Techscout Labs to add it."
    return True, "ok"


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
    unknown = [k for k in sh if k not in ACCESS.get("sites", {})]
    if unknown:
        return ("These [sheets] names are not in dashboard_access.json: " + ", ".join(unknown)
                + ". Use the site folder names, e.g. \"Lupoto(SMC)\", \"Somika 50k\".")
    return None


def why_mail_failed(e):
    t = f"{type(e).__name__}: {e}"
    if isinstance(e, KeyError) or "secrets" in t.lower():
        return "the Google login is not in the app's Secrets"
    if "invalid_grant" in t:
        return "the Google login in Secrets has expired or was removed - make the Secrets text again after LOGIN_GOOGLE.bat"
    if "has not been used" in t or "SERVICE_DISABLED" in t or "accessNotConfigured" in t:
        return "the Gmail API is off in the Google Cloud project - turn it on"
    if "insufficient" in t.lower() or "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in t:
        return "the Google login in Secrets cannot send e-mail - run LOGIN_GOOGLE.bat again, then remake the Secrets text"
    return t[:200]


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


# ------------------------------------------------------------------ 48-hour sign-in
SESSION_HOURS = float(LG.get("session_hours", 48))


def _pass_key():
    """Key that signs the sign-in passes: [app] secret_key in Secrets, else made from the
    Google client secret (so it never appears in GitHub)."""
    try:
        k = st.secrets.get("app", {}).get("secret_key") or st.secrets["google"]["client_secret"]
    except Exception:
        k = "test-mode-key"
    return hashlib.sha256(("sow-fleet-pass|" + str(k)).encode()).digest()


def make_pass(who):
    exp = int(time.time() + SESSION_HOURS * 3600)
    body = base64.urlsafe_b64encode(f"{who}|{exp}".encode()).decode().rstrip("=")
    sig = hmac.new(_pass_key(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{body}.{sig}"


def read_pass(token):
    """The user of a valid, unexpired pass - else None. A changed pass fails the signature."""
    try:
        body, sig = str(token).split(".", 1)
        if not hmac.compare_digest(sig, hmac.new(_pass_key(), body.encode(), hashlib.sha256).hexdigest()[:32]):
            return None
        who, exp = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode().rsplit("|", 1)
        if int(exp) < time.time() or not allowed(who):
            return None
        return who
    except Exception:
        return None


COOKIE = "sow_fleet_pass"


def sign_in(who):
    st.session_state.user = who
    st.session_state.pop("signed_out", None)
    st.session_state.pop("cookie_cleared", None)
    st.query_params["s"] = make_pass(who)          # kept in the address: reload / bookmark stays signed in


def _browser_cookie(value, max_age):
    """Set (or with max_age 0, remove) the sign-in pass in this browser, so closing the tab
    and opening the link again stays signed in until the pass expires (48 hours)."""
    components.html(f"""<script>
    try {{
      const top = window.parent, secure = top.location.protocol === "https:" ? "; Secure" : "";
      top.document.cookie = "{COOKIE}={value}; max-age={int(max_age)}; path=/; SameSite=Lax" + secure;
    }} catch (e) {{}}
    </script>""", height=0)


def remember_in_browser(user):
    token = st.query_params.get("s") or make_pass(user)
    if st.session_state.get("remembered") != token:
        _browser_cookie(token, SESSION_HOURS * 3600)
        st.session_state.remembered = token


# ------------------------------------------------------------------ pages
def login_page():
    ss = st.session_state
    _, mid, _ = st.columns([1, 1.25, 1])
    with mid:
        st.markdown('<div class="sow-brand"><span>🚚</span>SoW Fleet</div>', unsafe_allow_html=True)
        st.markdown("### Fleet fuel dashboard")
        if not ss.get("pending"):
            st.caption("Enter your company domain (@company.com) to open the dashboard, "
                       "or your full work e-mail to get a 6-digit code.")
            with st.form("who", border=True):
                who = st.text_input("Company domain or e-mail", placeholder="@company.com or name@company.com").strip().lower()
                go = st.form_submit_button("Continue", type="primary", width="stretch")
            if go:
                if re.fullmatch(r"@?[a-z0-9-]+(\.[a-z0-9-]+)+", who):
                    ok, msg = domain_ok(who.lstrip("@"))
                    if ok:
                        sign_in("@" + who.lstrip("@"))
                        st.rerun()
                    st.error(msg)
                elif re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", who):
                    ok, msg = start_code(who)
                    if ok:
                        ss.pending, ss.info = who, msg
                        st.rerun()
                    st.error(msg)
                else:
                    st.error("Enter your company domain like @company.com, or your full e-mail address.")
        else:
            st.info(ss.get("info", ""))
            with st.form("code", border=True):
                code = st.text_input("6-digit code", max_chars=6, placeholder="••••••")
                c1, c2 = st.columns(2)
                go = c1.form_submit_button("Sign in", type="primary", width="stretch")
                back = c2.form_submit_button("Use a different e-mail", width="stretch")
            if back:
                ss.pending = None
                st.rerun()
            if go:
                ok, msg = verify_code(ss.pending, code)
                if ok:
                    sign_in(ss.pending)
                    ss.pending = None
                    st.rerun()
                st.error(msg)
            if st.button("Send a new code"):
                ok, msg = start_code(ss.pending)
                (st.success if ok else st.error)(msg)
        st.caption("Techscout Labs fleet monitoring")


def report_page(user):
    mine = sites_for(user)
    names = [SITE_NAMES.get(k, k) for k in mine]
    top = st.columns([3, 3, 1.3, 2.2, 1.2])
    top[0].markdown('<div class="sow-brand"><span>🚚</span>SoW Fleet</div>', unsafe_allow_html=True)
    if not mine:
        st.warning("No sites to show yet. Your sites appear once their daily data has been written.")
        remember_in_browser(user)
        return
    pick = mine[0]
    if len(mine) > 1 or is_staff(user):
        # the box keeps its own choice (key), so one click changes the site
        if st.session_state.get("site_choice") not in names:
            st.session_state.site_choice = names[mine.index(st.session_state["site"])] if st.session_state.get("site") in mine else names[0]
        label = top[1].selectbox("Site", names, key="site_choice", label_visibility="collapsed")
        pick = mine[names.index(label)]
    st.session_state.site = pick
    if top[2].button("Refresh", width="stretch"):
        site_data.clear()
    top[3].markdown(f"<div style='text-align:right;padding-top:8px;color:#475467'>{user}</div>", unsafe_allow_html=True)
    if top[4].button("Sign out", width="stretch"):
        for k in ("user", "site", "site_choice", "pending", "remembered"):
            st.session_state.pop(k, None)
        st.session_state.signed_out = True          # forget the pass in this browser too
        st.query_params.clear()
        st.rerun()
    try:
        with st.spinner("Reading the sheet ..."):
            d = site_data(pick)
    except Exception as e:
        st.error(f"The data could not be read just now. Please try Refresh. ({type(e).__name__})")
        print("read failed:", pick, e, flush=True)
        return
    data = {**d, "site": pick, "sites": [{"key": pick, "name": SITE_NAMES.get(pick, pick)}], "staff": False,
            "error": None, "site_errors": {}, "waiting": [], "waiting_why": {}}
    me = {"user": user, "staff": False}
    safe = lambda o: json.dumps(o, separators=(",", ":")).replace("</", "<\\/")
    html = PAGE.replace("/*__DATA__*/null", safe(data)).replace("/*__ME__*/null", safe(me))
    # starting height; the report then sets its own exact height (no inner scroll bar)
    est = 1700 + 900 * (2 + (2 if d["tips"] else 0))
    components.html(html, height=est, scrolling=False)
    watch_for_new_day(pick, max((r["date"] for r in d["fuel"]), default=""))
    remember_in_browser(user)


# signed in before? the pass in the address (reload / bookmark) or in this browser's
# cookie (the tab was closed and the link opened again) - valid for 48 hours
if not st.session_state.get("user") and not st.session_state.get("signed_out"):
    _tok = st.query_params.get("s")
    if not _tok:
        try:
            _tok = st.context.cookies.get(COOKIE)
        except Exception:
            _tok = None
    _who = read_pass(_tok) if _tok else None
    if _who:
        st.session_state.user = _who
        st.query_params["s"] = _tok
    elif st.query_params.get("s"):
        st.query_params.clear()                     # expired or changed: sign in again
problem = setup_problem()
if problem:
    st.markdown('<div class="sow-brand"><span>🚚</span>SoW Fleet</div>', unsafe_allow_html=True)
    st.error("This dashboard is not connected to Google yet. " + problem)
    st.info("Fix: on your PC run  py -3.14 make_streamlit_secrets.py \"<your SOW_Daily_Automation folder>\"  "
            "(after LOGIN_GOOGLE.bat as alerts@), then in Streamlit: Manage app > Settings > Secrets, "
            "paste the whole text, Save. The app restarts by itself.")
elif st.session_state.get("user"):
    report_page(st.session_state.user)
else:
    if st.session_state.get("signed_out") and not st.session_state.get("cookie_cleared"):
        _browser_cookie("", 0)
        st.session_state.cookie_cleared = True
    login_page()
