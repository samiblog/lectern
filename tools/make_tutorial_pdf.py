"""따라 해 보기 '자료 보기' 과정의 연습 PDF 를 만든다 (D244 — 예제에는 PDF 가 없다).

한국어 web/help/tutorials/files/연습-보고서.pdf 와 영어 files/en/practice-report.pdf — 두 쪽짜리 짧은 보고서.
Chromium(playwright)이 html 을 찍는다. 글을 고치면 이것을 고치고 다시 돌린다:

    python tools/make_tutorial_pdf.py
"""
from __future__ import annotations

import html
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / 'web' / 'help' / 'tutorials' / 'files'

KO = {
    'out': FILES / '연습-보고서.pdf',
    'lang': 'ko',
    'title': '구리 재고 점검 보고서',
    'sub': '따라 해 보기 · 연습용 PDF — 숫자는 예제용으로 만든 값이다',
    'pages': [
        [('h2', '1. 요약'),
         ('p', '거래소 재고는 석 달째 줄었다. 6월 재고는 241천 t 으로 4월보다 18천 t 적다. 중국 수입이 늘고 광산 가동률 회복이 늦어진 탓이다.'),
         ('p', '3분기에는 공급 차질이 풀리면서 재고 감소 폭이 줄 것으로 본다. 다만 재고 수준이 낮아 가격이 크게 내리지는 않을 것이다.'),
         ('table', ['달', '재고 (천 t)', '가격 (USD/t)'], [['4월', '259', '10,820'], ['5월', '250', '10,980'], ['6월', '241', '11,220']]),
         ('small', '자료: 예제용 값')],
        [('h2', '2. 구매에 주는 뜻'),
         ('p', '재고가 낮은 동안은 현물 가격이 선물보다 높아지는 역전이 나타나기 쉽다. 구매를 두 번에 나누면 한 번에 높은 값을 치를 위험을 줄인다.'),
         ('p', '첫 구매는 7월 중순에 전체 물량의 60% 를, 두 번째 구매는 8월 말에 나머지 40% 를 산다. 가격이 톤당 11,500 달러를 넘으면 두 번째 구매를 9월로 미루는 안을 본다.'),
         ('h2', '3. 남은 일'),
         ('p', '공급사 세 곳의 견적을 다시 받고, 운송비가 견적에 들었는지 확인한다. 재고 자료는 주 단위로 다시 모은다.')],
    ],
}

EN = {
    'out': FILES / 'en' / 'practice-report.pdf',
    'lang': 'en',
    'title': 'Copper stock review',
    'sub': 'Tutorials · practice PDF — the numbers are made up for the sample',
    'pages': [
        [('h2', '1. Summary'),
         ('p', 'Exchange stocks have fallen for three months. June stocks were 241 kt, 18 kt less than in April, because Chinese imports rose while mine output recovered slowly.'),
         ('p', 'Supply problems should ease in the third quarter, so stocks should fall more slowly. Stocks are still low, though, so prices are unlikely to drop much.'),
         ('table', ['Month', 'Stocks (kt)', 'Price (USD/t)'], [['April', '259', '10,820'], ['May', '250', '10,980'], ['June', '241', '11,220']]),
         ('small', 'Source: sample values')],
        [('h2', '2. What it means for buying'),
         ('p', 'While stocks are low, spot prices easily rise above futures. Buying in two rounds lowers the risk of paying a high price all at once.'),
         ('p', 'The first purchase in mid-July covers 60% of the volume and the second at the end of August the remaining 40%. If the price tops 11,500 dollars a ton, we look at moving the second purchase to September.'),
         ('h2', '3. Open items'),
         ('p', 'Get new quotes from the three suppliers and check whether freight is included. Stock data is collected again every week.')],
    ],
}

CSS = """
@page { size: A4; margin: 22mm 20mm; }
body { font-family: 'Malgun Gothic', 'Segoe UI', sans-serif; font-size: 11pt; line-height: 1.7; color: #222; }
h1 { font-size: 20pt; margin: 0 0 4pt; }
.sub { color: #666; font-size: 9.5pt; margin: 0 0 18pt; }
h2 { font-size: 13pt; margin: 18pt 0 6pt; }
table { border-collapse: collapse; margin: 10pt 0 4pt; }
th, td { border: 1px solid #999; padding: 3pt 10pt; }
td + td, th + th { text-align: right; }
small { color: #555; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
"""


def build(doc: dict) -> str:
    pages = []
    for blocks in doc['pages']:
        parts = []
        for b in blocks:
            if b[0] == 'table':
                head = ''.join(f'<th>{html.escape(c)}</th>' for c in b[1])
                rows = ''.join('<tr>' + ''.join(f'<td>{html.escape(c)}</td>' for c in r) + '</tr>' for r in b[2])
                parts.append(f'<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>')
            elif b[0] == 'small':
                parts.append(f'<p><small>{html.escape(b[1])}</small></p>')
            else:
                parts.append(f'<{b[0]}>{html.escape(b[1])}</{b[0]}>')
        pages.append('<section class="page">' + ''.join(parts) + '</section>')
    head = f'<h1>{html.escape(doc["title"])}</h1><p class="sub">{html.escape(doc["sub"])}</p>'
    return (f'<!DOCTYPE html><html lang="{doc["lang"]}"><head><meta charset="utf-8"><title>{html.escape(doc["title"])}</title>'
            f'<style>{CSS}</style></head><body>{head}{"".join(pages)}</body></html>')


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for doc in (KO, EN):
            page.set_content(build(doc))
            doc['out'].parent.mkdir(parents=True, exist_ok=True)
            doc['out'].write_bytes(page.pdf(format='A4', print_background=False, prefer_css_page_size=True))
            print(doc['out'].relative_to(ROOT), doc['out'].stat().st_size, 'bytes')
        browser.close()


if __name__ == '__main__':
    main()
