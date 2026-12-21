#!/usr/bin/env python3
"""Live Currency Exchange ratios for PoE 2 crafting materials, from poe2db.tw item pages.

Usage:
    python poe2db_price.py "Perfect Exalted Orb" "Omen of Whittling" "Preserved Jawbone" "Fracturing Orb"

For each item it prints the raw 24h exchange rows and one normalised line:
    => ~61.6 Ex each (0.59 Div) - from the highest-volume row
The slug is the item name with spaces -> underscores and apostrophes removed
(Hinekora's Lock -> Hinekoras_Lock).

Read the output critically:
  * The normalised price uses the row with the highest traded volume; rows with tiny volume (a
    handful of trades) are noise and are flagged. If every row is low volume, say the price is unreliable.
  * These are bulk Currency Exchange ratios, not listings for finished items or bases. Price gear
    on the official trade site (https://www.pathofexile.com/trade2) instead.
  * Items that are not listed (new league materials such as Forgemark irons and Bloodvials at 1.0
    launch) print "no exchange data": ask the user for the in-game Currency Exchange price.
  * poe2db labels the data "US Realm Economy" without naming the league. Treat it as the current
    challenge-league softcore trade economy; Standard, Hardcore and SSF differ.
  * Early in a league prices move by tens of percent per day. Quote the date with any price.
"""
import datetime
import html
import re
import sys
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UA = {"User-Agent": "Mozilla/5.0 (compatible; poe2-crafting-skill)"}
LOW_VOLUME = 30


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def num(s):
    return float(s.replace(",", ""))


def rows_for(name):
    slug = name.strip().replace("'", "").replace("’", "").replace(" ", "_")
    url = "https://poe2db.tw/us/" + urllib.parse.quote(slug)
    req = urllib.request.Request(url, headers=UA)
    h = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    i = h.find("Realm Economy")
    if i < 0:
        return url, None
    j = h.find("</table>", i)
    out = []
    for left, vol in re.findall(r"<tr><td>(.*?)</td><td>(.*?)</td></tr>", h[i:j], flags=re.S):
        parts = re.split(r'<i class="fa-solid fa-left-right[^"]*"></i>', left)
        if len(parts) != 2:
            continue
        a = re.match(r"([\d.,]+)\s+(.+)", text(parts[0]))
        b = re.match(r"([\d.,]+)\s+(.+)", text(parts[1]))
        v = re.match(r"[\d.,]+", text(vol))
        if a and b:
            out.append((num(a.group(1)), a.group(2), num(b.group(1)), b.group(2), num(v.group(0)) if v else 0))
    return url, out


def per_unit(rows, item):
    """Each row is 'x A <-> y B'. Return list of (price of 1 item, currency, volume)."""
    res = []
    for xa, a, yb, b, vol in rows:
        if b.lower() == item.lower():
            res.append((xa / yb, a, vol))
        elif a.lower() == item.lower():
            res.append((yb / xa, b, vol))
    return res


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("-")]
    if not args or len(args) != len(sys.argv[1:]):
        print(__doc__)
        return 0 if any(x in ("-h", "--help") for x in sys.argv[1:]) else 1

    # Divine:Exalted ratio for normalising everything to Exalts
    div_ex = None
    try:
        _, drows = rows_for("Divine Orb")
        for price, cur, vol in per_unit(drows or [], "Divine Orb"):
            if cur == "Exalted Orb":
                div_ex = price
    except Exception:
        pass
    print(f"poe2db Currency Exchange, 24h ratios, fetched {datetime.date.today().isoformat()}"
          + (f" | 1 Divine Orb = {div_ex:g} Exalted Orb" if div_ex else " | Divine:Exalted ratio unavailable"))
    print()

    for name in args:
        try:
            url, rows = rows_for(name)
        except Exception as e:
            print(f"{name}: could not load the page ({e})\n")
            continue
        if rows is None:
            print(f"{name}: no exchange data on {url} - not listed (new league material?) or wrong name."
                  " Ask the user for the in-game price.\n")
            continue
        print(f"{name}  ({url})")
        for xa, a, yb, b, vol in rows:
            flag = "   <- low volume, ignore" if vol < LOW_VOLUME else ""
            print(f"   {xa:g} {a}  <->  {yb:g} {b}   (24h volume {vol:,.0f}){flag}")
        units = per_unit(rows, name)
        if not units:
            print("   => could not normalise; read the rows above\n")
            continue
        price, cur, vol = max(units, key=lambda u: u[2])
        note = "" if vol >= LOW_VOLUME else "  [all rows low volume - unreliable]"
        if cur == "Exalted Orb":
            ex = price
        elif cur == "Divine Orb" and div_ex:
            ex = price * div_ex
        else:
            ex = None
        if ex is not None and div_ex:
            print(f"   => ~{ex:.3g} Ex each ({ex / div_ex:.3g} Div) - from the highest-volume row ({cur}){note}\n")
        else:
            print(f"   => ~{price:.3g} {cur} each - from the highest-volume row{note}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
