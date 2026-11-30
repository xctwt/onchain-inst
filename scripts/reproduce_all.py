"""Regenerate every table, figure and number in the paper from the committed data snapshot.

    uv run python -I -X utf8 scripts/reproduce_all.py            # rewrite research/literature-review/generated/
    uv run python -I -X utf8 scripts/reproduce_all.py --check    # rebuild in a temp folder and compare

The snapshot in data/snapshot/ holds the analysis inputs as downloaded for this version of the paper
(see data/snapshot/README.md). Running the fetch scripts instead downloads fresh data; vendor
revisions and Santiment's moving free-tier window would then change some numbers.
Takes well under a minute after install, mostly the seeded placebo draws.
"""

import argparse
import filecmp
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
GENERATED = ROOT / "research" / "literature-review" / "generated"
STEPS = ["g5_mvp.py", "g5_robustness.py", "g5c_visibility.py"]  # order matters: later steps read earlier outputs


def run(out: Path) -> None:
    for step in STEPS:
        print(f"running {step} ...", flush=True)
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts" / step), str(SNAPSHOT), str(out)],
                       check=True, stdout=subprocess.DEVNULL)
    print("drawing figures ...", flush=True)
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts" / "g5_figures.py"), str(out)],
                   check=True, stdout=subprocess.DEVNULL)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="rebuild into a temp folder and compare with generated/")
    args = ap.parse_args()
    if not args.check:
        run(GENERATED)
        print(f"done: outputs written to {GENERATED.relative_to(ROOT)}")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        run(out)
        committed = sorted(p.name for p in GENERATED.iterdir() if p.is_file())
        differ = [n for n in committed if not (out / n).exists() or not filecmp.cmp(GENERATED / n, out / n, shallow=False)]
        for n in differ:
            print(f"DIFFERS: {n}")
        print(f"{len(committed) - len(differ)} of {len(committed)} committed outputs reproduced byte-for-byte")
        return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
