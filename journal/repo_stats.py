"""Repository and pull request metrics of the grid (docs/metriques.md, part II), measured automatically.

Usage, from the repository root:
    python journal/repo_stats.py                 # repository + pull requests, summary on screen
    python journal/repo_stats.py --no-github     # repository only (no network)
    python journal/repo_stats.py -o stats.json   # also write everything as JSON

Repository (tracked files at HEAD): source files and lines per module, unit and integration tests,
orphan Python modules, tree depth.
Pull requests (GitHub API, public repository): merged and rejected PRs per ISO week (no sprint
dates yet), size (lines added + deleted), first-submission acceptance (merged with no commit pushed
after the PR was opened). Without a token the API allows 60 requests an hour: set GITHUB_TOKEN to
measure every PR (the CI does); otherwise per-PR details stop when the limit is reached.
"""
import argparse
import ast
import json
import os
import re
import statistics
import subprocess
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
REPO = "dang2b/M2-Academic-Agentic-EDT-SAE"
SOURCE = re.compile(r"\.(py|ts|tsx|js|jsx|sql|css|html|ya?ml)$|Dockerfile$")
# Fixtures that need the database or the API: tests using them are integration tests
INTEGRATION_FIXTURES = {"client", "session", "engine", "alembic_cfg"}
# Python modules run directly rather than imported: never orphans
# (package __init__ files load with any module of their package)
ENTRY_POINTS = re.compile(r"^(main|seed|config|db)\.py$|^scheduling/(benchmark|render)\.py$|^migrations/|^tests/|__init__\.py$")


def tracked_files() -> list[str]:
    return subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()


def module_of(path: str) -> str:
    """backend/scheduling/algorithms/x.py -> backend/scheduling; top-level files -> their directory."""
    parts = path.split("/")
    return "/".join(parts[:2]) if parts[0] == "backend" and len(parts) > 2 else (parts[0] if len(parts) > 1 else ".")


def source_stats(files: list[str]) -> dict:
    per_module: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "lines": 0})
    for path in files:
        # docs/ only holds an archived copy of the old SQL schema; instances are data, not code
        if not SOURCE.search(path) or "/instances/" in path or path.startswith("docs/"):
            continue
        lines = sum(1 for line in (ROOT / path).read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip())
        per_module[module_of(path)]["files"] += 1
        per_module[module_of(path)]["lines"] += lines
    return {
        "source_files": sum(m["files"] for m in per_module.values()),
        "source_lines": sum(m["lines"] for m in per_module.values()),
        "per_module": dict(sorted(per_module.items())),
        "tree_depth": max((len(p.split("/")) - 1 for p in files), default=0),
    }


def test_stats(files: list[str]) -> dict:
    counts = Counter()
    for path in files:
        if not re.match(r"backend/tests/test_.*\.py$", path):
            continue
        for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8"))):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                fixtures = {a.arg for a in node.args.args}
                counts["integration" if fixtures & INTEGRATION_FIXTURES else "unit"] += 1
    return {"unit_tests": counts["unit"], "integration_tests": counts["integration"]}


def _imported_modules(tree: ast.AST) -> set[str]:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)  # from package import module
    return names


def orphan_modules(files: list[str]) -> list[str]:
    """Backend Python modules that nothing imports (entry points, migrations and tests excluded)."""
    modules = {p.removeprefix("backend/"): p for p in files if p.startswith("backend/") and p.endswith(".py")}
    imported = set()
    for rel in modules:
        imported |= _imported_modules(ast.parse((BACKEND / rel).read_text(encoding="utf-8")))
    orphans = []
    for rel in modules:
        dotted = rel.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
        if not ENTRY_POINTS.search(rel) and dotted not in imported:
            orphans.append(f"backend/{rel}")
    return sorted(orphans)


def repository_stats() -> dict:
    files = tracked_files()
    return {**source_stats(files), **test_stats(files), "orphan_modules": orphan_modules(files)}


class GitHub:
    """Minimal GitHub REST client; stops cleanly when the rate limit is reached."""

    def __init__(self, token: str | None) -> None:
        self.token = token
        self.limited = False

    def get(self, path: str):
        if self.limited:
            return None
        request = urllib.request.Request(f"https://api.github.com/repos/{REPO}{path}")
        request.add_header("Accept", "application/vnd.github+json")
        if self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code in (403, 429):  # rate limit
                self.limited = True
                return None
            raise


def _all_pulls(api: GitHub) -> list[dict]:
    pulls, page = [], 1
    while (batch := api.get(f"/pulls?state=all&per_page=100&page={page}")):
        pulls += batch
        page += 1
    return pulls


def _details(api: GitHub, pr: dict) -> dict | None:
    """Size and first-submission acceptance of a merged PR, or None once the rate limit is hit."""
    detail, commits = api.get(f"/pulls/{pr['number']}"), api.get(f"/pulls/{pr['number']}/commits?per_page=100")
    if detail is None or commits is None:
        return None
    opened = datetime.fromisoformat(pr["created_at"])
    pushed_later = any(datetime.fromisoformat(c["commit"]["committer"]["date"]) > opened for c in commits)
    return {"size": detail["additions"] + detail["deletions"], "first_submission_accepted": not pushed_later}


def _detail_stats(details: list[dict]) -> dict:
    sizes = [d["size"] for d in details]
    if not details:
        return {"measured_in_detail": 0, "size_median": None, "size_mean": None, "first_submission_acceptance": None}
    return {
        "measured_in_detail": len(details),
        "size_median": statistics.median(sizes),
        "size_mean": round(statistics.mean(sizes), 1),
        "first_submission_acceptance": round(sum(d["first_submission_accepted"] for d in details) / len(details), 3),
    }


def _count_stats(pulls: list[dict], merged: list[dict]) -> dict:
    rejected = sum(1 for p in pulls if p["state"] == "closed" and not p["merged_at"])
    per_week = Counter(datetime.fromisoformat(p["merged_at"]).strftime("%G-W%V") for p in merged)
    return {
        "pull_requests": len(pulls),
        "merged": len(merged),
        "rejected": rejected,
        "open": sum(1 for p in pulls if p["state"] == "open"),
        "rejection_rate": round(rejected / len(pulls), 3) if pulls else None,
        "merged_per_week": dict(sorted(per_week.items())),
    }


def pull_request_stats(token: str | None) -> dict:
    api = GitHub(token)
    pulls = _all_pulls(api)
    merged = [p for p in pulls if p["merged_at"]]
    details = [d for p in merged if (d := _details(api, p)) is not None]
    return {**_count_stats(pulls, merged), **_detail_stats(details), "rate_limited": api.limited}


def print_summary(stats: dict) -> None:
    repo = stats["repository"]
    print(f"Source : {repo['source_files']} fichiers, {repo['source_lines']} lignes (hors lignes vides), "
          f"profondeur {repo['tree_depth']}")  # fmt: skip
    for module, m in repo["per_module"].items():
        print(f"  {module:28} {m['files']:4} fichiers {m['lines']:6} lignes")
    print(f"Tests  : {repo['unit_tests']} unitaires, {repo['integration_tests']} d'intégration")
    print(f"Modules orphelins : {', '.join(repo['orphan_modules']) or 'aucun'}")
    prs = stats.get("pull_requests")
    if prs:
        print(f"PR     : {prs['pull_requests']} dont {prs['merged']} fusionnées, {prs['rejected']} rejetées "
              f"(taux de rejet {prs['rejection_rate']}), {prs['open']} ouvertes")  # fmt: skip
        print(f"  par semaine : {prs['merged_per_week']}")
        print(f"  taille médiane {prs['size_median']} lignes, moyenne {prs['size_mean']} "
              f"({prs['measured_in_detail']} PR mesurées en détail)")  # fmt: skip
        print(f"  première soumission acceptée : {prs['first_submission_acceptance']}")
        if prs["rate_limited"]:
            print("  limite de l'API atteinte : définir GITHUB_TOKEN pour mesurer toutes les PR")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-github", action="store_true", help="repository metrics only, no network")
    parser.add_argument("-o", "--output", type=Path, help="write all metrics as JSON")
    args = parser.parse_args(argv)
    stats = {"measured_at": datetime.now().astimezone().isoformat(timespec="seconds"), "repository": repository_stats()}
    if not args.no_github:
        stats["pull_requests"] = pull_request_stats(os.environ.get("GITHUB_TOKEN"))
    print_summary(stats)
    if args.output:
        args.output.write_text(json.dumps(stats, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
