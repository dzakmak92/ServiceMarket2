"""Wave E P01: the calculator workspace — instances, labels, notes, Aufmaß.

No database. Pins down:

  · calc_tool-01: two instances of one template with different answers are
    two positions; the merge charges one setup per trade between them, and a
    label goes in front of every line of its position (and nothing else);
  · calc_tool-02: a cross-trade quote (Fenster + Fliegengitter) keeps both
    positions and one setup per trade;
  · calc_tool-03: the Aufmaß arithmetic (three 20 m² rooms are 53.7 lfm of
    edge, not the 31.0 one square room of 60 m² gives), the deduction
    thresholds of DIN 18363 / 18352, and the Aufmaßblatt in the PDF;
  · calc_tool-15: a note becomes the detail of the position's first work line;
  · the survey names the operations whose quantity is a room edge (sqrt:4).
"""
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import ValidationError  # noqa: E402

from routes import estimate_routes as R  # noqa: E402
from services import aufmass as A  # noqa: E402
from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def qkey(job):
    return next(q["key"] for q in E.survey(job)["form"] if q.get("is_quantity"))


def merged(specs, country="AT"):
    parts = []
    for key, answers, label, note in specs:
        r = E.estimate(key, answers, country=country)
        lines = [dict(ln) for ln in r["lines"]]
        R.apply_position_text(lines, label, note)
        parts.append({"result": r, "lines": lines, "excluded": []})
    lines, report = M.quote_lines(parts)
    return parts, lines, report


print("── calc_tool-01: two rooms of one template ──")
J = "maler.innenanstrich"
Q = qkey(J)
# 40 m² in a room over 3,20 m with a colour change, 35 m² standard.
hi_room = {Q: 40, "raumhoehe": "ueber_3_20", "farbwechsel": True}
a = E.estimate(J, hi_room, country="AT")
b = E.estimate(J, {Q: 35}, country="AT")
one = E.estimate(J, {Q: 75}, country="AT")
check({"raumhoehe", "farbwechsel"} <= set(a["answers_applied"]),
      f"the high room is priced on its own answers ({a['answers_applied']})")
parts, lines, report = merged([(J, hi_room, "Wohnzimmer", None), (J, {Q: 35}, "Kinderzimmer", None)])
setups = [ln for ln in lines if ln.get("line_role") == E.ROLE_SETUP]
check(len(setups) == 2 and sum(1 for ln in setups if ln.get("setup_merged")) == 1,
      "one setup whole, the second room's a 25 % share (one visit)")
net = E.printed_net(lines)
check(abs(net - (E.printed_net(a["lines"]) + E.printed_net(b["lines"]) - report["setup_cut"])) < 0.02,
      f"the quote is the two rooms less the shared setup ({net:.2f})")
check(all(ln["description"].startswith(("Wohnzimmer: ", "Kinderzimmer: ")) for ln in lines),
      "every line names its room")
check(sum(1 for ln in lines if ln["description"].startswith("Wohnzimmer: ")) == len(a["lines"]),
      "the label goes on its own position's lines only")
check(abs(net - E.printed_net(one["lines"])) > 0.5,
      f"and the price differs from one 75 m² card ({net:.2f} vs {E.printed_net(one['lines']):.2f})")

print("\n── a label changes no price ──")
_, plain, _ = merged([(J, {Q: 35}, None, None)])
_, named, _ = merged([(J, {Q: 35}, "Bad", "Decke nicht")])
check(E.printed_net(plain) == E.printed_net(named), "same net with and without label and note")
check([ln["qty"] for ln in plain] == [ln["qty"] for ln in named], "same quantities")
check(R._clean_label("  Bad   OG\n links ") == "Bad OG links", "a label is one line, single spaces")
check(R._clean_label("   ") is None, "a blank label is none")
try:
    R.PositionIn(job_key=J, label="x" * 61)
    check(False, "a label over 60 characters is refused")
except ValidationError:
    check(True, "a label over 60 characters is refused")

print("\n── calc_tool-15: the note ──")
work = [ln for ln in named if ln.get("line_role") not in (E.ROLE_SETUP, E.ROLE_MIN_CALLOUT)]
check(work[0].get("detail") == "Decke nicht", "the note is the detail of the first work line")
check(not any(ln.get("detail") for ln in named if ln is not work[0]), "and of no other line")
ln = [{"description": "x", "detail": "Vorhanden"}]
R.apply_position_text(ln, None, "Neu")
check(ln[0]["detail"] == "Vorhanden\nNeu", "an existing detail is kept, the note added under it")

print("\n── calc_tool-02: Fenster + Fliegengitter, one quote ──")
f_parts, f_lines, f_rep = merged([("fenster.tausch", {}, None, None),
                                  ("montage.fliegengitter", {}, None, None)])
trades_on = {(p["result"]["job"].get("rate_trade") or p["result"]["job"]["trade"]) for p in f_parts}
check(len(f_parts) == 2 and all(p["lines"] for p in f_parts), "both positions keep their lines")
for t in trades_on:
    whole = [ln for p in f_parts if (p["result"]["job"].get("rate_trade") or p["result"]["job"]["trade"]) == t
             for ln in p["lines"] if ln.get("line_role") == E.ROLE_SETUP and not ln.get("setup_merged")]
    check(len(whole) <= 1, f"{t}: one full setup")

print("\n── calc_tool-03: Aufmaß ──")
three = {"basis": "boden", "rows": [{"name": f"Zimmer {i}", "area": 20} for i in (1, 2, 3)]}
t3 = A.totals(three, "boden")
check(t3["floor"] == 60.0 and t3["qty"] == 60.0, "three 20 m² rooms are 60 m² of floor")
check(t3["edge"] == 53.7, f"and 53.7 lfm of edge ({t3['edge']})")
one_sq = E.estimate("boden.laminat", {qkey("boden.laminat"): 60}, country="AT")
leisten = next(ln for ln in one_sq["lines"] if ln["rate_key"].endswith(".leisten"))
check(leisten["qty"] == 31.0, f"one square 60 m² room, as the catalogue assumes: 31.0 ({leisten['qty']})")
with_aufmass = E.estimate("boden.laminat", {qkey("boden.laminat"): 60}, country="AT",
                          qty_overrides={"boden.laminat.leisten": t3["edge"],
                                         "boden.laminat.leisten.material": t3["edge"]})
lz = [ln for ln in with_aufmass["lines"] if ".leisten" in ln["rate_key"]]
check(all(ln["qty"] == 53.7 for ln in lz), "the Aufmaß edge prices the skirting labour and material")

room = {"name": "Wohnen", "l": 5, "b": 4, "h": 2.6,
        "openings": [{"kind": "tuer", "b": 0.9, "h": 2.1, "n": 1},
                     {"kind": "fenster", "b": 1.8, "h": 1.5, "n": 2}]}
m = A.totals({"basis": "wand", "rows": [room]}, "maler")
check(m["perimeter"] == 18.0 and m["wall_gross"] == 46.8, "Wand brutto 18 m × 2,6 m = 46,8 m²")
# Maler (DIN 18363): over 2,50 m² is deducted: the windows (2,70 m²), not the door (1,89 m²).
check(m["threshold"] == 2.5 and m["deducted"] == 5.4 and m["wall_net"] == 41.4,
      f"Maler: the windows over 2,5 m² come off, the door is übermessen ({m['wall_net']})")
check(m["edge"] == 17.1, f"the door width comes off the edge ({m['edge']})")
f = A.totals({"basis": "wand", "rows": [room]}, "fliesen")
check(f["threshold"] == 0.1 and f["deducted"] == 7.29 and f["wall_net"] == 39.51,
      f"Fliesen (DIN 18352): every opening over 0,1 m² comes off ({f['wall_net']})")
o = A.totals({"basis": "wand", "threshold": 3, "rows": [room]}, "maler")
check(o["deducted"] == 0 and o["wall_net"] == 46.8, "a threshold the pro sets wins")
check(A.totals({"basis": "decke", "rows": [room]})["qty"] == 20.0, "Decke = L × B")
check(A.totals({"basis": "umfang", "rows": [room]})["qty"] == 17.1, "Umfang = edge without doors")
check(A.totals({"rows": [{"l": "4,5", "b": "x"}]})["floor"] == 0.0, "an unreadable side measures nothing")
check(A.round_to(0.125, 2) == 0.13 and A.round_to(53.65, 1) == 53.7, "half up, as the card rounds")

print("\n── the survey names the edge operations ──")
ops = E.survey("boden.laminat")["operations"]
check(any(op["qty_from"] == "sqrt:4" and op["rate_key"] == "boden.laminat.leisten" for op in ops),
      "boden.laminat: leisten is sqrt:4")
check(all("qty_from" in op for op in E.survey(J)["operations"]), "every operation says")

print("\n── the Aufmaßblatt ──")
from services.quote_pdf import render_quote_pdf  # noqa: E402

lines_pdf = [{**ln, "is_selected": True, "is_optional": False, "vat_rate": 20,
              "tax_treatment": "standard", "net_amount": E.printed_net([ln])}
             for ln in named]
quote = {"quote_number": "A-1", "title": "Test", "lines": lines_pdf,
         "net_total": E.printed_net(named), "vat_total": 0, "gross_total": E.printed_net(named),
         "aufmass_sheets": [{**three, "trade": "boden", "label": "EG", "job_label": "Laminat"},
                            {"basis": "wand", "rows": [room], "trade": "maler",
                             "label": "Wohnen", "job_label": "Innenanstrich"}]}
pdf = render_quote_pdf(quote, pro={"business_name": "Test GmbH"}, customer={"name": "Erika"})
from pypdf import PdfReader  # noqa: E402

text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
check("Aufmaßblatt" in text, "the annex is printed")
check("Zimmer 2" in text and "53,7" in text, "with its rooms and the 53,7 m edge")
check("41,40" in text and "2,50" in text, "and the Maler wall after the 2,5 m² rule")
pdf0 = render_quote_pdf({**quote, "aufmass_sheets": []}, pro={"business_name": "Test GmbH"},
                        customer={"name": "Erika"})
check("Aufmaßblatt" not in "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf0)).pages),
      "no Aufmaß, no annex")

if fails:
    print(f"\n{len(fails)} FAILED")
    for x in fails:
        print("  ·", x)
    sys.exit(1)
print("\nALL PASS")
sys.exit(0)
