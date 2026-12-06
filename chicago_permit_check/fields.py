"""The 35 fields the checker reads, their kinds, and the patterns they must match."""
import re
from decimal import Decimal
from typing import Tuple

FIELDS: Tuple[str, ...] = (
    "id", "permit_", "permit_status", "permit_milestone", "permit_type",
    "review_type", "application_start_date", "issue_date", "processing_time",
    "work_type", "residential_unit_change",
    "building_fee_paid", "zoning_fee_paid", "other_fee_paid", "subtotal_paid",
    "building_fee_unpaid", "zoning_fee_unpaid", "other_fee_unpaid", "subtotal_unpaid",
    "building_fee_waived", "zoning_fee_waived", "other_fee_waived", "subtotal_waived",
    "building_fee_subtotal", "zoning_fee_subtotal", "other_fee_subtotal", "total_fee",
    "reported_cost", "community_area", "census_tract", "ward",
    "xcoordinate", "ycoordinate", "latitude", "longitude",
)

KEYS: Tuple[str, ...] = ("id", "permit_")
TEXTS: Tuple[str, ...] = ("permit_status", "permit_milestone", "permit_type", "review_type", "work_type")
DATES: Tuple[str, ...] = ("application_start_date", "issue_date")
FEES: Tuple[str, ...] = FIELDS[11:27]
# The nine fee parts; the seven sums are built from them.
PARTS: Tuple[str, ...] = tuple(f for f in FEES if not f.startswith("subtotal_") and not f.endswith("_subtotal") and f != "total_fee")
# Every field that is not a key, a text or a date holds a decimal or is empty.
DECIMALS: Tuple[str, ...] = tuple(f for f in FIELDS if f not in KEYS + TEXTS + DATES)

# (stated field, three part fields), in the order the checker tests them.
SUMS: Tuple[Tuple[str, Tuple[str, str, str]], ...] = (
    ("subtotal_paid", ("building_fee_paid", "zoning_fee_paid", "other_fee_paid")),
    ("subtotal_unpaid", ("building_fee_unpaid", "zoning_fee_unpaid", "other_fee_unpaid")),
    ("subtotal_waived", ("building_fee_waived", "zoning_fee_waived", "other_fee_waived")),
    ("building_fee_subtotal", ("building_fee_paid", "building_fee_unpaid", "building_fee_waived")),
    ("zoning_fee_subtotal", ("zoning_fee_paid", "zoning_fee_unpaid", "zoning_fee_waived")),
    ("other_fee_subtotal", ("other_fee_paid", "other_fee_unpaid", "other_fee_waived")),
    ("total_fee", ("subtotal_paid", "subtotal_unpaid", "subtotal_waived")),
)

KEY_RE = re.compile(r"[A-Za-z0-9]{1,20}")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T00:00:00\.000")
DECIMAL_RE = re.compile(r"-?[0-9]{1,12}(\.[0-9]{1,20})?")
WHOLE_RE = re.compile(r"[0-9]{1,12}")

SLOW_DAYS = 3650
COMMUNITY_AREAS = (1, 77)
WARDS = (1, 50)
LAT_BOX = (Decimal("41.6"), Decimal("42.1"))
LON_BOX = (Decimal("-88.0"), Decimal("-87.5"))
