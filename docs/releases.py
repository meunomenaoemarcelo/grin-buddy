"""Refresh release metadata and rebuild both pages with python docs/releases.py."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from grin.i18n import RELEASES


def summaries(release):
    tag = release["tag_name"]
    if tag in RELEASES:
        return RELEASES[tag]
    result = []
    for lang in ("EN", "PT"):
        section = re.search(rf"^## {lang}[ \t]*\n(.*?)(?=^## |\Z)",
                            (release["body"] or "").replace("\r", ""), re.M | re.S)
        lines = [s.strip()[2:] for s in section[1].splitlines()
                 if s.strip().startswith("- ")] if section else []
        if not 2 <= len(lines) <= 4:
            raise ValueError(f"{tag} needs 2–4 bullets under ## {lang}")
        result.append(lines)
    return result


def main():
    raw = subprocess.check_output(["gh", "api", "--paginate", "--slurp",
                                   "repos/{owner}/{repo}/releases"])
    items = []
    for batch in json.loads(raw):
        for r in batch:
            if r["draft"] or r["prerelease"]:
                continue
            tag = r["tag_name"]
            if not re.fullmatch(r"v[0-9]+(?:\.[0-9]+){2}", tag):
                print(f"Skipping unexpected version {tag!r}", file=sys.stderr)
                continue
            try:
                en, pt = summaries(r)
            except ValueError as error:
                print(f"Skipping release: {error}", file=sys.stderr)
                continue
            items.append(dict(tag=tag, title=r["name"] or tag, date=r["published_at"],
                              windows=any(a["name"] == "GRIN-windows.zip" and a["state"] == "uploaded"
                                          for a in r["assets"]), en=en, pt=pt))
    items.sort(key=lambda r: r["date"], reverse=True)
    if not items:
        print("No valid releases. Keeping existing pages.", file=sys.stderr)
        return
    (ROOT / "releases.json").write_text(json.dumps(items, indent=2, ensure_ascii=False)+"\n",
                                        encoding="utf8", newline="\n")
    subprocess.run([sys.executable, ROOT / "make_site.py"], check=True)


if __name__ == "__main__":
    main()
