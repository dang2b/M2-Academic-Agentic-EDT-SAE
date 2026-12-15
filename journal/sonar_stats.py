"""Technical debt metrics of the grid (docs/metriques.md, part III), read from SonarQube Cloud.

Usage, from the repository root:
    python journal/sonar_stats.py                                   # summary on screen
    python journal/sonar_stats.py -o rapport/donnees/sonarqube-<date>.json

The project is public, so the SonarQube Cloud web API needs no token. The free plan only exposes
the main branch and pull requests: the main branch gives the project-wide view, the latest pull
request analysis gives the coverage measured by the CI.
"""
import argparse
import json
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

API = "https://sonarcloud.io/api"
PROJECT = "dang2b_M2-Academic-Agentic-EDT-SAE"
METRICS = (
    "sqale_index", "sqale_debt_ratio", "sqale_rating", "reliability_rating", "security_rating",
    "duplicated_lines_density", "cognitive_complexity", "complexity", "comment_lines_density",
    "ncloc", "bugs", "vulnerabilities", "code_smells", "security_hotspots", "coverage",
)  # fmt: skip
RATINGS = {"1.0": "A", "2.0": "B", "3.0": "C", "4.0": "D", "5.0": "E"}


def get(path: str, **params) -> dict:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def measures(**scope) -> dict[str, str]:
    data = get("measures/component", component=PROJECT, metricKeys=",".join(METRICS), **scope)
    return {m["metric"]: m.get("value", "") for m in data["component"]["measures"]}


def latest_pull_request() -> dict | None:
    pulls = get("project_pull_requests/list", project=PROJECT).get("pullRequests", [])
    analysed = [p for p in pulls if p.get("analysisDate")]
    return max(analysed, key=lambda p: p["analysisDate"]) if analysed else None


def open_vulnerabilities() -> list[dict]:
    issues = get("issues/search", componentKeys=PROJECT, types="VULNERABILITY", resolved="false")["issues"]
    return [
        {"severity": i["severity"], "rule": i["rule"], "file": i["component"].split(":", 1)[-1],
         "line": i.get("line"), "message": i["message"]}
        for i in issues
    ]  # fmt: skip


def collect() -> dict:
    branch = get("project_branches/list", project=PROJECT)["branches"]
    main = next(b for b in branch if b.get("isMain"))
    pr = latest_pull_request()
    return {
        "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "main_branch": {"name": main["name"], "analysed_at": main.get("analysisDate"), "measures": measures()},
        "latest_pull_request": pr and {
            "key": pr["key"], "branch": pr["branch"], "analysed_at": pr["analysisDate"],
            "measures": measures(pullRequest=pr["key"]),
        },  # fmt: skip
        "vulnerabilities": open_vulnerabilities(),
    }


def print_summary(stats: dict) -> None:
    main, m = stats["main_branch"], stats["main_branch"]["measures"]
    print(f"Branche principale « {main['name']} », analysée le {main['analysed_at']}")
    print(f"  SQALE index      {m.get('sqale_index')} min   debt ratio {m.get('sqale_debt_ratio')} %   "
          f"note {RATINGS.get(m.get('sqale_rating'), '?')}")  # fmt: skip
    print(f"  fiabilité {RATINGS.get(m.get('reliability_rating'), '?')}   sécurité {RATINGS.get(m.get('security_rating'), '?')}   "
          f"duplication {m.get('duplicated_lines_density')} %")  # fmt: skip
    print(f"  complexité cognitive {m.get('cognitive_complexity')}   cyclomatique {m.get('complexity')}   "
          f"lignes {m.get('ncloc')}   commentaires {m.get('comment_lines_density')} %")  # fmt: skip
    print(f"  couverture {m.get('coverage', 'non mesurée (analyse sans la CI)')}")
    pr = stats["latest_pull_request"]
    if pr:
        print(f"Dernière PR analysée : #{pr['key']} ({pr['branch']}), couverture {pr['measures'].get('coverage', '?')} %")
    for v in stats["vulnerabilities"]:
        print(f"  {v['severity']:9} {v['file']}:{v['line']}  {v['message']}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--output", type=Path, help="write the measures as JSON")
    args = parser.parse_args(argv)
    stats = collect()
    print_summary(stats)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(stats, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
