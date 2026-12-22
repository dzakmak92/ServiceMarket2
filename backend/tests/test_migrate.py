"""The migration runner's pure parts: ordering, Supabase matching, selection.

Run with: python -m pytest -q backend/tests/test_migrate.py
(The database half was exercised against a fresh PGlite: 001–046 applied in
order, a failing file rolled back and stopped the run, a second run applied
nothing, and Supabase's history was adopted instead of re-applied.)
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import migrate  # noqa: E402


def _files(tmp_path, names):
    for n in names:
        (tmp_path / n).write_text("select 1;\n")
    return migrate.discover(tmp_path)


def test_numeric_order_and_ignored_files(tmp_path):
    ms = _files(tmp_path, ["010_b.sql", "002_a.sql", "100_c.sql", "notes.sql", "README.md"])
    assert [m.filename for m in ms] == ["002_a.sql", "010_b.sql", "100_c.sql"]
    assert ms[0].slug == "a" and ms[0].stem == "002_a"


def test_duplicate_numbers_run_in_name_order(tmp_path, capsys):
    # Parallel branches can both take 075; refusing would block every merge.
    ms = _files(tmp_path, ["075_y.sql", "075_x.sql", "074_a.sql"])
    assert [m.filename for m in ms] == ["074_a.sql", "075_x.sql", "075_y.sql"]
    assert "075" in capsys.readouterr().err


def test_repository_migrations_are_well_formed():
    ms = migrate.discover()
    assert ms and ms[0].filename == "001_foundation.sql"


def test_supabase_matching(tmp_path):
    ms = _files(tmp_path, ["016_password_reset.sql", "017_meister_document.sql",
                           "018_shared.sql", "019_shared.sql", "020_other.sql"])
    rows = [("20260101000000", "016_password_reset"),   # full stem as name
            ("20260102000000", "meister_document"),     # slug as name
            ("20260103000000", "shared"),               # ambiguous slug: no match
            ("020_other", None)]                        # stem as version
    assert migrate.supabase_matches(ms, rows) == {
        "016_password_reset.sql", "017_meister_document.sql", "020_other.sql"}


def test_select_for_mark_applied(tmp_path):
    ms = _files(tmp_path, ["001_a.sql", "046_b.sql", "075_c.sql"])
    assert [m.number for m in migrate.select(ms, "046", [])] == [1, 46]
    assert [m.number for m in migrate.select(ms, None, ["075_c"])] == [75]
    with pytest.raises(SystemExit):
        migrate.select(ms, None, ["999_nope.sql"])
    with pytest.raises(SystemExit):
        migrate.select(ms, None, [])


@pytest.mark.parametrize("sql,expected", [
    ("-- only a note\n-- applied elsewhere\n", False),
    ("/* block */\n  ;\n", False),
    ("-- note\ncreate table t (id int);", True),
    ("select 1", True),
])
def test_has_statements(sql, expected):
    assert migrate.has_statements(sql) is expected


def test_remote_hosts_are_not_local():
    assert migrate._is_local("postgresql://postgres@127.0.0.1:6626/postgres")
    assert not migrate._is_local("postgresql://u:p@aws-0-eu-west-1.pooler.supabase.com:5432/postgres")
