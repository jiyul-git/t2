#!/usr/bin/env python3
"""엔진 실행 폴더를 만든다. setup_run_dir.sh 와 **같은 일을 한다.**

  python ui/tools/setup_run_dir.py [대상폴더]        기본값 ~/t2_ui_run
  T2_UI_REF=master python ui/tools/setup_run_dir.py ~/t2_play

T2_UI_REF 를 주면 작업 트리가 아니라 그 브랜치(원격 우선) 내용으로 만든다.
어느 커밋으로 만들었는지 대상폴더/UI_SOURCE 에 남긴다(.sh 와 같다).

윈도우에는 sh 가 없다. Git for Windows 의 bash 를 찾아 쓰게 하는 것보다
파이썬으로 같은 걸 두는 편이 낫다 — 서버를 돌리려면 어차피 파이썬이 필요하다.
목록이 어긋나면 안 되므로 **.sh 를 고치면 여기도 같이 고칠 것.**

허용 목록 방식이다. 제외 목록으로 짜면 저장소에 파일이 하나 늘 때마다 샌다.
live2_state.json·hand_archive2*.jsonl 은 git 에 커밋되어 있어서, 통째로
복사하면 진행 중인 게임이 실행 폴더로 딸려 들어간다.

이미 있는 폴더에 다시 돌려도 된다. 코드만 덮어쓰고 상태·아카이브는 손대지 않는다.
"""
import io, os, shutil, subprocess, sys, tarfile, tempfile

# live2 가 전이적으로 import 하는 모듈 전부. view.py 는 ui_view 가
# view_text 라는 이름으로 직접 로드하므로 반드시 포함한다.
# storage_paths 는 fieldsim/live2 가 import 한다 — 빠지면 실행 폴더가
# ModuleNotFoundError 로 죽는다.
# setup_run_dir.sh 의 목록과 **같아야 한다.** 예전에는 money_pressure 가
# .sh 에만 있어 둘이 어긋나 있었다.
MODULES = """action_events archetypes bot context depth dynamics field fieldsim formats gto gto_pf icm
             live2 money_pressure persona plan play preflop range_posterior_v1 ranges reads runner
             session storage_paths table telemetry_sync texture timing view tournament_store scheduled_runtime personal_data coarse_sim
             playback_timeline""".split()

# 데이터 파일. pf_rank.json 이 없으면 preflop.py import 자체가 실패한다.
DATA = ['pf_rank.json', 'style_sig.json', 'style_prior.json', 'gto_pf_data.json']
# Older refs predate the posterior import. In current sources session imports it
# even with T2_RANGE_CONDITIONAL_V1 OFF, so it is required there.
OPTIONAL_MODULES = {'tournament_store', 'scheduled_runtime', 'personal_data', 'coarse_sim',
                    'range_posterior_v1'}


def main():
    src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = os.path.dirname(src)                       # ui/tools -> 저장소 루트
    dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.expanduser('~'), 't2_ui_run')
    dst = os.path.abspath(dst)
    os.makedirs(dst, exist_ok=True)
    if os.path.normcase(dst) == os.path.normcase(src):
        sys.exit('중단: 대상이 엔진 폴더 자신입니다 (%s).' % src)

    repo = src

    def git(*a):
        return subprocess.run(['git', '-C', repo] + list(a), capture_output=True)

    head = git('rev-parse', '--short', 'HEAD').stdout.decode().strip() or '?'
    branch = git('rev-parse', '--abbrev-ref', 'HEAD').stdout.decode().strip() or '?'
    source_desc = 'working tree %s (%s)' % (head, branch)
    tmp = None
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
        module_paths = [m + '.py' for m in MODULES if m not in OPTIONAL_MODULES
                        or git('cat-file', '-e', commit + ':' + m + '.py').returncode == 0]
        paths = ['ui/server/ui_view.py', 'ui/server/ui_server.py', 'ui/web'] + DATA + module_paths
        # 통계 진행(hybrid) 보정 라이브러리. 없으면 hybrid 대회도 실제 진행으로 돈다.
        if git('cat-file', '-e', commit + ':coarse_params').returncode == 0:
            paths.append('coarse_params')
        arc = subprocess.run(['git', '-C', repo, 'archive', commit, '--'] + paths,
                             capture_output=True, check=True).stdout
        tmp = tempfile.mkdtemp()
        tarfile.open(fileobj=io.BytesIO(arc)).extractall(tmp)
        src = tmp
        source_desc = '%s %s' % (ref, commit[:8])

    copied_modules = 0
    with open(os.path.join(src, 'session.py'), encoding='utf-8') as fh:
        session_source = fh.read()
    if (not os.path.isfile(os.path.join(src, 'range_posterior_v1.py'))
            and 'import range_posterior_v1' in session_source):
        sys.exit('중단: session.py가 요구하는 range_posterior_v1.py가 원본에 없습니다.')
    for m in MODULES:
        path = os.path.join(src, m + '.py')
        if m in OPTIONAL_MODULES and not os.path.isfile(path):
            continue
        shutil.copy2(path, os.path.join(dst, m + '.py'))
        copied_modules += 1
    for d in DATA:
        shutil.copy2(os.path.join(src, d), os.path.join(dst, d))
    lib_src = os.path.join(src, 'coarse_params')
    if os.path.isdir(lib_src):
        os.makedirs(os.path.join(dst, 'coarse_params'), exist_ok=True)
        for fn in os.listdir(lib_src):
            if fn.endswith('.json'):
                shutil.copy2(os.path.join(lib_src, fn), os.path.join(dst, 'coarse_params', fn))
    shutil.copy2(os.path.join(src, 'ui', 'server', 'ui_view.py'),
                 os.path.join(dst, 'ui_view.py'))
    shutil.copy2(os.path.join(src, 'ui', 'server', 'ui_server.py'),
                 os.path.join(dst, 'ui_server.py'))

    web_src = os.path.join(src, 'ui', 'web')
    if os.path.isdir(web_src) and os.listdir(web_src):
        web_dst = os.path.join(dst, 'web')
        os.makedirs(web_dst, exist_ok=True)
        for fn in os.listdir(web_src):
            p = os.path.join(web_src, fn)
            target = os.path.join(web_dst, fn)
            if os.path.isdir(p):
                shutil.copytree(p, target, dirs_exist_ok=True)
            elif os.path.isfile(p):
                shutil.copy2(p, target)

    # 이 표시 파일이 없으면 ui_server 가 시작을 거부한다.
    open(os.path.join(dst, 'UI_SERVER_DIR'), 'w').close()
    with open(os.path.join(dst, 'UI_SOURCE'), 'w') as fh:
        fh.write(source_desc + '\n')
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)

    print('실행 폴더: %s' % dst)
    print('  원본: %s' % source_desc)
    print('  모듈 %d개, 데이터 %d개' % (copied_modules, len(DATA)))
    print('  실행: cd "%s" && python ui_server.py' % dst)
    print('  참고: sidecar 이름은 이제 상태 파일 경로에서 나옵니다 —')
    print('        T2_LIVE_STATE 가 다르면 아카이브도 갈립니다 (storage_paths).')


if __name__ == '__main__':
    main()
