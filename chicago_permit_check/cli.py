"""Command line: parse arguments, read the file, run the checks, print."""
import io
import json
import sys
from typing import IO, Callable, Iterator, List, Tuple, Union

from .model import Report
from .reader import InputError, Row, read_csv, read_json
from .rows import Checker

USAGE = "usage: python3 -B -m chicago_permit_check [--json] FILE.csv|FILE.json"
FOOTER = ("not checked: contact, address, description, condition and PIN columns, permit types and statuses, "
          "fee schedules, whether any permit or project is sound")


def show(text: str) -> str:
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def parse_args(argv: List[str]) -> Union[str, Tuple[bool, str]]:
    as_json = False
    files: List[str] = []
    for arg in argv:
        if arg == "--json":
            if as_json:
                return "--json given twice"
            as_json = True
        elif arg.startswith("-"):
            return 'unexpected option "%s"' % show(arg)
        else:
            files.append(arg)
    if len(files) != 1:
        return "exactly one FILE is required"
    if not files[0].lower().endswith((".csv", ".json")):
        return "FILE must end in .csv or .json"
    return as_json, files[0]


def open_binary(path: str) -> IO[bytes]:
    try:
        return open(path, "rb")
    except OSError:
        raise InputError("cannot read the file")


def run(path: str, opener: Callable[[str], IO[bytes]]) -> Report:
    report = Report()
    checker = Checker(report)
    with io.TextIOWrapper(opener(path), encoding="utf-8-sig", newline="") as handle:
        rows: Iterator[Row] = read_json(handle) if path.lower().endswith(".json") else read_csv(handle)
        try:
            for number, values, problem in rows:
                checker.check_row(number, values, problem)
        except OSError:
            raise InputError("cannot read the file")
    checker.finish()
    return report


def main(argv: List[str], stdout: IO[str], stderr: IO[str],
         opener: Callable[[str], IO[bytes]] = open_binary) -> int:
    parsed = parse_args(argv)
    if isinstance(parsed, str):
        stderr.write("error: %s\n%s\n" % (parsed, USAGE))
        return 2
    as_json, path = parsed
    name = show(path)
    try:
        report = run(path, opener)
    except InputError as exc:
        line = "%s: input error: %s" % (name, exc)
        stderr.write(line + "\n")
        if as_json:
            _dump(stdout, name, line, Report())
        return 2
    if as_json:
        _dump(stdout, name, None, report)
    else:
        for f in report.findings:
            stdout.write("%s %s %s %s: %s\n" % (name, f.permit, f.check_id, f.severity, f.message))
        stdout.write("result errors=%d warnings=%d infos=%d\n"
                     % (report.count("error"), report.count("warning"), report.count("info")))
        stdout.write("counts %s\n" % " ".join("%s=%d" % kv for kv in report.counts().items()))
        stdout.write(FOOTER + "\n")
    return 1 if report.count("error") else 0


def _dump(stdout: IO[str], name: str, input_error: Union[str, None], report: Report) -> None:
    obj = {
        "file": name,
        "input_error": input_error,
        "findings": [{"permit": f.permit, "check": f.check_id, "severity": f.severity, "message": f.message}
                     for f in report.findings],
        "errors": report.count("error"),
        "warnings": report.count("warning"),
        "infos": report.count("info"),
        "counts": report.counts(),
        "not_checked": FOOTER,
    }
    json.dump(obj, stdout, indent=2, sort_keys=True)
    stdout.write("\n")


def main_cli() -> int:
    return main(sys.argv[1:], sys.stdout, sys.stderr)
