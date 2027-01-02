"""Run every check of the program and the page: uv run scripts/check.py

Prints PASS or FAIL for each, the output of what failed, and exits with 1 if anything failed.
"""

import filecmp
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "page"
# They need Windows' own shortcuts and its emoji font.
WINDOWS_ONLY = {"test_shortcuts.py", "test_style.py"} if sys.platform != "win32" else set()


def run(command: list[str], folder: Path = ROOT, port: int = 47810) -> tuple[bool, str]:
    program = shutil.which(command[0])  # On Windows, pnpm is a .cmd file.
    if not program:
        return False, f"{command[0]} is not installed."
    env = os.environ | {"CUEFOLLOW_TEST": str(port), "PYTHONUTF8": "1"}
    try:
        done = subprocess.run(
            [program, *command[1:]],
            cwd=folder,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        return False, f"Stopped after {e.timeout:.0f} seconds."
    return done.returncode == 0, done.stdout


def fresh_page() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as folder:
        good, said = run(["pnpm", "exec", "vite", "build", "--outDir", folder], PAGE)
        if not good:
            return False, said
        if filecmp.cmp(Path(folder) / "page.html", ROOT / "src/cuefollow/page.html", shallow=False):
            return True, ""
    return False, "src/cuefollow/page.html is not a build of page/. Run `pnpm build` in page/ and commit it."


def main() -> int:
    tests = [t for t in sorted((ROOT / "tests").glob("test_*.py")) if t.name not in WINDOWS_ONLY]
    installed = run(["pnpm", "install", "--frozen-lockfile"], PAGE)
    checks = {
        "ruff format": lambda: run(["ruff", "format", "--check", "."]),
        "ruff check": lambda: run(["ruff", "check", "."]),
        "ty check": lambda: run(["ty", "check"]),
        "page: install": lambda: installed,
        "page: pnpm check": lambda: run(["pnpm", "check"], PAGE),
        "page: page.html is fresh": fresh_page,
    } | {  # Each test has a port of its own, so that two can run at once.
        f"tests/{t.name}": lambda t=t, n=n: run([sys.executable, str(t)], port=47811 + n)
        for n, t in enumerate(tests)
    }
    failed = []
    with ThreadPoolExecutor(2) as pool:
        for name, (good, said) in zip(checks, pool.map(lambda check: check(), checks.values()), strict=True):
            print("PASS" if good else "FAIL", name, flush=True)
            if not good:
                failed.append(name)
                # As bytes: a Windows console or pipe cannot always encode the tools' signs.
                sys.stdout.buffer.write(said.rstrip().encode() + b"\n")
                sys.stdout.flush()
    for name in sorted(WINDOWS_ONLY):
        print(f"NOT RUN tests/{name}: only Windows can run it")
    print(
        f"\n{len(failed)} of {len(checks)} checks failed: {', '.join(failed)}" if failed else "\nAll passed."
    )
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
