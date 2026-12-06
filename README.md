# chicago-permit-check

Offline checker for saved City of Chicago "Building Permits" tables (dataset `ydr8-5enu`) verifying row layout, processing time arithmetic, fee subtotals, and Chicago location bounds.

[![Checks](https://github.com/bde-labs/chicago-permit-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/chicago-permit-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx`, install with `pipx`, or run the module from a clone (Python 3.9+, standard library only; reads only the file you name, writes nothing, and never uses the network):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/chicago-permit-check chicago-permit-check path/to/permits.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/chicago-permit-check
chicago-permit-check [--json] FILE.csv|FILE.json

# Or clone and run on the bundled synthetic sample
git clone https://github.com/bde-labs/chicago-permit-check.git && cd chicago-permit-check
python3 -B -m chicago_permit_check samples/valid.csv
bash check
```

Example output on `samples/valid.csv`:

```text
samples/valid.csv - layout info: 2 rows, 0 with an empty application_start_date
samples/valid.csv - latlon-missing info: 0 rows have xcoordinate and ycoordinate but no latitude or longitude
samples/valid.csv - cost info: reported_cost is empty on 0 rows, 0 on 0 and negative on 0
result errors=0 warnings=0 infos=3
counts cost=1 latlon-missing=1 layout=1
not checked: contact, address, description, condition and PIN columns, permit types and statuses, fee schedules, whether any permit or project is sound
```

## Scope and disclaimer

This is an engineering demo. It checks that a saved table is intact and that its arithmetic agrees with the column definitions. It does not judge whether any permit, project, property or builder is sound. The City of Chicago's data are the authority, the table is the city's, and it may change at any time.

### Data disclaimer

This site provides applications using data that has been modified for use from its original source, www.cityofchicago.org, the official website of the City of Chicago. The City of Chicago makes no claims as to the content, accuracy, timeliness, or completeness of any of the data provided at this site. The data provided at this site is subject to change at any time. It is understood that the data provided at this site is being used at one's own risk.

## Input

A `.csv` file in the form the portal's API writes (`.../resource/ydr8-5enu.csv`: one header row of lowercase field names such as `permit_`; blank lines are skipped; when you join several API pages, keep only the first page's header), or a `.json` file holding the API's JSON array of row objects (a field with no value is left out of an object). The tool reads 35 fields and ignores every other column. It never reads or prints the contact, address, description, condition or PIN columns.

## CLI usage and output

```sh
chicago-permit-check [--json] FILE.csv|FILE.json
python3 -B -m chicago_permit_check [--json] FILE.csv|FILE.json
```

Each finding is one line: `<file> <permit> <check> <severity>: <message>`. The permit is the `permit_` value, `row<N>` when that value is not 1 to 20 letters and digits, or `-` for a line about the whole file. After the findings come a `result` line, a `counts` line and a `not checked:` line. `--json` prints one JSON object instead.

Exit codes: `0` when there is no error, `1` when there is at least one error, `2` for a usage problem or a file that cannot be read as a permit table.

## What it checks

- `layout` (error): `id` and `permit_` are 1 to 20 letters and digits and never repeat; dates are empty or `YYYY-MM-DDT00:00:00.000`; number fields are empty or plain decimals; the 16 fee fields are never empty. A final `info` line gives the row count and how many rows have no application start date.
- `processing-time` (error): `processing_time` equals `issue_date` minus `application_start_date` in days, and is empty when either date is empty. `issue-before-start` (warning) when the issue date is earlier than the start date. `slow` (info) when the gap is more than 3,650 days.
- `fee-sum` (error): the three paid, unpaid and waived subtotals, the three building, zoning and other subtotals, and `total_fee` each equal the sum of their three parts, exactly. `negative-fee` (warning) for a negative fee part.
- `community-area` and `ward` (warnings) for a value that is not a whole number from 1 to 77 or 1 to 50; `coordinates` (warning) for a latitude and longitude outside the box 41.6 to 42.1 north and -88.0 to -87.5 east, or only one of the two (the message never repeats the values). Two `info` lines count the rows with map coordinates but no latitude or longitude (`latlon-missing`) and the empty, zero and negative `reported_cost` values (`cost`).

## Not checked

Contact, address, description, condition and PIN columns, permit types and statuses, fee schedules, and whether any permit or project is sound.

## Tests

`bash check` runs the unit tests offline. Every permit in the tests and `samples/` is made up; no City of Chicago row is included.

## Contributing

Bug reports and feature requests are welcome in [Issues](https://github.com/bde-labs/chicago-permit-check/issues). Questions and usage ideas belong in [Discussions](https://github.com/bde-labs/chicago-permit-check/discussions).
