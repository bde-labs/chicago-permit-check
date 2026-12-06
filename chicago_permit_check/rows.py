"""The row checks: layout, dates, fees and place."""
import datetime
from decimal import Decimal, localcontext
from typing import Dict, Optional, Set

from .fields import (
    COMMUNITY_AREAS, DATE_RE, DATES, DECIMAL_RE, DECIMALS, FEES, FIELDS, KEY_RE, KEYS,
    LAT_BOX, LON_BOX, PARTS, SLOW_DAYS, SUMS, WARDS,
)
from .model import Report


class Checker:
    """Feed rows in file order with check_row, then call finish once."""

    def __init__(self, report: Report) -> None:
        self.report = report
        self.rows = 0
        self.no_start = 0
        self.latlon_missing = 0
        self.cost_empty = 0
        self.cost_zero = 0
        self.cost_negative = 0
        self.seen: Dict[str, Set[str]] = {"id": set(), "permit_": set()}

    def check_row(self, number: int, values: Optional[Dict[str, Optional[str]]], problem: str) -> None:
        self.rows += 1
        if values is None:
            self.report.add("row%d" % number, "layout", "error", problem)
            return
        permit = values["permit_"]
        name = permit if permit is not None and KEY_RE.fullmatch(permit) else "row%d" % number
        good: Dict[str, str] = {}
        for f in FIELDS:
            problem = _layout_problem(f, values[f])
            if problem:
                self.report.add(name, "layout", "error", problem)
            else:
                good[f] = values[f] or ""
        for f in KEYS:
            if f in good:
                if good[f] in self.seen[f]:
                    self.report.add(name, "layout", "error", "%s repeats an earlier row" % f)
                else:
                    self.seen[f].add(good[f])
        if good.get("application_start_date") == "":
            self.no_start += 1
        self._dates(name, good)
        self._fees(name, good)
        self._place(name, good)

    def _dates(self, name: str, good: Dict[str, str]) -> None:
        if "application_start_date" not in good or "issue_date" not in good:
            return
        start, issue = good["application_start_date"], good["issue_date"]
        stated = good.get("processing_time")
        if start == "" or issue == "":
            if stated:
                empty = "application_start_date" if start == "" else "issue_date"
                self.report.add(name, "processing-time", "error",
                                "processing_time is %s but %s is empty" % (stated, empty))
            return
        days = (_date(issue) - _date(start)).days
        if stated == "":
            self.report.add(name, "processing-time", "error",
                            "processing_time is empty but issue_date - application_start_date = %d days" % days)
        elif stated is not None and Decimal(stated) != days:
            self.report.add(name, "processing-time", "error",
                            "processing_time is %s but issue_date - application_start_date = %d days" % (stated, days))
        if days < 0:
            self.report.add(name, "issue-before-start", "warning",
                            "issue_date is %d days before application_start_date" % -days)
        elif days > SLOW_DAYS:
            self.report.add(name, "slow", "info",
                            "%d days from application_start_date to issue_date (more than %d)" % (days, SLOW_DAYS))

    def _fees(self, name: str, good: Dict[str, str]) -> None:
        with localcontext() as ctx:
            ctx.prec = 60
            for stated, parts in SUMS:
                if stated not in good or any(p not in good for p in parts):
                    continue
                computed = sum((Decimal(good[p]) for p in parts), Decimal(0))
                if Decimal(good[stated]) != computed:
                    self.report.add(name, "fee-sum", "error", "%s is %s but %s = %s"
                                    % (stated, good[stated], " + ".join(parts), computed))
        for f in PARTS:
            if f in good and Decimal(good[f]) < 0:
                self.report.add(name, "negative-fee", "warning", "%s is %s" % (f, good[f]))

    def _place(self, name: str, good: Dict[str, str]) -> None:
        for f, (low, high) in (("community_area", COMMUNITY_AREAS), ("ward", WARDS)):
            v = good.get(f, "")
            if v != "":
                num = Decimal(v)
                if not (low <= num <= high and num == int(num)):
                    self.report.add(name, f.replace("_", "-"), "warning",
                                    "%s is %s; expected a whole number from %d to %d" % (f, v, low, high))
        lat, lon = good.get("latitude"), good.get("longitude")
        if lat is not None and lon is not None:
            if (lat == "") != (lon == ""):
                self.report.add(name, "coordinates", "warning",
                                "only one of latitude and longitude is present")
            elif lat != "" and not (LAT_BOX[0] <= Decimal(lat) <= LAT_BOX[1]
                                    and LON_BOX[0] <= Decimal(lon) <= LON_BOX[1]):
                self.report.add(name, "coordinates", "warning",
                                "latitude or longitude is outside the Chicago box %s to %s, %s to %s"
                                % (LAT_BOX[0], LAT_BOX[1], LON_BOX[0], LON_BOX[1]))
            if lat == "" and lon == "" and good.get("xcoordinate", "") != "" and good.get("ycoordinate", "") != "":
                self.latlon_missing += 1
        cost = good.get("reported_cost")
        if cost == "":
            self.cost_empty += 1
        elif cost is not None:
            value = Decimal(cost)
            if value == 0:
                self.cost_zero += 1
            elif value < 0:
                self.cost_negative += 1

    def finish(self) -> None:
        self.report.add("-", "layout", "info", "%d rows, %d with an empty application_start_date"
                        % (self.rows, self.no_start))
        self.report.add("-", "latlon-missing", "info",
                        "%d rows have xcoordinate and ycoordinate but no latitude or longitude"
                        % self.latlon_missing)
        self.report.add("-", "cost", "info", "reported_cost is empty on %d rows, 0 on %d and negative on %d"
                        % (self.cost_empty, self.cost_zero, self.cost_negative))


def _layout_problem(f: str, v: Optional[str]) -> str:
    if v is None:
        return "%s is not a text value" % f
    if f in KEYS:
        if v == "":
            return "%s is empty" % f
        return "" if KEY_RE.fullmatch(v) else "%s is not 1 to 20 letters and digits" % f
    if f in DATES:
        if v == "" or (DATE_RE.fullmatch(v) and _date(v) is not None):
            return ""
        return "%s is not a date of the form YYYY-MM-DDT00:00:00.000" % f
    if f in DECIMALS:
        if v == "":
            return "%s is empty" % f if f in FEES else ""
        return "" if DECIMAL_RE.fullmatch(v) else "%s is not a decimal" % f
    return ""


def _date(v: str) -> Optional[datetime.date]:
    try:
        return datetime.date(int(v[0:4]), int(v[5:7]), int(v[8:10]))
    except ValueError:
        return None
