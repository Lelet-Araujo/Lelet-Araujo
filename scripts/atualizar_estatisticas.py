"""Gera cartões SVG a partir de dados públicos do GitHub."""
from collections import Counter
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
USER = "Lelet-Araujo"
PALETTE = ("#ff9cbd", "#c4a3ff", "#8cdac4", "#f6c681", "#8dbaff")


def api(path):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-statistics",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        try:
            with urlopen(Request("https://api.github.com" + path, headers=headers), timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code < 500 or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def collect():
    profile = api(f"/users/{USER}")
    repos = []
    page = 1
    while True:
        batch = api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r["private"])
        if len(batch) < 100:
            break
        page += 1
    originals = [r for r in repos if not r["fork"]]
    languages = Counter()
    for repo in originals:
        name = quote(repo["name"], safe="")
        languages.update(api(f"/repos/{USER}/{name}/languages"))
    return {
        "repos": len(repos),
        "stars": sum(r["stargazers_count"] for r in originals),
        "followers": profile["followers"],
        "languages": languages,
    }


def card(title, content):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 240" role="img">
  <title>{escape(title)}</title>
  <rect x="1" y="1" width="498" height="238" rx="16" fill="#241a35" stroke="#795c87"/>
  <g font-family="Segoe UI, Arial, sans-serif">
    <text x="24" y="37" font-size="22" font-weight="700" fill="#ff9cbd">{escape(title)}</text>
    {content}
  </g>
</svg>
"""


def render(stats):
    rows = []
    for i, (label, value) in enumerate((
        ("Repositórios públicos", stats["repos"]),
        ("Estrelas em projetos próprios", stats["stars"]),
        ("Seguidores", stats["followers"]),
    )):
        y = 83 + 53 * i
        rows.append(f'<text x="24" y="{y}" font-size="17" fill="#e7c9eb">{label}</text>'
                    f'<text x="475" y="{y}" text-anchor="end" font-size="22" font-weight="700" fill="{PALETTE[i]}">{value}</text>')
    total = sum(stats["languages"].values())
    langs = []
    for i, (name, size) in enumerate(stats["languages"].most_common(5)):
        percent = 100 * size / total if total else 0
        y = 65 + i * 34
        color = PALETTE[i]
        langs.append(f'<text x="24" y="{y}" font-size="15" fill="#e7c9eb">{escape(name)}</text>'
                     f'<text x="475" y="{y}" text-anchor="end" font-size="15" fill="{color}">{percent:.1f}%</text>'
                     f'<rect x="24" y="{y+5}" width="451" height="4" rx="2" fill="#493452"/>'
                     f'<rect x="24" y="{y+5}" width="{451*percent/100:.1f}" height="4" rx="2" fill="{color}"/>')
    if not langs:
        langs.append('<text x="24" y="85" font-size="16" fill="#e7c9eb">Sem dados públicos de linguagem</text>')
    return {
        "github-stats.svg": card("GitHub em números", "\n    ".join(rows)),
        "top-languages.svg": card("Linguagens · código público", "\n    ".join(langs)),
    }


def main():
    # Só grava depois de todas as consultas terminarem.
    images = render(collect())
    folder = ROOT / "assets"
    folder.mkdir(exist_ok=True)
    for name, svg in images.items():
        path = folder / name
        temp = path.with_suffix(".tmp")
        temp.write_text(svg, encoding="utf-8", newline="\n")
        temp.replace(path)
    print("Cartões de estatísticas atualizados.")


if __name__ == "__main__":
    main()
