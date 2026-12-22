"""Lectern Studio 짓기 (S4) — 함께 넣을 equion(Python 런타임째) → 실행 파일 → 설치 파일.

    python studio/build.py              # dist\\Lectern Studio\\ 와 dist\\Lectern-Studio-<판>-setup.exe
    python studio/build.py --engine     # equion 만 (build\\equion\\<판>-<커밋> 에 — 있으면 그대로 쓴다)
    python studio/build.py --no-setup   # 설치 파일은 만들지 않는다

equion 은 components.toml 이 적은 커밋을 받아(옆 폴더 ..\\equion 에 그 커밋이 있으면 거기서, 없으면 source 에서) 그 저장소의
installer/build.py 로 짓는다 — 우리가 짓는 법을 따로 두지 않는다. 옆 폴더의 작업 중인 파일은 쓰지 않고 바꾸지도 않는다.
끼운 equion 은 _internal\\equion\\ 에 — runtime\\(Python 과 패키지) · bin\\equion.exe(터미널의 PATH 에) · bundle.json(engine.py 의 bundled 가 읽는다).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
NAME = 'Lectern Studio'
KEEP = ('runtime', 'bin', 'LICENSE-launcher.txt', 'runtime.json')   # equion 의 installer/dist/equion 에서 가져올 것


def run(*cmd: object, **kw: object) -> subprocess.CompletedProcess:
    print('  $', ' '.join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def components() -> dict:
    return tomllib.loads((ROOT / 'studio' / 'components.toml').read_text(encoding='utf-8'))


def has_commit(repo: Path, commit: str) -> bool:
    return (repo / '.git').exists() and subprocess.run(['git', '-C', str(repo), 'cat-file', '-e', f'{commit}^{{commit}}'], capture_output=True).returncode == 0


def engine() -> Path:
    """components.toml 의 equion 을 지은 폴더 — 이미 지어 두었으면 그것"""
    c = components()['equion']
    out = BUILD / 'equion' / f"{c['version']}-{c['commit'][:7]}"
    if (out / 'bundle.json').is_file():
        print(f'equion {c["version"]} — 지어 둔 것을 씁니다: {out}')
        return out
    src = BUILD / 'equion' / 'src'
    if src.exists():
        shutil.rmtree(src, onexc=lambda f, p, _e: (os.chmod(p, 0o700), f(p)))   # git 의 읽기 전용 파일
    src.parent.mkdir(parents=True, exist_ok=True)
    beside = ROOT.parent / 'equion'
    run('git', 'clone', '--quiet', '--no-checkout', beside if has_commit(beside, c['commit']) else c['source'], src)
    run('git', '-C', src, 'checkout', '--quiet', c['commit'])
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'VIRTUAL_ENV'))}
    run('uv', 'run', '--no-project', '--python', '3.13', 'python', 'installer/build.py', '--no-setup', cwd=src, env=env | {'PYTHONUTF8': '1'})
    made = src / 'installer' / 'dist' / 'equion'
    info = json.loads((made / 'runtime.json').read_text(encoding='utf-8'))
    if info['equion'] != c['version']:
        raise SystemExit(f"components.toml 의 판({c['version']})과 지은 equion 의 판({info['equion']})이 다릅니다")
    tmp = out.with_name(out.name + '.tmp')
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    for name in KEEP:
        shutil.move(str(made / name), tmp / name)
    for name in ('LICENSE', 'THIRD-PARTY-NOTICES.md'):
        shutil.copyfile(src / name, tmp / name)
    skill = subprocess.run([str(tmp / 'runtime' / 'python.exe'), '-I', '-m', 'equion', 'guide', 'skill', '--path'], capture_output=True, text=True,
                           encoding='utf-8', check=True, env=env | {'PYTHONUTF8': '1'}).stdout.strip()
    folder = Path(skill).parent if Path(skill).name == 'SKILL.md' else Path(skill)   # guide skill --path 는 SKILL.md 를 알린다
    rel = folder.resolve().relative_to(tmp.resolve()).as_posix()
    if not (tmp / rel / 'SKILL.md').is_file():
        raise SystemExit(f'equion 의 스킬 폴더를 찾지 못했습니다: {skill}')
    (tmp / 'bundle.json').write_text(json.dumps({'version': c['version'], 'commit': c['commit'], 'protocol': c['protocol'], 'skill': rel}, indent=1) + '\n', encoding='utf-8')
    tmp.rename(out)
    shutil.rmtree(src, onexc=lambda f, p, _e: (os.chmod(p, 0o700), f(p)))
    return out


def iscc() -> Path | None:
    for base in (os.environ.get('LOCALAPPDATA', ''), os.environ.get('ProgramFiles(x86)', ''), os.environ.get('ProgramFiles', '')):
        for sub in ('Programs/Inno Setup 6/ISCC.exe', 'Inno Setup 6/ISCC.exe'):
            if base and (Path(base) / sub).is_file():
                return Path(base) / sub
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description='Lectern Studio 짓기')
    ap.add_argument('--engine', action='store_true', help='함께 넣을 equion 만')
    ap.add_argument('--no-setup', action='store_true', help='설치 파일은 만들지 않는다')
    args = ap.parse_args()
    eq = engine()
    if args.engine:
        return 0
    run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', ROOT / 'dist', '--workpath', BUILD / 'studio', ROOT / 'studio' / 'studio.spec', cwd=ROOT)
    app = ROOT / 'dist' / NAME
    print('equion 을 넣습니다', flush=True)
    shutil.copytree(eq, app / '_internal' / 'equion')   # PyInstaller 를 거치지 않는다 — 런타임은 지은 그대로
    print(f'완료: {app}')
    if args.no_setup:
        return 0
    tool = iscc()
    if tool is None:
        print('Inno Setup 6 이 없어 설치 파일은 건너뜁니다 — winget install JRSoftware.InnoSetup')
        return 0
    sys.path.insert(0, str(ROOT))
    import lectern
    run(tool, '/Q', f'/DAppVersion={lectern.__version__}', f'/DProduct={NAME}', '/DOther=Lectern', '/DSetupName=Lectern-Studio', ROOT / 'installer' / 'lectern.iss')
    print(f'완료: dist\\Lectern-Studio-{lectern.__version__}-setup.exe')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
