"""Regenerate every table, figure and number from the committed data snapshot.

    uv run python -I -X utf8 scripts/reproduce_all.py                 # write outputs to outputs/
    uv run python -I -X utf8 scripts/reproduce_all.py --out DIR       # write them somewhere else
    uv run python -I -X utf8 scripts/reproduce_all.py --check         # rebuild in a temp folder and verify

--check compares the SHA-256 of every output with scripts/expected_outputs.sha256, the checksums of the
outputs used in the paper. The snapshot in data/snapshot/ holds the analysis inputs as downloaded (see
data/snapshot/README.md); running the fetch scripts instead downloads fresh data, and vendor revisions
and Santiment's moving free-tier window would then change some numbers.
Takes well under a minute after install, mostly the seeded placebo draws.
"""

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
OUTPUTS = ROOT / "outputs"
EXPECTED = ROOT / "scripts" / "expected_outputs.sha256"
STEPS = ["g5_mvp.py", "g5_robustness.py", "g5c_visibility.py"]  # order matters: later steps read earlier outputs


def run(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for step in STEPS:
        print(f"running {step} ...", flush=True)
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts" / step), str(SNAPSHOT), str(out)],
                       check=True, stdout=subprocess.DEVNULL)
    print("drawing figures ...", flush=True)
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "scripts" / "g5_figures.py"), str(out)],
                   check=True, stdout=subprocess.DEVNULL)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUTPUTS, help="output folder (default: outputs/)")
    ap.add_argument("--check", action="store_true", help="rebuild into a temp folder and verify the checksums")
    args = ap.parse_args()
    if not args.check:
        run(args.out)
        out = args.out.resolve()
        print(f"done: outputs written to {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
        return 0
    expected = {}
    for line in EXPECTED.read_text(encoding="utf8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            expected[name] = digest
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        run(out)
        differ = [n for n, d in expected.items() if not (out / n).exists() or sha256(out / n) != d]
        for n in differ:
            print(f"DIFFERS: {n}")
        print(f"{len(expected) - len(differ)} of {len(expected)} outputs match the recorded checksums")
        return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
