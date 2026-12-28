"""Write the gross ("inkl. USt") price bands for VortexUnit (E18).

    cd backend && python -m tools.catalogue.gross_export OUT.json

The bands come from `services.catalogue_export.gross_bands`, a pure function
of the shipped catalogue; see there for what each field means. Prints to
stdout without an argument.
"""
import json
import sys

from services.catalogue_export import gross_bands


def main(argv: list[str]) -> None:
    text = json.dumps(gross_bands(), indent=1, ensure_ascii=False) + "\n"
    if len(argv) > 1:
        with open(argv[1], "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main(sys.argv)
