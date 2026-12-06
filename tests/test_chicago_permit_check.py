"""Offline tests. Every permit here is made up; no real City of Chicago row is used."""
import io
import json
import unittest
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from chicago_permit_check.cli import FOOTER, USAGE, main
from chicago_permit_check.fields import FIELDS

# Six invented permits. Fees and dates are fictional and consistent.
BASE: List[Dict[str, str]] = []
for _n, (_start, _issue, _days, _bp, _zp, _cost) in enumerate([
        ("2021-03-01", "2021-03-11", "10", "100", "25", "5000"),
        ("2021-04-01", "2021-04-01", "0", "50", "0", "0"),
        ("2021-05-03", "2021-06-02", "30", "312.5", "75", "120000"),
        ("2021-06-01", "2021-08-30", "90", "40", "0", ""),
        ("2021-07-15", "2021-07-20", "5", "0.01", "0", "10"),
        ("2021-08-02", "2021-09-01", "30", "900", "150", "250000"),
], start=1):
    _paid = str(Decimal(_bp) + Decimal(_zp))
    BASE.append({
        "id": str(9000 + _n), "permit_": "TEST%04d" % _n, "permit_status": "COMPLETE",
        "permit_milestone": "COMPLETE", "permit_type": "PERMIT - TEST", "review_type": "TEST REVIEW",
        "application_start_date": _start + "T00:00:00.000", "issue_date": _issue + "T00:00:00.000",
        "processing_time": _days, "work_type": "", "residential_unit_change": "",
        "building_fee_paid": _bp, "zoning_fee_paid": _zp, "other_fee_paid": "0", "subtotal_paid": _paid,
        "building_fee_unpaid": "0", "zoning_fee_unpaid": "0", "other_fee_unpaid": "0", "subtotal_unpaid": "0",
        "building_fee_waived": "0", "zoning_fee_waived": "0", "other_fee_waived": "0", "subtotal_waived": "0",
        "building_fee_subtotal": _bp, "zoning_fee_subtotal": _zp, "other_fee_subtotal": "0", "total_fee": _paid,
        "reported_cost": _cost, "community_area": str(_n * 10), "census_tract": "100100", "ward": str(_n * 7),
        "xcoordinate": "1170000.5", "ycoordinate": "1900000.25", "latitude": "41.88", "longitude": "-87.63",
    })


def rows(changes: Optional[Dict[int, Dict[str, str]]] = None) -> List[Dict[str, str]]:
    out = [dict(r) for r in BASE]
    for i, change in (changes or {}).items():
        out[i - 1].update(change)
    return out


def to_csv(table: List[Dict[str, str]], header: Optional[List[str]] = None) -> bytes:
    names = header if header is not None else list(FIELDS)
    lines = [",".join(names)]
    for r in table:
        lines.append(",".join('"%s"' % r.get(n, "") if r.get(n, "") != "" else "" for n in names))
    return ("\n".join(lines) + "\n").encode("utf-8")


def run(data: bytes, name: str = "t.csv", extra: Optional[List[str]] = None) -> Tuple[int, str, str]:
    def opener(path: str) -> io.BytesIO:
        if path != name:
            raise AssertionError(path)
        return io.BytesIO(data)
    out, err = io.StringIO(), io.StringIO()
    code = main((extra or []) + [name], out, err, opener)
    return code, out.getvalue(), err.getvalue()


def findings(text: str) -> List[str]:
    """Finding lines without the file name and without the three file-level info lines."""
    keep = []
    for line in text.splitlines():
        if line.startswith("t.csv ") or line.startswith("t.json "):
            rest = line.split(" ", 1)[1]
            if not rest.startswith("- "):
                keep.append(rest)
    return keep


INFO_CLEAN = [
    "t.csv - layout info: 6 rows, 0 with an empty application_start_date",
    "t.csv - latlon-missing info: 0 rows have xcoordinate and ycoordinate but no latitude or longitude",
    "t.csv - cost info: reported_cost is empty on 1 rows, 0 on 1 and negative on 0",
]


class RowTests(unittest.TestCase):
    def test_clean_rows_only_info(self) -> None:
        code, out, err = run(to_csv(rows()))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "\n".join(INFO_CLEAN + [
            "result errors=0 warnings=0 infos=3",
            "counts cost=1 latlon-missing=1 layout=1",
            FOOTER]) + "\n")

    def test_processing_time_one_day_off(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"processing_time": "11"}, 2: {"processing_time": ""},
                                        3: {"processing_time": "29"}, 4: {"processing_time": "90.0"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 processing-time error: processing_time is 11 but issue_date - application_start_date = 10 days",
            "TEST0002 processing-time error: processing_time is empty but issue_date - application_start_date = 0 days",
            "TEST0003 processing-time error: processing_time is 29 but issue_date - application_start_date = 30 days",
        ])

    def test_issue_before_start(self) -> None:
        code, out, _ = run(to_csv(rows({3: {"issue_date": "2021-04-28T00:00:00.000", "processing_time": "-5"},
                                        4: {"issue_date": "2021-05-31T00:00:00.000", "processing_time": "-1"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "TEST0003 issue-before-start warning: issue_date is 5 days before application_start_date",
            "TEST0004 issue-before-start warning: issue_date is 1 days before application_start_date",
        ])

    def test_slow_is_info(self) -> None:
        code, out, _ = run(to_csv(rows({4: {"issue_date": "2031-06-01T00:00:00.000", "processing_time": "3652"},
                                        5: {"issue_date": "2031-07-13T00:00:00.000", "processing_time": "3650"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "TEST0004 slow info: 3652 days from application_start_date to issue_date (more than 3650)"])

    def test_empty_start_date(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"application_start_date": "", "processing_time": ""},
                                        2: {"application_start_date": "", "processing_time": "0"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0002 processing-time error: processing_time is 0 but application_start_date is empty"])
        self.assertIn("t.csv - layout info: 6 rows, 2 with an empty application_start_date\n", out)

    def test_date_checks_without_processing_time(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"issue_date": "2021-02-27T00:00:00.000", "processing_time": "1e1"},
                                        2: {"issue_date": "", "processing_time": "0"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 layout error: processing_time is not a decimal",
            "TEST0001 issue-before-start warning: issue_date is 2 days before application_start_date",
            "TEST0002 processing-time error: processing_time is 0 but issue_date is empty",
        ])

    def test_subtotal_paid_one_cent_high(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"subtotal_paid": "125.01", "total_fee": "125.01"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 fee-sum error: subtotal_paid is 125.01 but building_fee_paid + zoning_fee_paid"
            " + other_fee_paid = 125",
        ])

    def test_total_fee_56_with_zero_subtotals(self) -> None:
        zero = {f: "0" for f in FIELDS[11:26]}
        zero["total_fee"] = "56"
        code, out, _ = run(to_csv(rows({2: zero})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0002 fee-sum error: total_fee is 56 but subtotal_paid + subtotal_unpaid + subtotal_waived = 0"])

    def test_every_sum_named(self) -> None:
        change = {"subtotal_paid": "1", "subtotal_unpaid": "1", "subtotal_waived": "1",
                  "building_fee_subtotal": "1", "zoning_fee_subtotal": "1", "other_fee_subtotal": "1",
                  "total_fee": "2"}
        code, out, _ = run(to_csv(rows({6: change})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0006 fee-sum error: subtotal_paid is 1 but building_fee_paid + zoning_fee_paid + other_fee_paid = 1050",
            "TEST0006 fee-sum error: subtotal_unpaid is 1 but building_fee_unpaid + zoning_fee_unpaid"
            " + other_fee_unpaid = 0",
            "TEST0006 fee-sum error: subtotal_waived is 1 but building_fee_waived + zoning_fee_waived"
            " + other_fee_waived = 0",
            "TEST0006 fee-sum error: building_fee_subtotal is 1 but building_fee_paid + building_fee_unpaid"
            " + building_fee_waived = 900",
            "TEST0006 fee-sum error: zoning_fee_subtotal is 1 but zoning_fee_paid + zoning_fee_unpaid"
            " + zoning_fee_waived = 150",
            "TEST0006 fee-sum error: other_fee_subtotal is 1 but other_fee_paid + other_fee_unpaid"
            " + other_fee_waived = 0",
            "TEST0006 fee-sum error: total_fee is 2 but subtotal_paid + subtotal_unpaid + subtotal_waived = 3",
        ])

    def test_bad_fee_skips_only_its_sums(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"building_fee_paid": "x1", "subtotal_unpaid": "5",
                                            "other_fee_unpaid": "-5"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 layout error: building_fee_paid is not a decimal",
            "TEST0001 fee-sum error: subtotal_unpaid is 5 but building_fee_unpaid + zoning_fee_unpaid"
            " + other_fee_unpaid = -5",
            "TEST0001 fee-sum error: other_fee_subtotal is 0 but other_fee_paid + other_fee_unpaid"
            " + other_fee_waived = -5",
            "TEST0001 fee-sum error: total_fee is 125 but subtotal_paid + subtotal_unpaid + subtotal_waived = 130",
            "TEST0001 negative-fee warning: other_fee_unpaid is -5",
        ])

    def test_negative_building_fee_unpaid(self) -> None:
        change = {"building_fee_unpaid": "-75.23", "subtotal_unpaid": "-75.23",
                  "building_fee_subtotal": "24.77", "total_fee": "49.77"}
        code, out, _ = run(to_csv(rows({1: change})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), ["TEST0001 negative-fee warning: building_fee_unpaid is -75.23"])

    def test_place_warnings(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"community_area": "0"}, 2: {"ward": "51"},
                                        3: {"latitude": "0", "longitude": "0"},
                                        4: {"ward": "7.5", "community_area": "77"},
                                        5: {"latitude": "41.88", "longitude": ""},
                                        6: {"latitude": "41.6", "longitude": "-88.0",
                                            "ward": "7.0", "community_area": "10.00"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "TEST0001 community-area warning: community_area is 0; expected a whole number from 1 to 77",
            "TEST0002 ward warning: ward is 51; expected a whole number from 1 to 50",
            "TEST0003 coordinates warning: latitude or longitude is outside the Chicago box"
            " 41.6 to 42.1, -88.0 to -87.5",
            "TEST0004 ward warning: ward is 7.5; expected a whole number from 1 to 50",
            "TEST0005 coordinates warning: only one of latitude and longitude is present",
        ])
        code2, out2, _ = run(to_csv(rows({
            1: {"ward": "0.0", "community_area": "1.00000000000000000000"},
            2: {"ward": "7.00000000000000000001", "community_area": "-10.0"},
            3: {"ward": "50.00", "community_area": "77.0"},
        })))
        self.assertEqual(code2, 0)
        self.assertEqual(findings(out2), [
            "TEST0001 ward warning: ward is 0.0; expected a whole number from 1 to 50",
            "TEST0002 community-area warning: community_area is -10.0; expected a whole number from 1 to 77",
            "TEST0002 ward warning: ward is 7.00000000000000000001; expected a whole number from 1 to 50",
        ])

    def test_latlon_missing_and_cost_counts(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"latitude": "", "longitude": ""},
                                        2: {"latitude": "", "longitude": "", "xcoordinate": ""},
                                        3: {"reported_cost": "-1"}, 4: {"reported_cost": "0.00"},
                                        5: {"latitude": "", "longitude": "", "ycoordinate": ""},
                                        6: {"latitude": "42.1", "longitude": "-87.5"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [])
        self.assertIn("t.csv - latlon-missing info: 1 rows have xcoordinate and ycoordinate"
                      " but no latitude or longitude\n", out)
        self.assertIn("t.csv - cost info: reported_cost is empty on 0 rows, 0 on 2 and negative on 1\n", out)

    def test_repeated_keys_are_layout(self) -> None:
        code, out, _ = run(to_csv(rows({3: {"permit_": "TEST0001"}, 5: {"id": "9004"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 layout error: permit_ repeats an earlier row",
            "TEST0005 layout error: id repeats an earlier row",
        ])

    def test_bad_values_are_layout(self) -> None:
        code, out, _ = run(to_csv(rows({
            1: {"issue_date": "2021-03-11", "processing_time": "1e1"},
            2: {"application_start_date": "2021-02-30T00:00:00.000", "ward": "\u0661\u0662"},
            3: {"building_fee_paid": "", "latitude": "NaN", "id": "N-1"},
            4: {"permit_": "TEST 4", "reported_cost": " 10", "zoning_fee_waived": "0.5\n"},
            5: {"issue_date": "2021-07-20T00:00:00X000", "other_fee_paid": "+0", "subtotal_unpaid": "0."},
        })))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "TEST0001 layout error: issue_date is not a date of the form YYYY-MM-DDT00:00:00.000",
            "TEST0001 layout error: processing_time is not a decimal",
            "TEST0002 layout error: application_start_date is not a date of the form YYYY-MM-DDT00:00:00.000",
            "TEST0002 layout error: ward is not a decimal",
            "TEST0003 layout error: id is not 1 to 20 letters and digits",
            "TEST0003 layout error: building_fee_paid is empty",
            "TEST0003 layout error: latitude is not a decimal",
            "row4 layout error: permit_ is not 1 to 20 letters and digits",
            "row4 layout error: zoning_fee_waived is not a decimal",
            "row4 layout error: reported_cost is not a decimal",
            "TEST0005 layout error: issue_date is not a date of the form YYYY-MM-DDT00:00:00.000",
            "TEST0005 layout error: other_fee_paid is not a decimal",
            "TEST0005 layout error: subtotal_unpaid is not a decimal",
        ])

    def test_row_length_mismatch(self) -> None:
        data = to_csv(rows()) + b'"9100","TEST0100"\n'
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["row7 layout error: row has 2 fields but the header has 35"])
        self.assertIn("t.csv - layout info: 7 rows, 0 with an empty application_start_date\n", out)


class InputTests(unittest.TestCase):
    def test_missing_field_exit_2(self) -> None:
        header = [f for f in FIELDS if f not in ("ward", "total_fee")]
        code, out, err = run(to_csv(rows(), header))
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "t.csv: input error: the header lacks total_fee, ward\n")

    def test_input_errors(self) -> None:
        good = to_csv(rows())
        cases = [
            (b"", "the file is empty"),
            (good.replace(b"ward,", b"ward,ward,", 1), "the header repeats ward"),
            (good.replace(b"TEST0003", b"TEST\x000003"), "the file contains a NUL character"),
            (good.replace(b"TEST0003", b"TEST\xff0003"), "the file is not UTF-8 text"),
            (good + b'"x\n', "CSV parse error on line 8"),
        ]
        for data, reason in cases:
            with self.subTest(reason=reason):
                code, out, err = run(data)
                self.assertEqual((code, out, err), (2, "", "t.csv: input error: %s\n" % reason))

    def test_bom_and_extra_columns(self) -> None:
        header = list(FIELDS) + ["contact_1_name", "pin_list"]
        table = rows()
        for r in table:
            r["contact_1_name"] = "Jane Example"
            r["pin_list"] = "17-00-000-000-0000"
        code, out, _ = run(b"\xef\xbb\xbf" + to_csv(table, header))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [])

    def test_contact_text_never_printed(self) -> None:
        sentinel = "Zed Q. Nobody 123 Imaginary St"
        header = list(FIELDS) + ["contact_1_name", "work_description", "permit_condition"]
        table = rows({1: {"processing_time": "99"}, 2: {"ward": "0"}, 3: {"total_fee": "1"},
                      4: {"permit_": sentinel}, 5: {"latitude": sentinel}})
        for r in table:
            r["contact_1_name"] = sentinel
            r["work_description"] = sentinel
            r["permit_condition"] = sentinel
        for extra in ([], ["--json"]):
            code, out, err = run(to_csv(table, header), extra=extra)
            self.assertEqual(code, 1)
            for part in ("Zed", "Nobody", "Imaginary"):
                self.assertNotIn(part, out + err)

    def test_json_rows(self) -> None:
        table: List[Dict[str, object]] = [dict(r) for r in rows()]
        for r in table:
            for f in list(r):
                if r[f] == "":
                    del r[f]
        table[0]["ward"] = 41
        table[1]["community_area"] = None
        code, out, _ = run(json.dumps(table).encode("utf-8"), name="t.json")
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["TEST0001 layout error: ward is not a text value"])
        self.assertIn("t.json - cost info: reported_cost is empty on 1 rows, 0 on 1 and negative on 0\n", out)
        long_number = b'[{"id": "1", "permit_": "TEST0001", "ward": ' + b"9" * 5000 + b"}]"
        code, out, _ = run(long_number, name="t.json")
        self.assertEqual(code, 1)
        self.assertIn("TEST0001 layout error: ward is not a text value", findings(out))

    def test_csv_and_json_agree(self) -> None:
        table = rows({1: {"processing_time": "11"}, 2: {"ward": "0", "reported_cost": ""},
                      3: {"total_fee": "1"}, 4: {"latitude": "", "longitude": ""},
                      5: {"building_fee_unpaid": "-1", "building_fee_subtotal": "39",
                          "subtotal_unpaid": "-1", "total_fee": "39.01"},
                      6: {"application_start_date": "", "processing_time": ""}})
        data = to_csv(table)
        lines = data.split(b"\n")
        csv_code, csv_out, _ = run(b"\n".join(lines[:3] + [b""] + lines[3:]) + b"\n")
        objs = [{k: v for k, v in r.items() if v != ""} for r in table]
        json_code, json_out, _ = run(json.dumps(objs).encode("utf-8"), name="t.json")
        self.assertEqual((csv_code, json_code), (1, 1))
        self.assertEqual(csv_out.replace("t.csv ", "t.json "), json_out)
        self.assertEqual(len(findings(csv_out)), 6)
        self.assertIn("t.csv - layout info: 6 rows, 1 with an empty application_start_date\n", csv_out)

    def test_json_input_errors(self) -> None:
        cases = [
            (b"[{", "the file is not valid JSON"),
            (b"[" * 100000, "the file is not valid JSON"),
            (b'{"id": "1"}', "the top level is not a list"),
            (b'[{"id": "1"}, 3]', "item 2 is not an object"),
        ]
        for data, reason in cases:
            with self.subTest(reason=reason):
                code, out, err = run(data, name="t.json")
                self.assertEqual((code, out, err), (2, "", "t.json: input error: %s\n" % reason))


class CliTests(unittest.TestCase):
    def test_usage_errors(self) -> None:
        cases = [
            ([], "exactly one FILE is required"),
            (["a.csv", "b.csv"], "exactly one FILE is required"),
            (["--json", "--json", "a.csv"], "--json given twice"),
            (["-x", "a.csv"], 'unexpected option "-x"'),
            (["a.txt"], "FILE must end in .csv or .json"),
        ]
        for argv, problem in cases:
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(main(argv, out, err), 2)
                self.assertEqual((out.getvalue(), err.getvalue()), ("", "error: %s\n%s\n" % (problem, USAGE)))

    def test_unreadable_file(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        code = main(["no-such-dir/none.csv"], out, err)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertEqual(err.getvalue(), "no-such-dir/none.csv: input error: cannot read the file\n")

    def test_json_output(self) -> None:
        code, out, err = run(to_csv(rows({1: {"total_fee": "126"}})), extra=["--json"])
        self.assertEqual((code, err), (1, ""))
        obj = json.loads(out)
        self.assertEqual(sorted(obj), ["counts", "errors", "file", "findings", "infos", "input_error",
                                       "not_checked", "warnings"])
        self.assertEqual(obj["findings"][0], {
            "permit": "TEST0001", "check": "fee-sum", "severity": "error",
            "message": "total_fee is 126 but subtotal_paid + subtotal_unpaid + subtotal_waived = 125"})
        self.assertEqual((obj["file"], obj["input_error"], obj["errors"], obj["warnings"], obj["infos"]),
                         ("t.csv", None, 1, 0, 3))
        self.assertEqual(obj["counts"], {"cost": 1, "fee-sum": 1, "latlon-missing": 1, "layout": 1})
        self.assertEqual(obj["not_checked"], FOOTER)
        code, out, err = run(b"", extra=["--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["input_error"], "t.csv: input error: the file is empty")
        self.assertEqual(json.loads(out)["findings"], [])


if __name__ == "__main__":
    unittest.main()
