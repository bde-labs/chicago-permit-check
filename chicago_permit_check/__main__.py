"""Run the checker: python3 -B -m chicago_permit_check [--json] FILE."""
import sys

from .cli import main_cli

sys.exit(main_cli())
