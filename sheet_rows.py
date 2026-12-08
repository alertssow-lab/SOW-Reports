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


# ------------------------------------------------------------------ FPAS (user 08-12-2026)
def _datetime(v):
    """A DateTime cell (sheet date-time number or text) -> datetime or None."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 20000 < v < 80000:
            return dt.datetime(1899, 12, 30) + dt.timedelta(seconds=round(float(v) * 86400))
        return None
    s = _text(v)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def shape_fpas(rec):
    """Tab 'FPAS': one dispense per row; Diff = meter moved minus fuel recorded."""
    rows = []
    for r in rec:
        t = _datetime(r.get("DateTime"))
        if t is None:
            continue
        rows.append({"date": t.date().isoformat(), "time": t.strftime("%H:%M"), "at": t.isoformat(sep=" "),
                     "bowser": _text(r.get("Bowser Name")), "fleet": _text(r.get("Fleet Code")),
                     "type": _text(r.get("Fleet Type")), "litres": _num(r.get("Dispensed Fuel")),
                     "total": _num(r.get("Totalizer")), "diff": _num(r.get("Diff"))})
    return rows


def shape_drop(rec):
    """Tab 'Fuel drop': did the fleet's tank show the FPAS fuel?"""
    rows = []
    for r in rec:
        d = _date(r.get("Date"))
        if not d:
            continue
        rows.append({"date": d, "shift": _text(r.get("Shift")), "fleet": _text(r.get("Fleet Code")),
                     "type": _text(r.get("Fleet Type")), "fills": _num(r.get("FPAS fills")),
                     "disp": _num(r.get("FPAS dispensed")), "start": _num(r.get("Fuel at Start")),
                     "end": _num(r.get("Fuel at End")), "rise": _num(r.get("Tank rise")),
                     "hours": _num(r.get("Eng. Hours")), "lph": _num(r.get("Normal burn l/hr")),
                     "burn": _num(r.get("Normal burn")), "missing": _num(r.get("Missing")),
                     "result": _text(r.get("Result")), "remark": _text(r.get("Report remark")),
                     "when": _text(r.get("Drop time")), "graph": _text(r.get("Fuel graph"))})
    return rows
