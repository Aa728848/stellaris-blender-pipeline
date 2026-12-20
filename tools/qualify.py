#!/usr/bin/env python3
"""Run the controlled Blender qualification checks without touching the user profile.

Creates a temporary module root containing an io_pdx_mesh directory junction, starts
Blender with --factory-startup, configures the addon to use the supplied game root
inside the test, and keeps the full logs in a new temporary directory.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
SUITES = {
    "release": ("check_release_1_0.py", "Regression guards from the 1.0.0 baseline."),
    "animation": ("check_animation.py", "Mesh/skeleton/animation import, retiming, UI loading and locator round trips."),
}


def default_blender() -> str:
    return os.environ.get("IO_PDX_BLENDER", r"D:\Steam\steamapps\common\Blender\blender.exe")


def default_game() -> str:
    return os.environ.get("IO_PDX_TEST_GAME", r"D:\Steam\steamapps\common\Stellaris")


def link_module_root() -> tuple[Path, Path]:
    """Expose this checkout as importable io_pdx_mesh for the legacy test scripts."""
    parent = Path(tempfile.mkdtemp(prefix="io_pdx_qualification_"))
    link = parent / "io_pdx_mesh"
    if os.name == "nt":
        completed = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(REPO)], capture_output=True, text=True)
    else:
        os.symlink(REPO, link, target_is_directory=True)
        completed = subprocess.CompletedProcess([], 0)
    if completed.returncode != 0 or not link.exists():
        raise RuntimeError("could not expose checkout as io_pdx_mesh: " + (completed.stderr or completed.stdout))
    return parent, link


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=default_blender(), help="Blender executable")
    parser.add_argument("--game", default=default_game(), help="Stellaris installation root")
    parser.add_argument("--suites", nargs="+", choices=sorted(SUITES), default=["release", "animation"])
    parser.add_argument("--timeout", type=int, default=180, help="Seconds per suite")
    args = parser.parse_args()
    blender = Path(args.blender)
    game = Path(args.game)
    if not blender.is_file():
        parser.error("Blender executable not found: " + str(blender))
    if not game.is_dir():
        parser.error("Stellaris game root not found: " + str(game))
    log_root, module_link = link_module_root()
    print("Qualification logs: " + str(log_root))
    version = subprocess.run([str(blender), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("Renderer: " + (version.stdout.splitlines()[0] if version.stdout else "unknown"))
    (log_root / "blender-version.txt").write_text(version.stdout, encoding="utf-8")
    env = os.environ.copy()
    env["IO_PDX_TEST_GAME"] = str(game)
    all_passed = True
    for suite in args.suites:
        filename, purpose = SUITES[suite]
        script = module_link / 'test' / filename
        print("\n== " + suite + ": " + purpose)
        try:
            completed = subprocess.run([str(blender), "--background", "--factory-startup", "--python", str(script)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=args.timeout)
        except subprocess.TimeoutExpired as exc:
            output = exc.output if isinstance(exc.output, str) else (exc.output or b"").decode("utf-8", "replace")
            (log_root / (suite + ".log")).write_text(output, encoding="utf-8")
            print("TIMEOUT after " + str(args.timeout) + "s")
            all_passed = False
            continue
        (log_root / (suite + ".log")).write_text(completed.stdout or "", encoding="utf-8")
        matches = re.findall(r"(\d+) passed / (\d+) failed", completed.stdout or "")
        if matches:
            passed, failed = map(int, matches[-1])
            print("Result: {0} passed / {1} failed (exit {2})".format(passed, failed, completed.returncode))
            all_passed = all_passed and completed.returncode == 0 and failed == 0 and passed > 0
        else:
            print("Result: no summary parsed (exit " + str(completed.returncode) + "); see log")
            all_passed = False
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())