#!/usr/bin/env python3
"""엔진 실행 폴더를 만든다(게임 서버 하나가 도는 폴더). 게이트웨이·설치 도구·검사가 모두 이것을 쓴다.

  python3 ui/tools/setup_run_dir.py [대상폴더]        기본값 ~/t2_ui_run
  T2_UI_REF=master python3 ui/tools/setup_run_dir.py ~/t2_play
  sh ui/tools/setup_run_dir.sh ...                    (같은 것, 껍데기)

T2_UI_REF 를 주면 작업 트리가 아니라 그 브랜치(원격 우선) 커밋 내용으로 만든다. 어느 커밋인지 대상폴더/UI_SOURCE 에 남긴다.

**무엇을 복사하나 — 허용 목록.** 저장소를 통째로 복사하면 git 에 들어 있는 게임 상태 파일(live2_state.json 등)이 딸려
들어간다. 그래서 정해진 것만 복사한다:
  - 엔진 모듈: ui/server/ui_server.py 에서 import 를 따라가 닿는 맨 위 *.py 전부(손으로 적은 목록이 아니다 —
    2026-12-01 전에는 .sh·.py 두 곳에 목록을 따로 적어 어긋날 위험이 있었다)
  - 데이터: DATA 와 coarse_params/*.json, 화면 ui/web
이미 있는 폴더에 다시 돌려도 된다. 코드만 덮어쓰고 상태·아카이브는 손대지 않는다.

T2_TELEMETRY=1 이면 telemetry_config.json 을 만든다(핸드 기록을 GitHub telemetry/live 브랜치로 비동기 공유).
"""
import ast, io, json, os, shutil, subprocess, sys, tarfile, tempfile

DATA = ['pf_rank.json', 'style_sig.json', 'style_prior.json', 'gto_pf_data.json']   # 엔진이 여는 데이터 파일
ENTRY = ['ui/server/ui_server.py', 'ui/server/ui_view.py']


def engine_modules(src):
    """ENTRY 에서 import 를 따라가 닿는 맨 위 모듈 이름(정렬). 원본에도 없고 설치돼 있지도 않은 모듈을 요구하면 멈춘다
    (예: session.py 가 range_posterior_v1 을 import 하는데 그 파일이 없는 옛 커밋 — 서버가 시작하다 죽기 전에 여기서 알린다)."""
    import importlib.util
    top = {f[:-3] for f in os.listdir(src) if f.endswith('.py')}
    entry = {os.path.basename(p)[:-3] for p in ENTRY}
    seen, todo = set(), [os.path.join(src, p) for p in ENTRY]
    while todo:
        path = todo.pop()
        with open(path, encoding='utf-8') as fh:
            tree = ast.parse(fh.read(), path)
        optional = set()     # try: import X / except ImportError 안의 import — 옛 커밋에는 없을 수 있는 선택 모듈
        for t in ast.walk(tree):
            if isinstance(t, ast.Try) and any(h.type is None or any(
                    isinstance(x, ast.Name) and x.id in ('ImportError', 'ModuleNotFoundError', 'Exception')
                    for x in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])) for h in t.handlers):
                optional |= {id(x) for b in t.body for x in ast.walk(b)}
        for n in ast.walk(tree):
            names = []
            if isinstance(n, ast.Import):
                names = [a.name.split('.')[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                names = [n.module.split('.')[0]]
            for m in names:
                if m in top and m not in seen:
                    seen.add(m)
                    todo.append(os.path.join(src, m + '.py'))
                elif (m not in top and m not in entry and id(n) not in optional and m not in sys.stdlib_module_names
                      and importlib.util.find_spec(m) is None):
                    sys.exit('중단: %s 가 요구하는 %s.py 가 원본에 없습니다.' % (os.path.relpath(path, src), m))
    return sorted(seen)


def main():
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # ui/tools -> 저장소 루트
    dst = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser('~'), 't2_ui_run'))
    os.makedirs(dst, exist_ok=True)
    if os.path.normcase(dst) == os.path.normcase(repo):
        sys.exit('중단: 대상이 엔진 폴더 자신입니다 (%s).' % repo)

    def git(*a):
        return subprocess.run(['git', '-C', repo] + list(a), capture_output=True)

    src, tmp = repo, None
    source_desc = 'working tree %s (%s)' % (git('rev-parse', '--short', 'HEAD').stdout.decode().strip() or '?',
                                            git('rev-parse', '--abbrev-ref', 'HEAD').stdout.decode().strip() or '?')
    ref_name = os.environ.get('T2_UI_REF')
    if ref_name:
        if git('fetch', '-q', 'origin', ref_name).returncode != 0:
            print('경고: origin/%s fetch 실패 — 로컬에 있는 ref 를 쓴다' % ref_name, file=sys.stderr)
        ref = 'origin/' + ref_name
        if git('rev-parse', '-q', '--verify', ref + '^{commit}').returncode != 0:
            ref = ref_name
        commit = git('rev-parse', '--verify', ref + '^{commit}').stdout.decode().strip()
        if not commit:
            sys.exit('중단: ref %s 를 찾을 수 없습니다.' % ref_name)
        top_py = [p for p in git('ls-tree', '--name-only', commit).stdout.decode().split('\n') if p.endswith('.py')]
        paths = ENTRY + ['ui/web'] + DATA + top_py
        if git('cat-file', '-e', commit + ':coarse_params').returncode == 0:
            paths.append('coarse_params')
        arc = subprocess.run(['git', '-C', repo, 'archive', commit, '--'] + paths, capture_output=True, check=True).stdout
        tmp = src = tempfile.mkdtemp()
        tarfile.open(fileobj=io.BytesIO(arc)).extractall(tmp)
        source_desc = '%s %s' % (ref, commit[:8])

    modules = engine_modules(src)
    for m in modules:
        shutil.copy2(os.path.join(src, m + '.py'), os.path.join(dst, m + '.py'))
    for p in ENTRY:
        shutil.copy2(os.path.join(src, p), os.path.join(dst, os.path.basename(p)))
    for d in DATA:
        shutil.copy2(os.path.join(src, d), os.path.join(dst, d))
    lib = os.path.join(src, 'coarse_params')          # 통계 진행(hybrid) 보정. 없으면 hybrid 대회도 실제 진행으로 돈다
    if os.path.isdir(lib):
        os.makedirs(os.path.join(dst, 'coarse_params'), exist_ok=True)
        for fn in os.listdir(lib):
            if fn.endswith('.json'):
                shutil.copy2(os.path.join(lib, fn), os.path.join(dst, 'coarse_params', fn))
    web = os.path.join(src, 'ui', 'web')
    if os.path.isdir(web):
        shutil.copytree(web, os.path.join(dst, 'web'), dirs_exist_ok=True)

    open(os.path.join(dst, 'UI_SERVER_DIR'), 'w').close()          # 이 표시 파일이 없으면 ui_server 가 시작을 거부한다
    with open(os.path.join(dst, 'UI_SOURCE'), 'w') as fh:
        fh.write(source_desc + '\n')
    tel = os.path.join(dst, 'telemetry_config.json')
    if os.environ.get('T2_TELEMETRY', '0') != '0':
        with open(tel, 'w') as fh:
            json.dump({'enabled': True, 'branch': 'telemetry/live', 'source_repo': repo,
                       'workdir': os.environ.get('T2_TELEMETRY_WORKDIR', os.path.expanduser('~/t2_telemetry_live'))}, fh, indent=2)
    elif os.path.exists(tel):
        os.remove(tel)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)

    print('실행 폴더: %s' % dst)
    print('  원본: %s' % source_desc)
    print('  모듈 %d개, 데이터 %d개' % (len(modules), len(DATA)))
    print('  실행: cd "%s" && python3 ui_server.py' % dst)
    print('  텔레메트리: %s' % ('켬 -> telemetry/live (비동기)' if os.path.exists(tel) else '끔'))


if __name__ == '__main__':
    main()
