"""Sheet rows -> report rows (the same rules as the local dashboard).
Each site's Google Sheet has the tabs 'fuel consumption', 'utlization' and (some) 'tips'."""
import datetime as dt

NA = {"#N/A", "#DIV/0!", "#VALUE!", "#REF!", "#NUM!", "NA", "N/A", ""}


def _num(v):
    if v is None or (isinstance(v, str) and v.strip() in NA):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _text(v):
    s = "" if v is None else str(v).strip().lstrip("'")
    return "" if s in NA else s


DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y",
                "%d.%m.%y", "%d %b %Y", "%d-%b-%Y", "%d-%b-%y", "%d %B %Y")


def _date(v):
    """A report date -> yyyy-mm-dd. Takes dd/mm/yyyy text (as the automation writes it),
    other common day-first forms, text with a time after it, or a sheet date number."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 20000 < v < 80000:                       # a Google Sheets / Excel date number
            return (dt.date(1899, 12, 30) + dt.timedelta(days=int(v))).isoformat()
        return None
    s = _text(v)
    if not s:
        return None
    s = s.split("T")[0].split(" 00:00")[0].strip()  # "2026-10-29 00:00:00" / ISO with time
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _records(rows):
    if len(rows) < 2:
        return []
    head = [str(h).strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not any(str(c).strip() for c in r):
            continue
        r = list(r) + [""] * (len(head) - len(r))
        out.append(dict(zip(head, r)))
    return out


def shape_fuel(rec):
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        fleet = _text(r.get("Fleet Code"))
        if not d or not fleet:
            continue
        start, filled, end = _num(r.get("Fuel at Start")), _num(r.get("Fuel Filled")), _num(r.get("Fuel at End"))
        cons = _num(r.get("Consumption"))
        if cons is None and None not in (start, end):
            cons = (start or 0) + (filled or 0) - (end or 0)
        rows.append({
            "date": d, "shift": "N" if "night" in str(r.get("Shift", "")).lower() else "D",
            "site": _text(r.get("Site")), "fleet": fleet, "type": _text(r.get("Equ. Type")).upper(),
            "area": _text(r.get("Area Of Operation Master")),
            "sitename": _text(r.get("Site")), "fpas": _text(r.get("FPAS")),
            "start": start, "filled": filled, "end": end, "cons": cons,
            "hours": _num(r.get("Eng. Hours")), "dist": _num(r.get("Distance")),
            "kmpl": _num(r.get("km/l")), "lphr": _num(r.get("l/hr")),
            "remark": _text(r.get("remarks", r.get("remark"))).lower(),
        })
    return rows


def shape_util(rec):
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        fleet = _text(r.get("Fleet Code"))
        if not d or not fleet:
            continue
        rows.append({
            "date": d, "site": _text(r.get("Site")), "fleet": fleet,
            "group": _text(r.get("Perf. Group")), "type": _text(r.get("Equ. Type")).upper(),
            "util": _num(r.get("utlization", r.get("utilization"))), "hours": _num(r.get("Eng. Hours")),
            "avail": _num(r.get("Available Time (In Minutes)")), "area": _text(r.get("Area Of Operation")),
            "sitename": _text(r.get("Site")),
        })
    return rows


def site_names():
    """{site folder: name shown on the dashboard} from config.SITES."""
    import config
    return {x["folder"]: x.get("portal") or x["folder"] for x in getattr(config, "SITES", [])}


def shape_tips(rec):
    rows = []
    for r in rec:
        d = _date(r.get("Work Date"))
        fleet = _text(r.get("Fleet"))
        if not d or not fleet:
            continue
        rows.append({
            "date": d, "shift": "N" if "night" in str(r.get("Shift", "")).lower() else "D",
            "fleet": fleet, "type": _text(r.get("Equ. Type")).upper(),
            "trips": _num(r.get("Total Trips")), "bcm": _num(r.get("BCM")),
            "hours": _num(r.get("Eng. Hours")), "dist": _num(r.get("Distance")), "fuel": _num(r.get("Fuel Consumed")),
            "tph": _num(r.get("tips per hour")), "dpt": _num(r.get("distance per trip")),
            "bph": _num(r.get("BCM per hour")), "bpl": _num(r.get("BCM per liter")),
            "remark": _text(r.get("remarks")).lower(),
            "area": _text(r.get("Area Of Operation")), "group": _text(r.get("Perf. Group")),
            "sitename": _text(r.get("Site")),
        })
    return rows


# ------------------------------------------------------------------ fuel drop (user 09-12-2026)
def shape_drop(rec):
    """Tab 'Fuel drop' of "<site> Fuel Drop" (the portal's Suspected Fuel Drop report)."""
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        fleet = _text(r.get("Fleet Code"))
        if not d or not fleet:
            continue
        t = r.get("Time")
        if isinstance(t, (int, float)) and not isinstance(t, bool) and 0 <= t < 1:     # a time cell
            m = round(float(t) * 1440)
            t = f"{m // 60:02d}:{m % 60:02d}"
        rows.append({"date": d, "time": _text(t)[:5], "fleet": fleet, "type": _text(r.get("Fleet Type")).upper(),
                     "area": _text(r.get("Area Of Operation")), "ign": _text(r.get("Ignition")),
                     "drop": _num(r.get("Fuel Drop")), "before": _num(r.get("Before")), "after": _num(r.get("After")),
                     "location": _text(r.get("Location")), "graph": _text(r.get("Fuel graph"))})
    return rows


# ------------------------------------------------------------------ overspeed (user 09-12-2026)
def shape_overspeed(rec):
    """Tab 'Overspeed' of "<site> Overspeed": one overspeed event per row."""
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        fleet = _text(r.get("Fleet Code"))
        if not d or not fleet:
            continue
        rows.append({"date": d, "fleet": fleet, "type": _text(r.get("Fleet Type")).upper(),
                     "start": _text(r.get("Start Time")), "stop": _text(r.get("Stop Time")),
                     "minutes": _num(r.get("Duration (min)")), "km": _num(r.get("Distance (km)")),
                     "limit": _num(r.get("Speed Limit")), "max": _num(r.get("Max Speed"))})
    return rows


# ------------------------------------------------------------------ overstoppage (user 11-12-2026)
def shape_overstoppage(rec):
    """Tab 'Overstoppage' of "<site> Overstoppage" (KIMIN, HEMM): one stop of 30 min or more per row."""
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        fleet = _text(r.get("Fleet Code"))
        if not d or not fleet:
            continue
        rows.append({"date": d, "fleet": fleet, "type": _text(r.get("Fleet Type")).upper(),
                     "stop": _text(r.get("Stop Time")), "start": _text(r.get("Start Time")),
                     "minutes": _num(r.get("Stopped (min)")), "on": _num(r.get("Ignition On (min)")),
                     "off": _num(r.get("Ignition Off (min)")), "geo": _text(r.get("Geofence"))})
    return rows


# ------------------------------------------------------------------ alert reports (user 14-12-2026)
def _alert_value(v):
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def shape_alerts(tabs):
    """{tab: values} of "<site> Alerts" -> {"tabs": {section: [row dicts]}, "fleets": [...], "msl": bool}.
    Rows keep the API's own columns (the Excel download writes them back as they were);
    "_Date" is the report day (YYYY-MM-DD)."""
    if tabs is None:
        return None
    out = {"tabs": {}, "fleets": [], "msl": "Low_fuel" in tabs or "Fleets" in tabs}
    for t, values in tabs.items():
        rec = [{k: _alert_value(v) for k, v in r.items() if k} for r in _records(values)]
        if t == "Fleets":
            out["fleets"] = rec
            continue
        for r in rec:
            d = r.get("_Date")
            if isinstance(d, (int, float)):          # a date cell (serial number) -> ISO
                r["_Date"] = (dt.date(1899, 12, 30) + dt.timedelta(days=int(d))).isoformat()
            else:
                r["_Date"] = str(d or "")[:10]
        out["tabs"][t] = [r for r in rec if r["_Date"]]
    return out
