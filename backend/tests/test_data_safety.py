"""Data-safety checks that need no database (see test_data_safety_db.py)."""
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes.profile_routes import ProfilePatch  # noqa: E402
from routes.pm_pg_routes import DiaryIn, DiaryPatch  # noqa: E402

MIGRATION = (Path(__file__).resolve().parent.parent
             / "db" / "migrations" / "077_diary_customer_visible.sql")


@pytest.mark.parametrize("field", ["business_name", "business_address"])
@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_blank_name_or_address_is_refused(field, blank):
    # cx-01: an unloaded Settings form sent '' for both, with the UID, IBAN
    # and an AT country, and every one of them was written.
    with pytest.raises(ValidationError):
        ProfilePatch(**{field: blank})


def test_left_out_name_and_address_are_kept():
    body = ProfilePatch(tagline="x")
    assert body.model_dump(exclude_none=True) == {"tagline": "x"}


def test_name_is_trimmed_not_refused():
    assert ProfilePatch(business_name="  Probe Bau ").business_name == "Probe Bau"


def test_optional_fields_can_still_be_cleared():
    assert ProfilePatch(vat_id="").vat_id == ""
    assert ProfilePatch(bank_iban="").bank_iban == ""


def test_diary_entry_is_internal_unless_published():
    # job-10: left out, the column default (false) applies.
    assert "customer_visible" not in DiaryIn(text="a").model_dump(exclude_none=True)
    assert DiaryIn(text="a", customer_visible=True).customer_visible is True


def test_diary_patch_takes_only_visibility():
    assert DiaryPatch(customer_visible=False).customer_visible is False
    with pytest.raises(ValidationError):
        DiaryPatch(customer_visible=True, text="changed")
    with pytest.raises(ValidationError):
        DiaryPatch()


def test_migration_hides_by_default_and_is_idempotent():
    sql = MIGRATION.read_text().lower()
    assert "add column if not exists customer_visible boolean not null default false" in sql
    # No backfill that could publish existing entries.
    assert "update job_diary" not in sql
