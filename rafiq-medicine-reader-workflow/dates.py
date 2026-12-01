"""Defensive expiry date parser supporting MM/YYYY, MM/YY, DD/MM/YYYY, and Arabic-Indic digits."""

import calendar
import re
from datetime import date

ARABIC_INDIC_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize_digits(text: str) -> str:
    """Convert Arabic-Indic digits to ASCII digits."""
    return text.translate(ARABIC_INDIC_MAP)


def parse_expiry_date(text: str) -> date | None:
    """Extract the first plausible expiry date from OCR text."""
    if not text:
        return None
    norm = normalize_digits(text)

    # 1. DD/MM/YYYY or DD-MM-YYYY
    m_dmy = re.search(r"\b(0?[1-9]|[12]\d|3[01])[/-](0?[1-9]|1[0-2])[/-](20\d{2})\b", norm)
    if m_dmy:
        day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        try:
            return date(year, month, day)
        except ValueError:
            pass

    # 2. MM/YYYY or MM-YYYY
    m_my4 = re.search(r"\b(0?[1-9]|1[0-2])[/-](20\d{2})\b", norm)
    if m_my4:
        month, year = int(m_my4.group(1)), int(m_my4.group(2))
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, last_day)

    # 3. MM/YY or MM-YY
    m_my2 = re.search(r"\b(0?[1-9]|1[0-2])[/-](\d{2})\b", norm)
    if m_my2:
        month, year = int(m_my2.group(1)), 2000 + int(m_my2.group(2))
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, last_day)

    return None


def check_expiry(text: str, today: date | None = None) -> tuple[bool, str | None]:
    """Return (is_expired, expiry_warning_ar)."""
    exp = parse_expiry_date(text)
    if exp is None:
        return False, None
    ref = today or date.today()
    if exp < ref:
        return True, f"تحذير: الدواء ده منتهي الصلاحية (تاريخ الانتهاء {exp.strftime('%m/%Y')})."
    return False, None
