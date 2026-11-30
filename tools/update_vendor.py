"""web/vendor 의 JS 라이브러리를 npm에서 받아 갱신한다.

인터넷이 되는 PC에서 실행한다 (Node.js / npm 필요).
만들어진 web/vendor 폴더를 그대로 사내 PC 프로젝트에 복사하면 된다.

사용법
    python tools/update_vendor.py            # PACKAGES에 고정된 버전으로 받기
    python tools/update_vendor.py --latest   # 최신 버전으로 받기 (화면 확인 후 PACKAGES 갱신)

받은 버전은 web/vendor/VERSIONS.json 에 기록된다.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / 'web' / 'vendor'
EXTRA_LICENSES = ROOT / 'tools' / 'vendor-licenses'   # 패키지에 라이선스 파일이 없는 것 (@viz-js/viz — 안에 든 Graphviz·Expat 도)

# 검증된 버전 (2026-10 기준). 올릴 때는 docs/TESTING.md 의 화면 점검을 다시 한다.
PACKAGES: dict[str, str] = {
    'markdown-it': '15.0.2',
    'markdown-it-anchor': '10.0.0',
    'markdown-it-footnote': '4.0.0',
    'markdown-it-task-lists': '2.1.1',
    'katex': '0.19.0',
    '@highlightjs/cdn-assets': '11.12.0',
    'mermaid': '12.1.0',
    'dompurify': '3.4.16',
    '@xterm/xterm': '5.5.0',            # 오른쪽 터미널 (D38) — 처음 열 때 terminal.js 가 불러온다
    '@xterm/addon-fit': '0.10.0',
    '@xterm/addon-unicode11': '0.8.0',  # 한글처럼 두 칸을 차지하는 글자의 폭
    'codemirror': '5.65.21',            # 편집 모드 (D54) — 처음 편집할 때 editor.js 가 불러온다. 6 은 묶는 도구가 있어야 해서 5
    # 차트·도해 (D56) — 문서에 그 코드 블록이 있을 때 charts.js 가 불러온다
    'vega': '6.4.0',                    # ```vega
    'vega-lite': '6.5.0',               # ```vega-lite (vega 위에서)
    'echarts': '6.1.0',                 # ```echarts
    '@viz-js/viz': '3.31.0',            # ```dot · ```graphviz — Graphviz 를 WebAssembly 로 (파일 하나에 들어 있다)
    'plotly.js-dist-min': '4.1.2',      # ```plotly — 전체판 (사용자가 고름 — 나눈 판보다 크지만 모든 종류)
    'pdfjs-dist': '6.5.438',            # PDF 보기 (D201) — 처음 PDF 를 열 때 pdfview.js 가 ES 모듈로 불러온다
    # 리서치 지도의 마인드맵 (D225) — 처음 마인드맵을 펼 때 mindmap.js 가 불러온다. markmap-lib(md 를 읽는 쪽)은 넣지 않는다:
    # 플러그인을 인터넷에서 불러오는 길이 있고, 나무는 Lectern 이 지도의 글에서 직접 짓는다
    'd3': '7.9.0',
    'markmap-view': '0.18.12',
}

# npm 에 없는 판 — GitHub 태그에서 받는다: {패키지: (저장소, 태그)}. --latest 여도 이 태그 그대로다.
# impress.js 2.0.0 은 npm 에 올라오지 않았고(npm 최신은 1.1.0) 그 태그의 package.json 도 1.1.0 이라 판은 태그로 적는다.
GIT_PACKAGES: dict[str, tuple[str, str]] = {
    'impress.js': ('impress/impress.js', 'v2.0.0'),   # html 로 전환 (D129) — 앱은 돌리지 않고 결과 파일에 담기만 한다
}

# 편집 모드의 언어 (codemirror/mode/<이름>.js). 편집기가 확장자에 맞는 것과 그것이 쓰는 것만 불러온다 (editor.js 의 MODES)
CODEMIRROR_MODES = ['markdown', 'xml', 'htmlmixed', 'javascript', 'css', 'python', 'yaml', 'toml', 'properties', 'shell',
                    'powershell', 'clike', 'go', 'rust', 'ruby', 'php', 'sql', 'r', 'lua', 'swift', 'perl', 'dart', 'groovy']

# (패키지, 패키지 안 원본 경로, vendor 안 대상 경로). 원본이 폴더면 woff2 글꼴만 복사한다.
FILES: list[tuple[str, str, str]] = [
    ('markdown-it', 'dist/browser/markdown-it.umd.min.js', 'markdown-it/markdown-it.min.js'),
    ('markdown-it-anchor', 'dist/markdownItAnchor.umd.js', 'markdown-it/markdown-it-anchor.min.js'),
    ('markdown-it-footnote', 'dist/markdown-it-footnote.min.js', 'markdown-it/markdown-it-footnote.min.js'),
    ('markdown-it-task-lists', 'dist/markdown-it-task-lists.min.js', 'markdown-it/markdown-it-task-lists.min.js'),
    ('katex', 'dist/katex.min.js', 'katex/katex.min.js'),
    ('katex', 'dist/katex.min.css', 'katex/katex.min.css'),
    ('katex', 'dist/fonts', 'katex/fonts'),
    ('@highlightjs/cdn-assets', 'highlight.min.js', 'highlight/highlight.min.js'),
    ('@highlightjs/cdn-assets', 'languages/powershell.min.js', 'highlight/languages/powershell.min.js'),
    ('@highlightjs/cdn-assets', 'languages/dos.min.js', 'highlight/languages/dos.min.js'),
    ('@highlightjs/cdn-assets', 'languages/dockerfile.min.js', 'highlight/languages/dockerfile.min.js'),
    ('@highlightjs/cdn-assets', 'styles/github.min.css', 'highlight/github.min.css'),
    ('@highlightjs/cdn-assets', 'styles/github-dark.min.css', 'highlight/github-dark.min.css'),
    ('mermaid', 'dist/mermaid.min.js', 'mermaid/mermaid.min.js'),
    ('dompurify', 'dist/purify.min.js', 'dompurify/purify.min.js'),
    ('@xterm/xterm', 'lib/xterm.js', 'xterm/xterm.js'),
    ('@xterm/xterm', 'css/xterm.css', 'xterm/xterm.css'),
    ('@xterm/addon-fit', 'lib/addon-fit.js', 'xterm/addon-fit.js'),
    ('@xterm/addon-unicode11', 'lib/addon-unicode11.js', 'xterm/addon-unicode11.js'),
    ('codemirror', 'lib/codemirror.js', 'codemirror/codemirror.js'),
    ('codemirror', 'lib/codemirror.css', 'codemirror/codemirror.css'),
    ('codemirror', 'addon/dialog/dialog.js', 'codemirror/addon/dialog.js'),
    ('codemirror', 'addon/dialog/dialog.css', 'codemirror/addon/dialog.css'),
    ('codemirror', 'addon/search/searchcursor.js', 'codemirror/addon/searchcursor.js'),
    ('codemirror', 'addon/search/search.js', 'codemirror/addon/search.js'),
    ('codemirror', 'addon/search/jump-to-line.js', 'codemirror/addon/jump-to-line.js'),
    ('codemirror', 'addon/edit/matchbrackets.js', 'codemirror/addon/matchbrackets.js'),
    ('codemirror', 'addon/selection/active-line.js', 'codemirror/addon/active-line.js'),
    ('codemirror', 'addon/mode/simple.js', 'codemirror/addon/simple.js'),   # rust 모드가 쓴다
    ('codemirror', 'keymap/vim.js', 'codemirror/keymap/vim.js'),   # vi 키 (D122) — 설정을 켰을 때만 editor.js 가 불러온다
    *(('codemirror', f'mode/{m}/{m}.js', f'codemirror/mode/{m}.js') for m in CODEMIRROR_MODES),
    ('vega', 'build/vega.min.js', 'vega/vega.min.js'),
    ('vega-lite', 'build/vega-lite.min.js', 'vega/vega-lite.min.js'),
    ('echarts', 'dist/echarts.min.js', 'echarts/echarts.min.js'),
    ('@viz-js/viz', 'dist/viz-global.js', 'viz/viz-global.js'),
    ('plotly.js-dist-min', 'plotly.min.js', 'plotly/plotly.min.js'),
    ('impress.js', 'js/impress.js', 'impress/impress.js'),   # 플러그인이 든 묶음 (impressConsole·navigation·progress 등)
    ('pdfjs-dist', 'build/pdf.min.mjs', 'pdfjs/pdf.min.mjs'),
    ('pdfjs-dist', 'build/pdf.worker.min.mjs', 'pdfjs/pdf.worker.min.mjs'),
    ('pdfjs-dist', 'cmaps', 'pdfjs/cmaps'),                    # 글꼴을 넣지 않은 한·중·일 PDF 의 글자표 (*.bcmap)
    ('pdfjs-dist', 'standard_fonts', 'pdfjs/standard_fonts'),  # Foxit 기본 글꼴만 (*.pfb — GPL 인 Liberation 은 넣지 않는다)
    *(('pdfjs-dist', f'wasm/{w}', f'pdfjs/wasm/{w}') for w in ('openjpeg.wasm', 'jbig2.wasm', 'qcms_bg.wasm')),
    ('d3', 'dist/d3.min.js', 'markmap/d3.min.js'),
    ('markmap-view', 'dist/browser/index.js', 'markmap/markmap-view.js'),   # 전역 markmap — 전역 d3 위에서
]

LICENSE_NAMES = ('LICENSE', 'LICENSE.md', 'LICENSE.txt', 'license', 'UNLICENSE')
NOTICE_NAMES = ('NOTICE', 'NOTICE.md', 'NOTICE.txt')   # Apache-2.0 은 NOTICE 도 함께 배포한다 (echarts)


def npm_install(workdir: Path, specs: list[str]) -> None:
    npm = shutil.which('npm')
    if not npm:
        sys.exit('npm을 찾을 수 없습니다. Node.js를 설치한 PC에서 실행하세요.')
    cmd = [npm, 'install', '--no-audit', '--no-fund', '--ignore-scripts', *specs]
    # Windows의 npm은 npm.cmd 이므로 셸을 거쳐 실행한다
    subprocess.run(cmd, cwd=workdir, check=True, shell=(os.name == 'nt'))


# 폴더를 복사할 때 고르는 파일 (대상 경로의 마지막 이름 → 패턴). 없으면 woff2 글꼴만
DIR_PATTERNS = {'cmaps': '*.bcmap', 'standard_fonts': '*.pfb'}
# 라이선스를 따로 두는 묶음의 파일 (패키지 안 경로 → licenses 의 이름 꼬리)
EXTRA_PACKAGE_LICENSES = {'pdfjs-dist': ['wasm/LICENSE_OPENJPEG', 'wasm/LICENSE_PDFJS_OPENJPEG', 'wasm/LICENSE_JBIG2', 'wasm/LICENSE_PDFJS_JBIG2',
                                         'wasm/LICENSE_QCMS', 'wasm/LICENSE_PDFJS_QCMS', 'standard_fonts/LICENSE_FOXIT']}


def copy_item(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        for font in src.glob(DIR_PATTERNS.get(dest.name, '*.woff2')):
            shutil.copy2(font, dest / font.name)
    else:
        shutil.copy2(src, dest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--latest', action='store_true', help='고정 버전 대신 최신 버전 설치')
    args = parser.parse_args()

    specs = [name if args.latest else f'{name}@{ver}' for name, ver in PACKAGES.items()]
    specs += [f'{name}@github:{repo}#{tag}' for name, (repo, tag) in GIT_PACKAGES.items()]
    with tempfile.TemporaryDirectory(prefix='lectern-vendor-') as tmp:
        work = Path(tmp)
        (work / 'package.json').write_text('{"name":"vendor-fetch","private":true}', encoding='utf-8')
        npm_install(work, specs)
        modules = work / 'node_modules'

        if VENDOR.exists():
            shutil.rmtree(VENDOR)
        VENDOR.mkdir(parents=True)

        for pkg, src_rel, dest_rel in FILES:
            src = modules / pkg / src_rel
            if not src.exists():
                sys.exit(f'원본 파일이 없습니다: {pkg}/{src_rel} (라이브러리 구조가 바뀌었을 수 있음)')
            copy_item(src, VENDOR / dest_rel)

        versions = {}
        for pkg in [*PACKAGES, *GIT_PACKAGES]:
            meta = json.loads((modules / pkg / 'package.json').read_text(encoding='utf-8'))
            versions[pkg] = GIT_PACKAGES[pkg][1].lstrip('v') if pkg in GIT_PACKAGES else meta['version']
            lic_dir = VENDOR / 'licenses'
            lic_dir.mkdir(exist_ok=True)
            for names, suffix in ((LICENSE_NAMES, ''), (NOTICE_NAMES, '.NOTICE')):
                for name in names:
                    lic = modules / pkg / name
                    if lic.is_file():
                        shutil.copy2(lic, lic_dir / f"{pkg.replace('/', '__')}{suffix}.txt")
                        break
        for pkg, files in EXTRA_PACKAGE_LICENSES.items():
            for rel in files:
                shutil.copy2(modules / pkg / rel, VENDOR / 'licenses' / f"{pkg}.{rel.replace('/', '.')}.txt")
        for lic in EXTRA_LICENSES.glob('*.txt'):
            shutil.copy2(lic, VENDOR / 'licenses' / lic.name)

    (VENDOR / 'VERSIONS.json').write_text(json.dumps(versions, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('web/vendor 갱신 완료:')
    for pkg, ver in versions.items():
        print(f'  {pkg} {ver}')


if __name__ == '__main__':
    main()
