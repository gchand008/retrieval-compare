"""Exercise the published fixture's CI threshold exit codes."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for options, expected in [
    (["--max-drop", "0.1"], 0),
    (["--max-drop", "0.1", "--max-query-drop", "0.2"], 1),
    (["--max-drop", "-1"], 2),
]:
    result = subprocess.run(
        [sys.executable, str(root / "retrieval_compare.py"), str(root / "example.json"), "--k", "2", *options],
        capture_output=True, text=True,
    )
    assert result.returncode == expected, (options, result.returncode, result.stderr)
    print(f"{' '.join(options)}: exit {result.returncode}")
