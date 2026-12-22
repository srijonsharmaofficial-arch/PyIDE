"""Copy pyide.py to a build location with the release version and GitHub repository filled in.

usage: python stamp.py SRC DST VERSION [REPO]
REPO can be owner/name or any github.com URL (https or ssh). Empty keeps the value already in the file.
"""
import re
import sys


def repo_name(s):
    s = (s or "").strip()
    s = re.sub(r"^.*github\.com[:/]", "", s)
    s = re.sub(r"\.git$", "", s).strip("/")
    return s if re.fullmatch(r"[\w.-]+/[\w.-]+", s) else ""


def stamp(text, version, repo):
    text, n = re.subn(r'^APP_VERSION = "[^"]*"', lambda m: f'APP_VERSION = "{version}"', text, flags=re.M)
    assert n == 1, "APP_VERSION line not found"
    if repo:
        text, n = re.subn(r'^GITHUB_REPO = "[^"]*"', lambda m: f'GITHUB_REPO = "{repo}"', text, flags=re.M)
        assert n == 1, "GITHUB_REPO line not found"
    return text


if __name__ == "__main__":
    src, dst, version = sys.argv[1:4]
    repo = repo_name(sys.argv[4]) if len(sys.argv) > 4 else ""
    with open(src, encoding="utf-8") as f:
        out = stamp(f.read(), version.lstrip("v"), repo)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"stamped version {version.lstrip('v')}, repository {repo or '(unchanged)'}")
