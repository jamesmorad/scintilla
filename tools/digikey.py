"""DigiKey Product Information API v4 client (US store, USD). Standard library only; run with any Python 3.

Credentials come from the project's .env (git-ignored, mode 600):
    DIGIKEY_CLIENT_ID=...
    DIGIKEY_CLIENT_SECRET=...
They are never printed or logged. The OAuth token is kept in memory only.

Sign-in is DigiKey's 2-legged OAuth (client credentials): no browser login, fine for lookups.

Use:
    python3 tools/digikey.py part MPN [MPN ...]      status, stock, price per part
    python3 tools/digikey.py order [csv]              check every line of docs/digikey_order.csv, with a total
    python3 tools/digikey.py subs MPN                 DigiKey's substitutes, in-stock first
    python3 tools/digikey.py search "keywords" [N]    keyword search, in-stock DigiKey parts only
"""
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.digikey.com"
_token = None


def _creds():
    env = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    try:
        return env["DIGIKEY_CLIENT_ID"], env["DIGIKEY_CLIENT_SECRET"]
    except KeyError as e:
        raise SystemExit(f".env is missing {e.args[0]}")


def _call(method, path, body=None, form=False):
    global _token
    cid, secret = _creds()
    if path == "/v1/oauth2/token":
        data = urllib.parse.urlencode({"client_id": cid, "client_secret": secret,
                                       "grant_type": "client_credentials"}).encode()
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
    else:
        if _token is None:
            _token = _call("POST", "/v1/oauth2/token")["access_token"]
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {_token}", "X-DIGIKEY-Client-Id": cid,
                   "X-DIGIKEY-Locale-Site": "US", "X-DIGIKEY-Locale-Language": "en",
                   "X-DIGIKEY-Locale-Currency": "USD", "Content-Type": "application/json",
                   "Accept": "application/json"}
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:400]
        for s in _creds():                       # never echo a credential back
            msg = msg.replace(s, "***")
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {msg}") from None


def details(mpn):
    return _call("GET", f"/products/v4/search/{urllib.parse.quote(mpn, safe='')}/productdetails")["Product"]


def lookup(mpn, mfr=""):
    """Product details by MPN; for bare numbers DigiKey's direct lookup is ambiguous (404), so fall back to a
    keyword search and take the exact MPN match from the given manufacturer."""
    try:
        return details(mpn)
    except RuntimeError as e:
        if "HTTP 404" not in str(e):
            raise
    body = {"Keywords": f"{mfr} {mpn}".strip(), "Limit": 25, "Offset": 0}
    hits = [p for p in _call("POST", "/products/v4/search/keyword", body).get("Products", [])
            if p.get("ManufacturerProductNumber", "").upper() == mpn.upper()
            and (not mfr or mfr.split()[0].lower() in (p.get("Manufacturer") or {}).get("Name", "").lower())]
    if not hits:
        raise RuntimeError(f"{mfr} {mpn}: no exact match on DigiKey")
    return max(hits, key=lambda p: p.get("QuantityAvailable", 0))


def substitutes(mpn):
    return _call("GET", f"/products/v4/search/{urllib.parse.quote(mpn, safe='')}/substitutions").get(
        "ProductSubstitutes", [])


def search(keywords, limit=10):
    body = {"Keywords": keywords, "Limit": limit, "Offset": 0,
            "FilterOptionsRequest": {"MarketPlaceFilter": "ExcludeMarketPlace",
                                     "SearchOptions": ["InStock"]},
            "SortOptions": {"Field": "QuantityAvailable", "SortOrder": "Descending"}}
    return _call("POST", "/products/v4/search/keyword", body).get("Products", [])


def summary(p):
    """One part -> dict of the fields we care about. Cut tape (or the cheapest qty-1 variation) for the price."""
    vs = p.get("ProductVariations", [])
    v = next((x for x in vs if "Cut Tape" in (x.get("PackageType") or {}).get("Name", "")), vs[0] if vs else {})
    pricing = v.get("StandardPricing") or []
    return {
        "mpn": p.get("ManufacturerProductNumber", ""),
        "mfr": (p.get("Manufacturer") or {}).get("Name", ""),
        "status": (p.get("ProductStatus") or {}).get("Status", ""),
        "stock": p.get("QuantityAvailable", 0),
        "dk": v.get("DigiKeyProductNumber", ""),
        "pack": (v.get("PackageType") or {}).get("Name", ""),
        "price1": pricing[0]["UnitPrice"] if pricing else None,
        "breaks": [(b["BreakQuantity"], b["UnitPrice"]) for b in pricing],
        "moq": v.get("MinimumOrderQuantity"),
        "lead": p.get("ManufacturerLeadWeeks", ""),
        "desc": d.get("ProductDescription", "") if isinstance(d := p.get("Description") or {}, dict) else d,
        "obsolete": p.get("Discontinued") or p.get("EndOfLife") or False,
    }


def fmt(s):
    price = f"${s['price1']:.3f}" if s["price1"] is not None else "   -  "
    return (f"{s['mpn'][:22]:22s} {s['status'][:20]:20s} {s['stock']:>10,}  {price:>8s}  moq {s['moq'] or '-':<5} "
            f"{s['pack'][:14]:14s} {s['dk'][:28]:28s} {s['desc'][:40]}")


def _ok(s):
    return s["status"] == "Active" and s["stock"] > 0


def main(argv):
    if not argv:
        print(__doc__); return
    cmd, args = argv[0], argv[1:]
    if cmd == "part":
        for m in args:
            print(fmt(summary(lookup(m))))
    elif cmd == "subs":
        rows = [summary(x) if "ManufacturerProductNumber" in x else summary(x.get("Product", x))
                for x in substitutes(args[0])]
        for s in sorted(rows, key=lambda s: -s["stock"]):
            print(fmt(s))
    elif cmd == "search":
        for p in search(args[0], int(args[1]) if len(args) > 1 else 10):
            print(fmt(summary(p)))
    elif cmd == "order":
        rows = list(csv.DictReader(open(args[0] if args else ROOT / "docs/digikey_order.csv")))
        bad, total = 0, 0.0
        for r in rows:
            mpn, qty = r["Manufacturer Part Number"], int(r["Quantity"])
            try:
                s = summary(lookup(mpn, r["Manufacturer"]))
            except RuntimeError as e:
                print(f"!! {mpn:22s} lookup failed: {e}"); bad += 1; continue
            flag = "  " if _ok(s) and s["stock"] >= qty else "!!"
            bad += flag == "!!"
            unit = next((u for q, u in reversed(s["breaks"]) if q <= qty), s["price1"] or 0)
            total += unit * qty
            print(f"{flag} q{qty:<2} ${unit * qty:7.2f} {fmt(s)}")
        print(f"{len(rows)} lines, {bad} need attention, ${total:.2f} at cut-tape price breaks before tax and shipping")
    else:
        raise SystemExit(f"unknown command {cmd}")


if __name__ == "__main__":
    main(sys.argv[1:])
