"""앱 아이콘 만들기: assets/lectern.svg → assets/lectern.ico 와 web/icons 의 PNG

16~256px PNG를 담은 ICO를 만든다 (Windows Vista 이후는 ICO 안의 PNG를 읽는다).
web/icons 는 원격 모드의 앱 설치(D230 — web/manifest.json)가 쓰는 192·512px 와, 안드로이드가 동그랗게 잘라도 되는
'maskable' 512px (바탕을 끝까지 채우고 그림은 가운데 안전 구역에).
SVG를 그리는 데 playwright(Chromium)를 쓴다 — requirements-dev.txt. 결과는 저장소에 넣어 두므로
아이콘을 바꿀 때만 다시 실행하면 된다.

    python tools/make_icon.py          :: ico 와 web/icons 모두
    python tools/make_icon.py --web    :: web/icons 만
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
WEB_ICONS = Path(__file__).resolve().parent.parent / 'web' / 'icons'
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
BG = '#2b5c8a'   # 아이콘 바탕 — lectern.svg 의 바탕색, manifest.json 의 theme_color 와 같게


def maskable(svg: str) -> str:
    """바탕은 네모로 끝까지, 그림은 80% 로 줄여 가운데에 — 안드로이드가 원·둥근 네모로 잘라도 그림이 남는다 (안전 구역 지름 80%)"""
    body = re.sub(r'<!--.*?-->', '', svg, flags=re.S)
    body = re.sub(r'<rect x="12" y="12" width="232" height="232" rx="56" fill="[^"]+"/>', '', body)
    inner = body.split('>', 1)[1].rsplit('</svg>', 1)[0]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><rect width="256" height="256" fill="{BG}"/>'
            f'<g transform="translate(128 128) scale(0.8) translate(-128 -138)">{inner}</g></svg>')


def render(svg: str, sizes: list[int] = SIZES) -> list[bytes]:
    from playwright.sync_api import sync_playwright

    pngs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size in sizes:
            page = browser.new_page(viewport={'width': size, 'height': size})
            page.set_content(f'<style>html, body {{ margin: 0; background: transparent; }} '
                             f'svg {{ display: block; width: {size}px; height: {size}px; }}</style>{svg}')
            pngs.append(page.screenshot(omit_background=True))
            page.close()
        browser.close()
    return pngs


def ico(pngs: list[bytes]) -> bytes:
    """ICONDIR + ICONDIRENTRY × n + PNG 데이터. 너비·높이 칸의 0은 256을 뜻한다."""
    head = struct.pack('<HHH', 0, 1, len(pngs))
    offset = len(head) + 16 * len(pngs)
    entries, data = b'', b''
    for size, png in zip(SIZES, pngs):
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    return head + entries + data


def web_icons(svg: str) -> None:
    WEB_ICONS.mkdir(exist_ok=True)
    for size, png in zip((192, 512), render(svg, [192, 512])):
        (WEB_ICONS / f'lectern-{size}.png').write_bytes(png)
    (WEB_ICONS / 'lectern-maskable-512.png').write_bytes(render(maskable(svg), [512])[0])
    print(f'만들었습니다: {WEB_ICONS} (192·512px, maskable 512px)')


def main() -> None:
    svg = (ASSETS / 'lectern.svg').read_text(encoding='utf-8')
    if '--web' not in sys.argv:
        out = ASSETS / 'lectern.ico'
        out.write_bytes(ico(render(svg)))
        print(f'만들었습니다: {out} ({", ".join(map(str, SIZES))}px)')
    web_icons(svg)


if __name__ == '__main__':
    main()
