"""Migration 083 moves learned rates to job-scoped keys and stops Notdienst
quotes from voting as base rates.

Seeds quotes the way the estimator wrote them before 083 — `{trade}.{op}` keys,
the Notdienst factor missing from the uplift — applies the migration twice and
checks what is left. Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_job_scoped_rates_db.py
"""
from __future__ import annotations

import asyncio
import json
import os
import statistics
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
MIGRATION = ROOT / "db" / "migrations" / "083_job_scoped_rates.sql"

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the 083 test")
    sys.exit(0)

from services import estimator as E  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


IDX = E.rate_key_index()


def old_key(k: str) -> str:
    """The pre-083 spelling of a job-scoped key: `{trade}.{op}[.material]`."""
    e = IDX.get(k)
    return k if not e or not e["job"] else e["trade"] + k[len(e["job"]):]


def old_lines(est: dict) -> list[dict]:
    f = est["notdienst_factor"]
    out = []
    for ln in est["lines"]:
        ln = dict(ln, rate_key=old_key(ln["rate_key"]))
        # Before 083 the Notdienst factor was a different hourly rate, not an
        # uplift: the setup line said 1.0, labour lines only the condition.
        if ln["kind"] in ("labor", "travel", "other") and not ln["rate_key"].endswith(".entsorgung"):
            ln["uplift"] = round(ln["uplift"] / f, 4)
        out.append(ln)
    return out


async def main() -> int:
    import asyncpg
    c = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
    try:
        uid = await c.fetchval(
            "insert into users (email, password_hash, name, role, onboarding_complete) "
            "values ($1, 'x', 'Rates', 'tradesperson', true) returning id",
            f"rates-{uuid.uuid4().hex[:10]}@example.com")
        pro = await c.fetchval(
            "insert into pro_profiles (user_id, business_name) values ($1, 'Rates') returning id", uid)

        async def quote(positions, status="accepted", group=None, estimate=True, tier="standard"):
            job = await c.fetchval(
                "insert into jobs (pro_id, title) values ($1, 'Rates') returning id", pro)
            qid = await c.fetchval(
                "insert into quotes (pro_id, job_id, status, title, tier, group_id) "
                "values ($1, $2, 'draft', 'Rates', $3, coalesce($4, gen_random_uuid())) "
                "returning id", pro, job, tier, group)
            pos, taught = 0, []
            for job_key, answers in positions:
                est = E.estimate(job_key, answers, country="AT")
                lines = old_lines(est)
                for ln in lines:
                    pos += 1
                    await c.execute(
                        "insert into quote_lines (quote_id, position, kind, description, qty, unit, "
                        "unit_price, waste_factor, is_optional, is_selected, rate_key, uplift) "
                        "values ($1,$2,$3,$4,$5,$6,$7,$8,false,true,$9,$10)",
                        qid, pos, ln["kind"], ln["description"], ln["qty"], ln["unit"],
                        ln["unit_price"], ln["waste_factor"], ln["rate_key"], ln["uplift"])
                    taught.append(ln)
                if estimate:
                    await c.execute(
                        "insert into job_estimates (pro_id, job_id, quote_id, catalogue_version, "
                        "job_key, trade, country, tier, answers, qty, unit, hours_low, hours_high, lines) "
                        "values ($1,$2,$3,'t',$4,$5,'AT',$6,$7,$8,$9,$10,$11,$12)",
                        pro, job, qid, job_key, est["job"]["trade"], tier, json.dumps(answers),
                        est["qty"], est["job"]["unit"], est["hours"][0], est["hours"][1],
                        json.dumps(lines))
            if status != "draft":
                await c.execute("update quotes set status = $2 where id = $1", qid, status)
            if status == "accepted":
                seen = set()
                for ln in taught:
                    if ln["rate_key"] in seen or ln["unit_price"] <= 0:
                        continue
                    seen.add(ln["rate_key"])
                    await c.execute(
                        "insert into pro_rate_samples (pro_id, key, amount, unit, quote_id, uplift) "
                        "values ($1,$2,$3,$4,$5,$6)",
                        pro, ln["rate_key"], ln["unit_price"], ln["unit"], qid, ln["uplift"])
            return qid

        bad = await quote([("sanitaer.bad_komplett", {})])
        wc = await quote([("sanitaer.wc_tauschen", {})])
        multi = await quote([("sanitaer.armatur", {}), ("sanitaer.waschtisch", {})])
        night = await quote([("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"})])
        door = await quote([("schluessel.tueroeffnung", {"zeit": "nacht_sonntag"})])
        door_day = await quote([("schluessel.tueroeffnung", {"zeit": "regulaer"})])
        open_pool = await quote([("garten.pool", {})], status="sent")
        pool = await quote([("garten.pool", {})])
        orphan = await quote([("maler.tuer_lackieren", {})], estimate=False)
        washer = await quote([("sanitaer.waschmaschinenanschluss", {})])
        # Tiers: the estimate is stored against the first sibling only.
        group = str(uuid.uuid4())
        await quote([("maler.innenanstrich", {"qty": 60})], status="draft", group=group, tier="basic")
        tier_q = await quote([("maler.innenanstrich", {"qty": 60})], group=group,
                             estimate=False, tier="standard")

        # Learned rates as the pre-083 code left them.
        rows = await c.fetch("select key, amount, uplift, unit from pro_rate_samples "
                             "where pro_id = $1 and uplift > 0", pro)
        by: dict = {}
        for r in rows:
            by.setdefault(r["key"], []).append((float(r["amount"]) / float(r["uplift"]), r["unit"]))
        for k, v in by.items():
            await c.execute(
                "insert into pro_rates (pro_id, key, label, unit, amount, trade, times_used) "
                "values ($1,$2,'x',$3,$4,$5,$6)", pro, k, v[0][1],
                round(statistics.median(a for a, _ in v), 2), k.split(".")[0], len(v))
        await c.execute("update pro_rates set is_manual = true, amount = 999 "
                        "where pro_id = $1 and key = 'garten.aushub'", pro)
        await c.execute("update pro_rates set is_manual = true, amount = 777 "
                        "where pro_id = $1 and key = 'sanitaer.montage'", pro)
        await c.execute("insert into pro_rates (pro_id, key, label, unit, amount) "
                        "values ($1, 'wall_paint_m2', 'x', 'm²', 12)", pro)
        before = {r["key"]: float(r["amount"]) for r in await c.fetch(
            "select key, amount from pro_rates where pro_id = $1", pro)}
        # The catalogue's figures, not constants: Wave B moved the rates, and
        # made the Türöffnung's night a `zeit` uplift on the whole job rather
        # than a Notdienst rate (it is no longer emergency_capable), so a night
        # door no longer pulls the Montage hourly rate even before 083.
        # Wave C (svc-11): the Türöffnung has its own rate class, so its setup
        # line learns into `schluessel.stundensatz`, not the Montage card.
        door_job = E.get_job("schluessel.tueroeffnung")
        door_key = E.setup_rate_key(door_job)
        mon = sum(E.catalogue()["hourly_rates"]["AT"][E.rate_trade(door_job)]) / 2
        door_f = E.estimate("schluessel.tueroeffnung", {"zeit": "nacht_sonntag"},
                            country="AT")["notdienst_factor"]
        pulled = round((mon * door_f + mon) / 2, 2)
        check(before[door_key] == pulled,
              f"before: the night Türöffnung left {door_key} at {pulled:.2f}")
        check("sanitaer.demontage" in before and "sanitaer.wc_tauschen.demontage" not in before,
              "before: one Demontage rate for the WC, the bathroom and the basin")

        sql = MIGRATION.read_text()
        await c.execute(sql)
        snap1 = [dict(r) for r in await c.fetch(
            "select key, amount, is_manual, unit, trade from pro_rates where pro_id = $1 order by key", pro)]
        samples1 = [dict(r) for r in await c.fetch(
            "select quote_id, key, uplift from pro_rate_samples where pro_id = $1 order by 1, 2", pro)]
        await c.execute(sql)   # idempotent
        snap2 = [dict(r) for r in await c.fetch(
            "select key, amount, is_manual, unit, trade from pro_rates where pro_id = $1 order by key", pro)]
        samples2 = [dict(r) for r in await c.fetch(
            "select quote_id, key, uplift from pro_rate_samples where pro_id = $1 order by 1, 2", pro)]
        check(snap1 == snap2 and samples1 == samples2, "applying 083 twice changes nothing")

        after = {r["key"]: r for r in snap2}

        async def keys(qid):
            return [r["rate_key"] for r in await c.fetch(
                "select rate_key from quote_lines where quote_id = $1 order by position", qid)]

        old_shape = [k for k in after
                     if k.count(".") == 1 and not k.endswith((".stundensatz", ".entsorgung"))
                     and not after[k]["is_manual"]]
        check(not old_shape, f"no learned {{trade}}.{{op}} rate is left ({old_shape})")
        check("sanitaer.wc_tauschen.montage" in after and "sanitaer.bad_komplett.montage" in after
              and after["sanitaer.wc_tauschen.montage"]["amount"]
              != after["sanitaer.bad_komplett.montage"]["amount"],
              "the WC and the bathroom each keep their own Montage rate")
        check(all(k.startswith("sanitaer.wc_tauschen.") or k.count(".") == 1 for k in await keys(wc)),
              "the WC quote's lines carry the WC's keys")
        check(all(k.startswith("garten.pool.") or k.count(".") == 1 for k in await keys(open_pool)),
              "an open quote is rekeyed too, so accepting it later teaches the right key")
        mk = await keys(multi)
        check(None in mk and not any(k and k.count(".") == 1
                                     and not k.endswith((".stundensatz", ".entsorgung"))
                                     for k in mk),
              "an operation two positions of one quote share cannot be attributed and is dropped")
        check(all(k is None or k.count(".") == 1 for k in await keys(orphan)),
              "a quote with no estimate keeps its trade-wide lines only")
        wk = await keys(washer)
        check("sanitaer.waschmaschinenanschluss.armatur.material" in wk,
              "an old three-part material key is rekeyed to its job")
        check(any(k and k.startswith("maler.innenanstrich.") for k in await keys(tier_q))
              and "maler.innenanstrich.anstrich2" in after,
              "a tier sibling is attributed through its group")
        check(after.get("garten.pool.aushub", {}).get("is_manual")
              and float(after["garten.pool.aushub"]["amount"]) == 999,
              "a typed rate whose samples point to one job moves with them")
        check(after.get("sanitaer.montage", {}).get("is_manual") is True,
              "a typed rate spread over several jobs stays where the pro can see it")
        check("wall_paint_m2" in after, "rates that were never learned are untouched")
        check(after["schluessel.tueroeffnung.oeffnung"]["trade"] == "montage",
              "a job key whose prefix is not its trade is filed under its trade")

        # E2: the night quotes no longer vote.
        san = sum(E.catalogue()["hourly_rates"]["AT"]["sanitaer"]) / 2
        check(float(after[door_key]["amount"]) == mon,
              f"{door_key} is the weekday {mon:.2f}; the night call-out no longer votes")
        check("montage.stundensatz" not in after,
              "the Türöffnung no longer learns into the Montage hourly rate (svc-11)")
        check(float(after["sanitaer.stundensatz"]["amount"]) == san,
              f"the Sanitär hourly rate is the weekday {san:.2f}, not the night rate")
        nvotes = await c.fetch(
            "select key, uplift from pro_rate_samples where quote_id = $1", night)
        check(all(r["uplift"] is None for r in nvotes
                  if not r["key"].endswith((".entsorgung", ".material"))),
              "the night quote's labour samples are kept as evidence, without a vote")
        check(any(r["uplift"] is not None for r in nvotes),
              "its material and disposal still vote")

        # What the estimator does with the migrated rate card.
        from repositories import rates as rates_repo  # noqa: F401  (import check)
        card = {r["key"]: {"amount": float(r["amount"]), "unit": r["unit"]} for r in snap2}
        cold = E.estimate("sanitaer.armatur", {}, country="AT")["lines_net"]
        warm = E.estimate("sanitaer.armatur", {}, country="AT", rates=card)["lines_net"]
        check(abs(warm - cold) < 0.01,
              f"an Armatur after a learned bathroom prices as cold ({cold} / {warm})")
        cold = E.estimate("schluessel.tueroeffnung", {"zeit": "regulaer"}, country="AT")["lines_net"]
        warm = E.estimate("schluessel.tueroeffnung", {"zeit": "regulaer"}, country="AT",
                          rates=card)["lines_net"]
        check(abs(warm - cold) < 0.01,
              f"a weekday Türöffnung after a night one prices as cold ({cold} / {warm})")
        _ = (bad, door, door_day, pool)
    finally:
        try:
            await asyncio.wait_for(c.close(), 3)
        except Exception:  # noqa: BLE001 — PGlite can be slow to say goodbye
            pass
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
