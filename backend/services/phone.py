"""Phone numbers in one comparable shape: the full international number.

Two numbers were "the same" when their last seven digits matched, which made
a Graz landline and a Munich mobile one person. And anything turned into a
WhatsApp link was rewritten as Austrian, so "0151 2345678" (a German mobile)
became +43 151 2345678. Both need the same thing: the number as it is dialled
from abroad, read with the country it belongs to.

No libphonenumber: these are tradespeople's customer lists in Europe, and the
rules that matter are the calling code and whether the country drops a
leading 0 (trunk prefix) when dialled internationally.
"""
from __future__ import annotations

import re
from typing import Optional

CALLING_CODE = {
    "AT": "43", "DE": "49", "IT": "39", "CH": "41", "LI": "423", "SI": "386",
    "HU": "36", "SK": "421", "CZ": "420", "PL": "48", "HR": "385", "NL": "31",
    "BE": "32", "LU": "352", "FR": "33", "ES": "34", "PT": "351", "DK": "45",
    "SE": "46", "FI": "358", "IE": "353", "EE": "372", "LV": "371", "LT": "370",
    "RO": "40", "BG": "359", "GR": "30", "CY": "357", "MT": "356",
}
# Countries whose national numbers carry no trunk 0 (or, for Italy, keep it
# when dialled from abroad): the digits are appended to the code as they are.
KEEP_LEADING_ZERO = {"IT"}
NO_TRUNK = {"DK", "LU", "MT", "CY", "GR", "ES", "PT", "PL", "EE", "LV", "NO"}


def e164_digits(raw: Optional[str], country: Optional[str] = "AT") -> Optional[str]:
    """The international number as digits without the "+", or None when there
    are too few digits to be a phone number at all.

    "+49 151 2345678", "0049 151 2345678" and, for a German customer,
    "0151 2345678" all give "491512345678".
    """
    if not raw:
        return None
    # "+43 (0) 664 …" is how Austrian and German numbers are printed on
    # letterheads: the bracketed trunk 0 is not dialled after the code.
    s = re.sub(r"\(\s*0\s*\)", "", str(raw)).strip()
    plus = s.startswith("+")
    digits = re.sub(r"\D", "", s)
    if len(digits) < 6:
        return None
    if plus:
        return digits
    if digits.startswith("00"):
        return digits[2:]
    c = (country or "AT").upper()
    code = CALLING_CODE.get(c)
    if not code:
        return digits
    if digits.startswith("0"):
        if c in KEEP_LEADING_ZERO:
            return code + digits
        return code + digits.lstrip("0") if c not in NO_TRUNK else code + digits
    if c in NO_TRUNK or c in KEEP_LEADING_ZERO:
        return code + digits
    # Neither "+" nor "00" nor a trunk 0: either already international without
    # the plus ("4366412345678") or typed without the 0 ("66412345678").
    # A national number never begins with the country's own calling code
    # followed by a full number, so a long one that does is international.
    if digits.startswith(code) and len(digits) >= len(code) + 8:
        return digits
    return code + digits


_CODES = "|".join(sorted(CALLING_CODE.values(), key=len, reverse=True))


def search_pattern(q: Optional[str]) -> Optional[str]:
    """A POSIX pattern for the digits of a stored number, or None when `q` is
    not a phone number. "0732 500137", "+43 732 500137" and "0043 732…" all
    find a number stored in any of these spellings; digits without a 0 in
    front ("500137") may stand anywhere in it.
    """
    s = re.sub(r"\(\s*0\s*\)", "", (q or "").strip())
    if not re.fullmatch(r"\+?[\d\s()/.\-]+", s):
        return None
    digits = re.sub(r"\D", "", s)
    if len(digits) < 3:
        return None
    if s.startswith("+") or digits.startswith("00"):
        rest = digits.removeprefix("00")
        rest = re.sub(f"^({_CODES})", "", rest).lstrip("0") or rest
    elif digits.startswith("0"):
        rest = digits.lstrip("0")
    else:
        return digits if len(digits) >= 5 else None
    return f"^(00)?({_CODES})?0?{rest}" if rest else None
