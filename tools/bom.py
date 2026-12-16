"""Parts lists from the schematics (run from the project root with any Python 3):  python3 tools/bom.py

Writes
  kicad/<board>/bom.csv       every part on the board, grouped by MPN, DNP marked (from kicad-cli sch export bom)
  docs/digikey_order.csv      one combined order for one set of boards: fitted parts only, summed by MPN,
                              plus the extra line items in tools/parts.py. Upload it to a DigiKey list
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
FIELDS = "Reference,Value,Manufacturer,MPN,Description,Footprint,QUANTITY,DNP"
LABELS = "References,Value,Manufacturer,MPN,Description,Footprint,Qty,DNP"

order = OrderedDict()
for b in BOARDS:
    out = Path(f"hardware/{b}/bom.csv")
    subprocess.run([KC, "sch", "export", "bom", "--fields", FIELDS, "--labels", LABELS, "--group-by", "MPN,DNP",
                    "--ref-range-delimiter", "", "-o", str(out), f"hardware/{b}/{b}.kicad_sch"],
                   check=True, capture_output=True)
    rows = list(csv.DictReader(io.StringIO(out.read_text().replace("?", ""))))  # KiCad adds ? to unnumbered refs
    fitted = [r for r in rows if r["MPN"] and not r["DNP"]]
    for r in fitted:
        k = r["MPN"]
        e = order.setdefault(k, {"Manufacturer": r["Manufacturer"], "Description": r["Description"], "Qty": 0, "Where": []})
        e["Qty"] += int(r["Qty"])
        e["Where"].append(f'{b}: {r["References"]}')
    dnp = [r for r in rows if r["DNP"]]
    print(f"{b:10s} {len(rows):2d} lines, {sum(int(r['Qty']) for r in fitted):2d} parts fitted,"
          f" DNP: {', '.join(r['References'] for r in dnp) or 'none'}")
for mfr, mpn, desc, qty in EXTRAS:
    order[mpn] = {"Manufacturer": mfr, "Description": desc, "Qty": qty, "Where": ["not on a board"]}

Path("docs").mkdir(exist_ok=True)
with open("docs/digikey_order.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Quantity", "Manufacturer Part Number", "Manufacturer", "Description", "Customer Reference"])
    for mpn, e in order.items():
        w.writerow([e["Qty"], mpn, e["Manufacturer"], e["Description"], "; ".join(e["Where"])[:240]])
print(f"docs/digikey_order.csv: {len(order)} line items for one set of boards")
