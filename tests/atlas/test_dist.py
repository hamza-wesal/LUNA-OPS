"""The built UI is committed: everything index.html asks for must exist and not be git-ignored."""
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_built_assets_exist_and_are_not_ignored():
    dist = ROOT / "frontend" / "dist"
    wanted = re.findall(r'(?:src|href)="/(assets/[^"]+)"', (dist / "index.html").read_text())
    assert wanted
    files = [dist / w for w in wanted] + list((dist / "assets").iterdir())
    assert all(f.is_file() for f in files)
    if shutil.which("git") and (ROOT / ".git").exists():
        r = subprocess.run(["git", "check-ignore", *map(str, files)], cwd=ROOT, capture_output=True, text=True)
        assert r.stdout == ""
