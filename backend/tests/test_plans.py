"""services/plans.py: every plan x section x status, the read-only gate,
held enquiries and the catalogue shaping (go-live package P5). No database."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import plan_catalog, plans  # noqa: E402

NOW = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


def eff(plan="explorer", status="trial", ends=NOW + 10 * DAY, ended=None, admin=False):
    return plans.effective(plans.State(plan=plan, status=status, trial_ends_at=ends,
                                       ended_at=ended, admin=admin), NOW)


# Every combination the matrix and the stored status can produce.
STATES = {
    "trial": lambda p: eff("explorer", "trial"),
    "trial_expired": lambda p: eff("explorer", "trial", ends=NOW - DAY),
    "active": lambda p: eff(p, "active", ends=NOW - 40 * DAY),
    "ended": lambda p: eff(p, "ended", ended=NOW - DAY),
}


# ── the matrix ─────────────────────────────────────────────────────────

def test_plans_are_the_catalogue_software_items():
    assert plans.PLANS == ("explorer", "solo", "team", "solo_plus", "team_plus")
    assert set(plans.MATRIX) == set(plans.PLANS)
    assert plans.TRIAL_DAYS == 30 and plans.TRIAL_LIMIT == 10


def test_matrix_features():
    m = plans.MATRIX
    # explorer: everything in Team plus the widget
    assert m["explorer"]["projects"] and m["explorer"]["team"] and m["explorer"]["widget"]
    assert (m["solo"]["projects"], m["solo"]["team"], m["solo"]["widget"]) == (False, False, False)
    assert (m["team"]["projects"], m["team"]["team"], m["team"]["widget"]) == (True, True, False)
    assert (m["solo_plus"]["projects"], m["solo_plus"]["team"], m["solo_plus"]["widget"]) == (False, False, True)
    assert (m["team_plus"]["projects"], m["team_plus"]["team"], m["team_plus"]["widget"]) == (True, True, True)
    assert plans.plans_with("widget") == ["solo_plus", "team_plus"]
    assert plans.plans_with("projects") == ["team", "team_plus"]


@pytest.mark.parametrize("plan", plans.PLANS)
@pytest.mark.parametrize("section", plans.SECTIONS)
@pytest.mark.parametrize("status", list(STATES))
def test_every_plan_section_status(plan, section, status):
    if plan == "explorer" and status == "active":
        pytest.skip("explorer is never an active paid plan")
    if plan != "explorer" and status in ("trial", "trial_expired"):
        pytest.skip("a trial is always the explorer plan")
    e = STATES[status](plan)
    for used in (0, 9, 10, 11, 500):
        r = plans.can_create(e, section, used)
        if status in ("trial_expired", "ended"):
            assert r is not None and r.code == "plan_required", (plan, section, status, used)
            assert r.body()["code"] == "plan_required"
        elif status == "trial":
            if used < 10:
                assert r is None
            else:
                assert r.code == "plan_limit" and r.limit == 10 and r.used == used
                b = r.body()
                assert b["code"] == "plan_limit" and b["section"] == section
                assert b["limit"] == 10 and b["used"] == used and b["detail"]
        else:  # active paid plan
            if section == "projekte" and not plans.MATRIX[plan]["projects"]:
                assert r.code == "plan_feature" and r.feature == "projects"
                assert r.body()["plans"] == ["team", "team_plus"]
            else:
                assert r is None, (plan, section, used)
    # An admin is never limited, whatever the state.
    admin = plans.effective(plans.State(plan=e.plan, status={"trial_expired": "trial"}.get(status, status)
                                        if status != "active" else "active",
                                        trial_ends_at=NOW - DAY if status == "trial_expired" else NOW + DAY,
                                        ended_at=NOW - DAY, admin=True), NOW)
    assert plans.can_create(admin, section, 10_000) is None
    assert admin.read_only is False


def test_unknown_section_is_a_bug_not_a_pass():
    with pytest.raises(ValueError):
        plans.can_create(eff(), "rezepte", 0)
    with pytest.raises(ValueError):
        plans.can_use(eff(), "teleport")


# ── status and days ────────────────────────────────────────────────────

def test_trial_days_left_and_expiry():
    assert eff(ends=NOW + 30 * DAY).days_left == 30
    assert eff(ends=NOW + timedelta(hours=1)).days_left == 1
    e = eff(ends=NOW + 10 * DAY)
    assert e.status == "trial" and not e.read_only and e.days_left == 10
    gone = eff(ends=NOW)
    assert gone.status == "ended" and gone.read_only and gone.ended_since == NOW
    assert gone.days_left is None


def test_trial_end_is_30_days_from_sign_up():
    assert plans.trial_end(NOW) == NOW + 30 * DAY


def test_active_plan_never_expires_by_itself():
    e = eff("solo", "active", ends=NOW - 400 * DAY)
    assert e.status == "active" and not e.read_only and e.days_left is None


def test_ended_by_admin_keeps_its_time():
    e = eff("team", "ended", ended=NOW - 3 * DAY)
    assert e.read_only and e.ended_since == NOW - 3 * DAY
    # Ended without a recorded time: the trial end stands in.
    e2 = eff("explorer", "ended", ends=NOW - 5 * DAY, ended=None)
    assert e2.ended_since == NOW - 5 * DAY


def test_impossible_stored_states_fall_back_to_the_trial():
    assert eff("explorer", "active").status == "trial"
    assert eff("nonsense", "trial").plan == "explorer"
    assert eff("solo", "bogus").status == "trial"


def test_limits_only_in_the_trial():
    for p in plans.PAID_PLANS:
        e = eff(p, "active")
        assert all(e.limit(s) is None for s in plans.SECTIONS)
    assert all(eff().limit(s) == 10 for s in plans.SECTIONS)
    assert all(eff(ends=NOW - DAY).limit(s) is None for s in plans.SECTIONS)


def test_usage_lists_every_section():
    u = plans.usage(eff(), {"angebote": 7})
    assert list(u) == list(plans.SECTIONS)
    assert u["angebote"] == {"used": 7, "limit": 10} and u["ausgaben"] == {"used": 0, "limit": 10}
    assert plans.usage(eff("team", "active"), {"angebote": 70})["angebote"] == {"used": 70, "limit": None}


# ── features ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("plan", plans.PAID_PLANS)
@pytest.mark.parametrize("feature", plans.FEATURES)
def test_features_per_paid_plan(plan, feature):
    e = eff(plan, "active")
    r = plans.can_use(e, feature)
    assert (r is None) == plans.MATRIX[plan][feature]
    if r:
        assert r.code == "plan_feature" and r.body()["plans"] == plans.plans_with(feature)
    ended = eff(plan, "ended", ended=NOW - DAY)
    assert plans.can_use(ended, feature).code == "plan_required"


@pytest.mark.parametrize("feature", plans.FEATURES)
def test_trial_has_every_feature(feature):
    assert plans.can_use(eff(), feature) is None
    assert plans.can_use(eff(admin=True, status="ended", ended=NOW - DAY), feature) is None


# ── enquiries ──────────────────────────────────────────────────────────

def test_enquiries_in_the_trial():
    assert plans.enquiry_route(eff(), 0) == "accept"
    assert plans.enquiry_route(eff(), 9) == "accept"
    assert plans.enquiry_route(eff(), 10) == "hold"
    assert plans.enquiry_route(eff(ends=NOW - DAY), 0) == "hold"


@pytest.mark.parametrize("plan", plans.PAID_PLANS)
def test_enquiries_on_paid_plans(plan):
    want = "accept" if plans.MATRIX[plan]["widget"] else "hold"
    assert plans.enquiry_route(eff(plan, "active"), 0) == want
    assert plans.enquiry_route(eff(plan, "active"), 10_000) == want
    assert plans.enquiry_route(eff(plan, "ended", ended=NOW - DAY), 0) == "hold"
    assert plans.enquiry_route(eff(plan, "ended", ended=NOW - DAY, admin=True), 99) == "accept"


def test_release_on_activation():
    assert plans.releases_on(eff(ends=NOW - DAY), eff("solo", "active"))
    assert not plans.releases_on(eff(), eff("explorer", "trial", ends=NOW + 40 * DAY))


def test_held_purge_timing():
    held = NOW - 60 * DAY
    # Trial running: never, however old.
    assert not plans.held_purge_due(eff(), held, NOW)
    # Trial ended 29 days ago: not yet; 30 days: due.
    assert not plans.held_purge_due(eff(ends=NOW - 29 * DAY), held, NOW)
    assert plans.held_purge_due(eff(ends=NOW - 30 * DAY), held, NOW)
    # Ended by an admin: from that time.
    assert not plans.held_purge_due(eff("team", "ended", ended=NOW - 10 * DAY), held, NOW)
    assert plans.held_purge_due(eff("team", "ended", ended=NOW - 31 * DAY), held, NOW)
    # A plan with the widget holds nothing, so nothing is due.
    assert not plans.held_purge_due(eff("team_plus", "active"), held, NOW)
    # A plan without the widget keeps them, however old: only a business
    # without a plan loses its held enquiries (the owner's rule).
    for plan in plans.PAID_PLANS:
        assert not plans.held_purge_due(eff(plan, "active"), NOW - 365 * DAY, NOW)
    # An admin's business: never.
    assert not plans.held_purge_due(eff(ends=NOW - 90 * DAY, admin=True), held, NOW)


# ── the read-only gate ─────────────────────────────────────────────────

ENDED = eff(ends=NOW - DAY)


@pytest.mark.parametrize("key", sorted(plans.NEVER_LIMITED))
def test_never_limited_routes_pass_when_read_only(key):
    method, path = key.split(" ", 1)
    assert plans.can_mutate(ENDED, method, path) is None


@pytest.mark.parametrize("key", [
    "POST /api/quotes", "POST /api/invoices", "PATCH /api/quotes/{quote_id}",
    "POST /api/invoices/{invoice_id}/issue", "POST /api/jobs", "POST /api/jobs/from-lead",
    "POST /api/recurring", "POST /api/tax/expenses", "PUT /api/calc/drafts/{draft_id}",
    "DELETE /api/jobs/{job_id}", "POST /api/jobs/{job_id}/diary", "POST /api/estimate/quote",
])
def test_creating_and_editing_is_refused_when_read_only(key):
    method, path = key.split(" ", 1)
    r = plans.can_mutate(ENDED, method, path)
    assert r is not None and r.code == "plan_required"
    assert r.body() == {"code": "plan_required", "detail": plans.message_de(r), "plan_page": "/billing",
                        "ended": "trial"}
    # In the trial, on a paid plan, or as an admin: the gate lets it through.
    assert plans.can_mutate(eff(), method, path) is None
    assert plans.can_mutate(eff("solo", "active"), method, path) is None
    assert plans.can_mutate(eff(ends=NOW - DAY, admin=True), method, path) is None


def test_reading_and_non_tenant_routes_always_pass():
    for m in ("GET", "HEAD", "OPTIONS"):
        assert plans.can_mutate(ENDED, m, "/api/quotes") is None
    for p in ("/api/auth/logout", "/api/portal/{share_token}/quotes/{quote_id}/accept",
              "/api/site-open/{public_key}/inquiry", "/api/admin/plans/{pro_id}/activate",
              "/api/pm/public/sub/{sub_token}/diary", "/api/campaigns", "/api/prospector"):
        assert plans.can_mutate(ENDED, "POST", p) is None, p


def test_project_scoped_routes():
    assert plans.project_scoped("POST", "/api/jobs/{job_id}/tasks")
    assert plans.project_scoped("PATCH", "/api/jobs/{job_id}")
    assert plans.project_scoped("POST", "/api/pm/templates")
    assert not plans.project_scoped("GET", "/api/jobs/{job_id}")
    assert not plans.project_scoped("POST", "/api/jobs/{job_id}/draft-invoice")
    assert not plans.project_scoped("POST", "/api/quotes")


def test_messages_are_german_and_name_no_price():
    for r in (plans.Refusal("plan_limit", section="angebote", limit=10, used=10),
              plans.Refusal("plan_feature", feature="projects"),
              plans.Refusal("plan_feature", feature="widget"),
              plans.Refusal("plan_required")):
        m = plans.message_de(r)
        assert m and "€" not in m
    assert "10 Angebote" in plans.message_de(plans.Refusal("plan_limit", section="angebote", limit=10, used=10))


# ── the plan page's catalogue ──────────────────────────────────────────

def _catalogue():
    p = Path(__file__).resolve().parent.parent / "data" / "owner_catalog.json"
    return json.loads(p.read_text(encoding="utf-8"))


def test_catalogue_shape_comes_from_the_file():
    cat = _catalogue()
    items = {i["key"]: i for g in cat["groups"] for i in g["items"]}
    shaped = plan_catalog.shape(cat)
    assert [i["key"] for i in shaped] == list(plans.PLANS)
    for s in shaped:
        src = items[s["key"]]
        assert s["name"] == src["name"] and s["price"] == src["price"]
        assert s["term"] == src.get("term") and s["unit"] == src.get("unit")
        # Entries are texts or {text, status}; those marked "geplant" are left out.
        def shown(entries):
            return [e if isinstance(e, str) else e["text"] for e in entries or []
                    if isinstance(e, str) or not str(e.get("status", "")).lower().startswith("geplant")]
        assert s["includes"] == shown(src.get("includes")) and s["excludes"] == shown(src.get("excludes"))


def test_employee_logins_are_teams_and_the_quote_draft_is_not_advertised():
    items = {i["key"]: i for i in plan_catalog.shape(_catalogue())}
    assert any("Projekte" in x for x in items["team"]["includes"])
    assert any("eigene Logins" in x for x in items["team"]["includes"])
    assert not any("Logins" in x for x in items["solo"]["includes"])
    assert any("nur in Team" in x for x in items["solo"]["excludes"])
    # The number in the text is the number the app holds to.
    from repositories.staff import MAX_STAFF
    assert any(f"bis {MAX_STAFF} Personen" in x for x in items["team"]["includes"])
    # A BMD file nobody has imported yet is never sold without saying so.
    bmd = [x for x in items["solo"]["includes"] if "BMD" in x]
    assert bmd and all("nicht mit einem echten Import getestet" in x for x in bmd)
    everything = str([(i["includes"], i["excludes"]) for i in items.values()])
    assert "KI" not in everything and "Entwurf aus" not in everything


def test_planned_items_and_entries_are_never_shown():
    cat = _catalogue()
    for g in cat["groups"]:
        for i in g["items"]:
            if i["key"] == "team":
                i["status"] = "geplant – noch nicht verfügbar"
            if i["key"] == "solo":
                i["includes"] = [*i["includes"], {"text": "Künftiges", "status": "Geplant"}]
    shaped = plan_catalog.shape(cat)
    assert "team" not in [i["key"] for i in shaped]
    solo = next(i for i in shaped if i["key"] == "solo")
    assert "Künftiges" not in solo["includes"]


def test_catalogue_overrides_reach_the_plan_page():
    from routes import owner_catalog_routes as oc
    merged = oc._merge(_catalogue(), [{"item_key": "solo", "price": 45.0, "term": "jährlich",
                                       "offer_text": None, "status": None, "updated_at": None}])
    solo = next(i for i in plan_catalog.shape(merged) if i["key"] == "solo")
    assert solo["price"] == 45.0 and solo["term"] == "jährlich"


# ── the allowlist names real routes ────────────────────────────────────

def _mounted():
    import importlib.util
    import os
    os.environ.setdefault("JWT_SECRET", "test-secret-for-route-listing")
    p = Path(__file__).resolve().parents[2] / "api" / "index.py"
    spec = importlib.util.spec_from_file_location("p5_index_for_routes", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = set()
    for r in mod.app.routes:
        for m in getattr(r, "methods", None) or ():
            out.add(f"{m} {r.path}")
    return out


def test_every_allowlisted_route_is_mounted():
    mounted = _mounted()
    missing = sorted(k for k in plans.NEVER_LIMITED if k not in mounted)
    assert not missing, f"NEVER_LIMITED names routes that do not exist: {missing}"
    # and the plan routes themselves are mounted
    for k in ("GET /api/plan", "GET /api/plan/catalog", "POST /api/plan/request",
              "GET /api/admin/plans", "POST /api/admin/plans/{pro_id}/activate",
              "POST /api/admin/plans/{pro_id}/extend", "POST /api/admin/plans/{pro_id}/end",
              "GET /api/admin/plan-requests", "POST /api/admin/plan-requests/{request_id}/done"):
        assert k in mounted, k


# ── a held calculator enquiry keeps what its estimate row needs ────────

def test_held_estimate_survives_the_round_trip():
    from services import estimator, web_leads
    est = estimator.estimate("maler.innenanstrich", {"wandflaeche": 80}, country="AT")
    direct = web_leads._estimate_row("p", "j", est)
    stored = json.loads(json.dumps(web_leads._estimate_min(est), default=str))
    again = web_leads._estimate_row("p", "j", stored)
    assert again == direct
    assert web_leads._estimate_min(None) is None and web_leads._job_min(None) is None


# ── which section a job is counted in ──────────────────────────────────

@pytest.mark.parametrize("mode,enquiry,visit,want", [
    ("simple", False, False, "auftraege"),
    ("simple", True, False, "anfragen"),
    ("project", False, False, "projekte"),
    ("project", True, False, "projekte"),        # "Neues Projekt" via the capture form
    ("recurring", False, False, "auftraege"),    # captured as recurring, no contract
    ("recurring", True, False, "anfragen"),
    ("recurring", False, True, None),            # a Wartung visit
    ("simple", False, True, None),
    (None, False, False, "auftraege"),
])
def test_job_section(mode, enquiry, visit, want):
    assert plans.job_section(mode, enquiry, visit) == want


def test_job_sections_are_sections():
    for mode in ("simple", "project", "recurring"):
        for enquiry in (False, True):
            got = plans.job_section(mode, enquiry, False)
            assert got in plans.SECTIONS


# ── what ended: the trial or a paid plan ───────────────────────────────

def test_ended_kind_and_wording():
    assert eff().ended_kind is None
    assert eff("solo", "active").ended_kind is None
    trial = eff(ends=NOW - DAY)
    assert trial.ended_kind == "trial"
    paid = eff("team", "ended", ended=NOW - DAY)
    assert paid.ended_kind == "plan"
    assert eff("explorer", "ended", ended=NOW - DAY).ended_kind == "trial"
    r_trial = plans.can_create(trial, "angebote", 0)
    r_paid = plans.can_create(paid, "angebote", 0)
    assert r_trial.body()["ended"] == "trial" and "Testphase" in r_trial.body()["detail"]
    assert r_paid.body()["ended"] == "plan" and "Ihr Plan ist beendet" in r_paid.body()["detail"]
    assert "Testphase" not in r_paid.body()["detail"]
    assert plans.can_mutate(paid, "POST", "/api/jobs").ended == "plan"
    assert plans.can_use(paid, "widget").ended == "plan"
