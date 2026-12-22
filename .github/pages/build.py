#!/usr/bin/env python3
"""samiblog.cloud/lectern/ 내려받기 페이지를 만든다.

.github/workflows/pages.yml 이 부른다: python3 build.py <작업 폴더> <출력 폴더>
작업 폴더에는 release.json(최신 릴리스), releases.json(최근 릴리스 목록),
notes.html(릴리스 노트를 GitHub Markdown API 로 그린 것)이 있고,
출력 폴더의 download/ 에는 설치 파일이 이미 내려받아져 있다.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from string import Template

KST = timezone(timedelta(hours=9))
SITE = "https://samiblog.cloud/lectern"
LATEST_NAME = "Lectern-setup.exe"
STUDIO_PREFIX = "Lectern-Studio-"   # 한 릴리스에 두 판이 있다 (D256)
STUDIO_LATEST = "Lectern-Studio-setup.exe"

# 페이지에 싣는 그림: (저장소 안의 원본, 사이트의 img/ 아래 이름).
# 원본을 더하거나 바꾸면 pages.yml 의 sparse-checkout 목록도 같이 고친다.
IMAGES = [
    ("docs/images/talk.gif", "talk.gif"),
    ("docs/images/doc.png", "doc.png"),
    ("docs/images/parts.png", "parts.png"),
    ("samples/guide/images/research-mindmap.png", "research-map.png"),
    ("samples/guide/images/export-window-html.png", "export.png"),
]


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def kst(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST)


def clean_notes(notes):
    # GitHub 이 제목 옆에 붙이는 고리 아이콘(링크)을 빼고, 제목을 한 단계씩 낮춘다
    # (페이지의 '이 판에서 바뀐 것' 이 h2 라서 노트의 ## 는 h3 로).
    notes = re.sub(r'<a [^>]*class="anchor"[^>]*>.*?</a>', "", notes, flags=re.S)
    return re.sub(r"<(/?)h([1-5])\b", lambda m: f"<{m[1]}h{int(m[2]) + 1}", notes)


def setup_file(rel, out, studio=False):
    """릴리스의 설치 파일 하나 — {name, size, sha256}. Studio 가 없는 릴리스면 None"""
    names = [a["name"] for a in rel["assets"] if a["name"].endswith("-setup.exe")]
    name = next((n for n in names if n.startswith(STUDIO_PREFIX) == studio), None)
    if name is None:
        return None
    exe = os.path.join(out, "download", name)
    with open(exe, "rb") as f:
        sha256 = hashlib.sha256(f.read()).hexdigest()
    return {"name": name, "size": os.path.getsize(exe), "sha256": sha256}


def studio_card(studio, version):
    if studio is None:
        return ""
    return (
        '<section class="studio-card" id="studio" aria-labelledby="studio-title">\n'
        f'  <h2 id="studio-title">통계 분석까지 하신다면 — Lectern Studio {html.escape(version)}</h2>\n'
        "  <p>Lectern 전부에 <b>분석 공간</b>을 더한 판입니다. 작업 파일의 시리즈·식·모형을 왼쪽에 두고, 창을 열어 추정하고 풀고, "
        "한 일은 명령 한 줄로 남깁니다. 결과의 표와 차트는 그대로 보고서로 옮기고, 자료가 바뀌어 보고서의 값이 낡으면 알려 드립니다. "
        "계산 프로그램 <a href=\"/equion/\">Equion</a> 이 함께 들어 있어 따로 설치할 것이 없습니다.</p>\n"
        f'  <p><a class="btn-second" href="download/{html.escape(studio["name"])}">Lectern Studio 내려받기 <small>{studio["size"] / 1048576:.0f} MB</small></a></p>\n'
        '  <p class="fine">Lectern 과 같은 자리에 설치되어 바꿔 끼웁니다 — 설정과 열어 둔 프로젝트가 그대로 이어지고, Lectern 설치 파일을 돌리면 되돌아옵니다. '
        "0.137 까지의 Equion 탭을 쓰셨다면 이 판을 받으세요.<br>\n"
        f'  늘 최신 판을 받는 주소: <a href="download/{STUDIO_LATEST}">{SITE}/download/{STUDIO_LATEST}</a><br>\n'
        f'  SHA-256: <code>{studio["sha256"]}</code></p>\n'
        "</section>"
    )


def main(work, out):
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(os.path.dirname(here))

    rel = read_json(os.path.join(work, "release.json"))
    releases = read_json(os.path.join(work, "releases.json"))
    with open(os.path.join(work, "notes.html"), encoding="utf-8") as f:
        notes = clean_notes(f.read())

    asset = setup_file(rel, out)
    if asset is None:
        sys.exit("릴리스에 Lectern 설치 파일이 없습니다")
    studio = setup_file(rel, out, studio=True)
    sha256, size = asset["sha256"], asset["size"]

    tag = rel["tagName"]
    version = tag.lstrip("v")
    published = kst(rel["publishedAt"])
    title = rel.get("name") or f"Lectern {version}"
    summary = title.split("—", 1)[1].strip() if "—" in title else ""

    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    for src, name in IMAGES:
        path = os.path.join(repo_root, *src.split("/"))
        if not os.path.exists(path):
            sys.exit(f"그림이 없습니다: {src} — pages.yml 의 sparse-checkout 목록을 보세요")
        shutil.copyfile(path, os.path.join(out, "img", name))

    items = []
    for r in releases:
        if r.get("isDraft") or r.get("isPrerelease") or r["tagName"] == tag:
            continue
        name = r.get("name") or r["tagName"]
        name = name.split("—", 1)[1].strip() if "—" in name else ""
        items.append(
            "<li>"
            f'<span class="hist-ver">{html.escape(r["tagName"])}</span>'
            f'<span class="hist-title">{html.escape(name)}</span>'
            f'<time datetime="{html.escape(r["publishedAt"])}">{kst(r["publishedAt"]):%Y-%m-%d}</time>'
            "</li>"
        )
        if len(items) == 10:
            break
    history_html = ""
    if items:
        history_html = (
            '<h2 class="section-title">지난 판</h2>\n'
            '<p class="release-title">내려받기는 최신 판만 둡니다. 지난 판의 설치 파일과 노트는 '
            '<a href="https://github.com/samiblog/lectern/releases">GitHub 릴리스</a>에 있습니다.</p>\n'
            '<ul class="history">' + "".join(items) + "</ul>"
        )

    with open(os.path.join(here, "index.html"), encoding="utf-8") as f:
        page = Template(f.read()).substitute(
            version=html.escape(version),
            published=f"{published:%Y-%m-%d}",
            summary_html=f'<p class="what">{html.escape(summary)}</p>' if summary else "",
            file=html.escape(asset["name"]),
            latest_name=LATEST_NAME,
            site=SITE,
            size_mb=f"{size / 1048576:.1f}",
            sha256=sha256,
            studio_html=studio_card(studio, version),
            title=html.escape(title),
            notes_html=notes,
            history_html=history_html,
            year=datetime.now(KST).year,
        )
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)

    latest = {
        "version": version,
        "tag": tag,
        "name": title,
        "published_at": rel["publishedAt"],
        "file": asset["name"],
        "url": f"{SITE}/download/{asset['name']}",
        "latest_url": f"{SITE}/download/{LATEST_NAME}",
        "size": size,
        "sha256": sha256,
    }
    if studio:
        latest["studio"] = {"file": studio["name"], "url": f"{SITE}/download/{studio['name']}", "latest_url": f"{SITE}/download/{STUDIO_LATEST}",
                            "size": studio["size"], "sha256": studio["sha256"]}
    with open(os.path.join(out, "latest.json"), "w", encoding="utf-8") as f:
        json.dump(latest, f, ensure_ascii=False, indent=2)
    print(json.dumps(latest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
