"""Root reproduction command. Preserve existing Project A live evidence."""

import subprocess, sys, os
from pathlib import Path

os.chdir(Path(__file__).parent)
if not Path("run.py").exists():
    sys.exit(
        "Place these files beside run.py from Project A or use python run_b.py for B only."
    )
for script in ("run.py", "run_b.py"):
    subprocess.run([sys.executable, script], check=True)


def read(name):
    return Path(name).read_text(encoding="utf8")


for name, extra in [
    ("DECISION_MATRIX.md", "DECISION_MATRIX_B.md"),
    ("AI_USAGE.md", "AI_USAGE_B.md"),
]:
    prior = read(name) if Path(name).exists() else "# AI usage\n"
    marker = "<!-- PROJECT B -->"
    Path(name).write_text(
        prior.split(marker)[0].rstrip() + "\n\n" + marker + "\n" + read(extra),
        encoding="utf8",
    )
