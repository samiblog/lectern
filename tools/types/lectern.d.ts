// Lectern 의 데이터 모양. 개발할 때 tsc 만 읽고 앱에는 들어가지 않는다 (D89).
// tests/test_rules.py 의 test_types 가 돌린다. web/js 의 JSDoc 이 이 이름들을 쓴다.

export {};

declare global {
  // 앱이 부르는 vendor 전역과 pywebview. 이름을 틀리면 잡히도록 하나씩 적는다
  interface Window {
    pywebview: any;
    DOMPurify: any;
    hljs: any;
    katex: any;
    markdownit: any;
    markdownItAnchor: any;
    markdownitFootnote: any;
    markdownitTaskLists: any;
    mermaid: any;
    CodeMirror: any;
    Terminal: any;
    FitAddon: any;
    Unicode11Addon: any;
    vega: any;
    vegaLite: any;
    echarts: any;
    Plotly: any;
    Viz: any;
  }

  // DOM 은 엄하게 보지 않는다. 이 점검이 잡으려는 것은 앱의 데이터 모양이고,
  // querySelector 와 이벤트 대상마다 형을 밝히면 주석만 늘어난다
  interface Element {
    dataset: DOMStringMap;
    content: any;
    contentDocument: Document | null;
    focus(options?: FocusOptions): void;
  }
  interface EventTarget {
    classList: DOMTokenList;
    closest(selector: string): any;
    hasAttribute(name: string): boolean;
    textContent: string | null;
  }

  /** 칸의 화면 (nav.js). 선택된 칸이면 S.view 와 같다 */
  interface PaneView {
    type: string;
    path: string;
    /** 폴더 개요의 종류 — docs·files·code·work·all (D233) */
    kind?: string;
    hash?: string;
    line?: number;
    sheet?: number;
  }

  /** 화면을 그릴 때 받는 값 (showDoc·showCode 등). scrollTop 은 바꿔 끼우기 직전에 읽을 함수일 수 있다 */
  interface ShowOptions {
    hash?: string;
    line?: number;
    sheet?: number;
    scrollTop?: number | (() => number);
  }

  /** 문서 칸 (panes.js 의 makePane). 뒤쪽은 다른 모듈이 나중에 붙이는 것 */
  interface Pane {
    /** 폴더 개요가 지금 보이는 종류 (D233 — overview.js) */
    ovKind?: string;
    /** 자료·코드·모두 개요의 파일 노드 — 경로 → 노드 (누를 때 연다) */
    ovFiles?: Map<string, any> | null;
    /** 펼친 블록 (lineblock.js, D112) */
    unfold?: { path: string; line?: number; a?: number; b?: number; front?: boolean; raw?: boolean; values?: boolean; focus?: { r: number; c: number }; panel?: HTMLElement | null; refocus?: () => void } | null;
    el: HTMLElement;
    tab: Tab | null;
    scroller: HTMLElement;
    view: any;
    current: PaneView | null;
    history: any[];
    hIndex: number;
    wanted: any;
    scrollPos: Map<string, number>;
    pending: number;
    missedRefresh: boolean;
    dragMissed: boolean;
    redrawing: number;
    drawing: Promise<unknown> | null;
    stale: boolean;
    renderId: number;
    tocRoot: HTMLElement | null;
    status: { path?: string; info?: string };
    source: { path: string; lines: string[] } | null;
    marks: { all: any[]; sigs: string[]; idx: number[]; count: number; list: any[]; at: number; pos: number };

    coming?: any;
    codeStamp?: any;
    deferred?: any;
    editor?: any;
    here?: any;
    lineEdit?: any;
    lineEditHold?: any;
    lineEditMissed?: any;
    opening?: any;
    tocLimit?: any;
    tocOutline?: any;
    /** 모아 보기 화면의 상태 (parts.js — D196): 모을 것·종류·거르기·범위, 옮겨 온 덩어리의 높이, 보이는 항목 */
    gather?: any;
    /** 펼친 담기함의 화면 상태 (clipview.js — D197) */
    clipv?: any;
    /** 한 일 화면의 상태 (activity.js — D218): 범위·기간·거르기·받은 것 */
    actv?: any;
    /** PDF 보기의 상태 (pdfview.js — D201) */
    pdf?: any;
    /** 찾기(find.js)를 화면이 스스로 할 때 — PDF (D201) */
    findProvider?: any;
    used?: any;
    /** md 문서 점검의 결과 (doccheck.js — D190) */
    lint?: { path: string; issues: LintIssue[] } | null;
    lintGen?: number;
    /** 주장-근거 표의 근거 상태 (claims.js — D237, GET /api/claims 의 답) */
    claims?: { path: string; mtime: number; tables: { line: number; end: number; claim: number; rows: { line: number; claim: string; kind: string; state: string; links: any[] }[] }[] } | null;
    claimGen?: number;
    /** 마인드맵 보기의 상태 (docmap.js — D262): 문서마다의 모양과 접고 펼친 것, 그린 마인드맵 */
    docmap?: { modes: Map<string, string>; folds: Map<string, any>; box: any };
    /** 분석에서 보낸 표·차트의 상태 (studio/web/js/source.js — S5) */
    sources?: { path: string; list: any[] } | null;
    sourceGen?: number;
  }

  /** 프로젝트 탭 (tabs.js 의 makeTab). 뒤쪽은 다른 모듈이 나중에 붙이는 것 */
  interface Tab {
    id: string;
    root: string;
    name: string;
    watch: string;
    seq: number;
    readonly: boolean;
    /** 프로젝트 자체가 보기만 (프로그램 폴더 안) — readonly 는 보기만인 창(사용설명서·예제 가이드 창)도 (D241) */
    viewOnly: boolean;
    position: any;
    tree: any[];
    files: any[];
    fileMap: Map<string, any>;
    dirs: Set<string>;
    changed: Set<string>;
    open: Set<string>;
    lastSync: any;
    treeLoaded: boolean;
    /** 트리를 받은 횟수 — 뒤에서 받는 제목 있는 트리가 그사이의 새 트리를 덮지 않게 (project.js, D140) */
    treeGen?: number;
    /** 작업 공간 (spaces.js — D256): 'doc' 보고서 · 'ext' 꽂힌 것, split 이면 나란히 */
    space?: string;
    split?: boolean;
    /** 꽂힌 것이 그 프로젝트에 대해 기억한 것 (extension.py 의 project_info) — Lectern 판이면 없다 */
    ext?: any;
    /** Lectern Studio 의 분석 공간 상태 (studio/web/js/engine.js 의 stateOf) */
    studio?: any;
    /** 리서치 지도들 (GET /api/research — research.js, D219) */
    research?: { maps: any[]; at: number };
    /** 풀이 문서 (D235 — asks.js, GET /api/explain) */
    explain?: { path: string; exists: boolean; items: { path: string; key: string; line: number }[] };
    /** 별표 (D260 — stars.js, GET /api/stars) */
    stars?: { items: { path: string; type: string; state: string }[]; set: Set<string> };
    /** 확인한 문서 (D236 — checked.js, GET /api/checked) */
    checked?: { path: string; exists: boolean; items: { path: string; at: string; state: string }[] };
    /** 문서 속 형광펜·할 일 (GET /api/marks — tree.js, D143) */
    marks?: { data: Map<string, any> | null; loading: Promise<any> | null; stale: boolean; error?: string | null };
    loaded: boolean;
    loading: Promise<any> | null;
    side: any;
    recent: any;
    others: any;
    pane: Pane;
    panes: Pane[];

    /** 담기함들과 지금 담기함 (clipstore.js — D197) */
    clips?: any;
    behindLast?: Pane;
    behindOf?: Pane;
    closedDocs?: any[];
    notes?: any;
    closing?: any;
    partsCache?: any;
    /** 모아 보기가 요소를 옮겨 오려고 화면 밖에 그려 둔 문서 (parts.js — D196) */
    partsDocs?: Map<string, any>;
    /** 모아 보기가 지금 문서를 읽는 일 (parts.js) */
    partsScan?: { scope: string; done: number; total: number } | null;
    restoring?: any;
    term?: any;
    terms?: any[];
    /** 쌓은 터미널 칸의 무게 (번호 → 높이 비율 — D137, 메모리에만. null 이면 균등) */
    termWeights?: Map<number, number> | null;
  }

  /** 앱 상태 (store.js). root 부터는 선택된 탭의 값을 그대로 읽고 쓴다 */
  interface AppState {
    mode: string;
    sep: string;
    config: Record<string, any>;
    tabs: Tab[];
    tab: Tab | null;
    panes: Pane[];
    pane: Pane | null;
    view: PaneView | null;
    samples: string | null;
    /** 원격 모드의 공개 이름·열 수 있는 폴더·터미널 (D229). 다른 모드는 null */
    remote: { host: string; roots: string[]; terminal: boolean } | null;
    writingGuide: string;
  slidesGuide: string;
  skillsDir: string;
  /** 사용설명서 폴더 (D241 — 사용법 묻기의 요청 글) */
  manualDir: string;
  /** 꽂힌 것이 함께 넣는 스킬의 판 '이름@판' (D256) — Lectern 판이면 빈 글 */
  extSig: string;
  writingStyle: string;
  /** Lectern 에 든 글쓰기 스타일 넷 (D161) */
  writingStyles: { id: string; file: string; path: string; name: string; description: string }[];
  /** 새 글쓰기 스타일 만들기 안내의 경로 (D161) */
  styleGuide: string;
  reviewGuide: string;
  explainGuide: string;
  voiceGuide: string;

    root: string | null;
    name: string;
    watch: string;
    tree: any[];
    files: any[];
    fileMap: Map<string, any>;
    dirs: Set<string>;
    changed: Set<string>;
    open: Set<string>;
    seq: number;
    lastSync: any;
  }

  /** 화면에 넣을 HTML (html.js) — html`` 의 결과와 그 배열. 없을 때는 빈 글 */
  type Markup = import('../../web/js/html.js').Safe | '' | Markup[];

  /** 우클릭 메뉴의 한 줄 (ui.js 의 showMenu). '-' 는 구분선 */
  type MenuItem = '-' | { header: string } | MenuChips | {
    label: string;
    action: () => any;
    hint?: string;
    tip?: string;
    icon?: Markup;
    current?: boolean;
    /** 항목 오른쪽의 곁단추 (문서 점검의 '고치기' — D190) */
    side?: { label: string; tip?: string; action: () => any };
    /** 집 PC 의 화면·클립보드에 닿는 항목 — 원격 모드에서는 뺀다 (D229) */
    pc?: boolean;
    /** 터미널에 보내는 항목 ('{ai}로 보내기' — D248) — 원격에서 터미널이 꺼져 있으면 뺀다 */
    send?: boolean;
    /** 옆으로 펼치는 하위 메뉴 (D248 — 더 보기 ▸). 함수면 펼칠 때 짓는다 */
    sub?: MenuItem[] | (() => MenuItem[]);
  };

  /** 한 줄에 칸 여럿인 메뉴 항목 (D248 — 서식·형광펜·글자색). label 은 그 줄의 이름, hint 는 오른쪽의 단축키 */
  interface MenuChips {
    label: string;
    hint?: string;
    chips: { label: string; tip?: string; text?: string; swatch?: string; action: () => any }[];
  }

  /** md 문서 점검의 한 곳 (doclint.js — D190). 문구는 화면(doccheck.js)이 code 로 옮긴다 */
  interface LintIssue {
    line: number;
    group: 'A' | 'B' | 'C' | 'D';
    code: string;
    args: Record<string, any>;
    fix?: { kind: string; apply: (lines: string[]) => string[] | null };
  }

  /** 표 영역 (tabledata.js 의 findRegions) */
  interface TableRegion {
    r0: number;
    c0: number;
    headers: string[];
    rows: string[][];
    titles: string[];
    [key: string]: any;
  }

  /** 데이터 보기의 표 상태 (csvview.js 의 view.csv) */
  interface CsvState {
    grid: { rows: string[][]; lines: number[][]; merges: number[][] };
    key: string;
    root: any;
    mem: any;
    stats: boolean;
    header: boolean;
    rows: string[][];
    lines: number[][];
    cols: any[];
    baseLetter: any;
    baseTitle: any;
    letter: any;
    titleOf: any;
    calcs: any[];
    calcBlocked: boolean;
    regions: TableRegion[];
    region: TableRegion | null;
    pick: any;
    time: any;
    width: number;
    plain?: boolean;
    [key: string]: any;
  }
}
