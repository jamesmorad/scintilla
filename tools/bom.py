"""Parts lists from the schematics (run from the project root with any Python 3):  python3 tools/bom.py

Writes
  kicad/<board>/bom.csv       every part on the board, grouped by MPN, DNP marked (from kicad-cli sch export bom)
  docs/digikey_order.csv      one combined order: fitted parts for BUILD boards of each kind, summed by MPN, with
                              spares (SMD passives rounded up to 10, small fine-pitch parts +2), plus the extra line
                              items in tools/parts.py. Upload it to a DigiKey list
                              (myLists / BOM Manager): DigiKey matches each Manufacturer Part Number and shows
                              live stock and price.
"""
import csv
import io
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, "tools")
from parts import EXTRAS  # noqa: E402

KC = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
BOARDS = ["module", "breakout", "led_board"]
BUILD = {"module": 2, "breakout": 3, "led_board": 3}  # OSH Park sends 3 of each; the SiPM module is the costly one
PLUS2 = {"RG2012P-102-B-T5", "ADS1115IDGSR", "SHT40-AD1B-R2", "24AA02E48T-I/OT", "1N4148W-E3-08", "BM04B-SRSS-TB"}
# more spares than the rules above give: fine-pitch sockets, the LED, and a tiny cap the build uses eight of
MORE = {"SFMC-104-01-L-D": 1, "SFMC-103-01-S-D": 1, "UV3TZ-405-15": 2, "CC0603KRX7R9BB104": 10}
PER_LED_BOARD = {"WP710A10ZGC"}  # extras that go one per LED board


def with_spares(mpn, qty, footprint):
    return rounded(mpn, qty, footprint) + MORE.get(mpn, 0)


def rounded(mpn, qty, footprint):
    if mpn in PLUS2:
        return qty + 2
    if footprint.startswith(("Resistor_SMD:", "Capacitor_SMD:")):
        return -(-qty // 10) * 10
    return qty
FIELDS = "Reference,Value,Manufacturer,MPN,Description,Footprint,QUANTITY,DNP"
LABELS = "References,Value,Manufacturer,MPN,Description,Footprint,Qty,DNP"

order = OrderedDict()
for b in BOARDS:
    out = Path(f"hardware/{b}/bom.csv")
    subprocess.run([KC, "sch", "export", "bom", "--fields", FIELDS, "--labels", LABELS, "--group-by", "MPN,DNP",
                    "--ref-range-delimiter", "", "-o", str(out), f"hardware/{b}/{b}.kicad_sch"],
                   check=True, capture_output=True)
    out.write_text(out.read_text().replace("?", ""))      # KiCad adds ? to references without a number (JA, RS, CPK)
    rows = list(csv.DictReader(io.StringIO(out.read_text())))
    fitted = [r for r in rows if r["MPN"] and not r["DNP"]]
    for r in fitted:
        k = r["MPN"]
        e = order.setdefault(k, {"Manufacturer": r["Manufacturer"], "Description": r["Description"], "Qty": 0,
                                 "Where": [], "Footprint": r["Footprint"]})
        e["Qty"] += int(r["Qty"]) * BUILD[b]
        e["Where"].append(f'{b}: {r["References"]}')
    dnp = [r for r in rows if r["DNP"]]
    print(f"{b:10s} {len(rows):2d} lines, {sum(int(r['Qty']) for r in fitted):2d} parts fitted,"
          f" DNP: {', '.join(r['References'] for r in dnp) or 'none'}")
for e in order.values():
    e["Qty"] = with_spares(next(k for k, v in order.items() if v is e), e["Qty"], e["Footprint"])
for mfr, mpn, desc, qty in EXTRAS:
    qty = qty * BUILD["led_board"] if mpn in PER_LED_BOARD else qty
    if mpn in order and order[mpn]["Where"] != ["not on a board"]:   # also fitted on a board: add to that line
        order[mpn]["Qty"] += qty
        order[mpn]["Where"].append(desc)
        continue
    order[mpn] = {"Manufacturer": mfr, "Description": desc, "Qty": qty, "Where": ["not on a board"]}

Path("docs").mkdir(exist_ok=True)
with open("docs/digikey_order.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Quantity", "Manufacturer Part Number", "Manufacturer", "Description", "Customer Reference"])
    for mpn, e in order.items():
        w.writerow([e["Qty"], mpn, e["Manufacturer"], e["Description"], "; ".join(e["Where"])[:240]])
print(f"docs/digikey_order.csv: {len(order)} line items for {BUILD} boards with spares")
