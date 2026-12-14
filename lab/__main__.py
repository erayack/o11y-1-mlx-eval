"""Regenerate the selected executable PromQL datasets."""

import argparse
from . import Worker, queries, repairs, write

builders = {"queries": queries, "repairs": repairs}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("datasets", nargs="*", metavar="queries|repairs")
names = parser.parse_args().datasets or list(builders)
if not set(names) <= builders.keys():
    parser.error("expected queries or repairs")
engine = Worker()
try:
    for name in names:
        write(name, builders[name](engine))
finally:
    engine.close()
