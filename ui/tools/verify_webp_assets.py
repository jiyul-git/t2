#!/usr/bin/env python3
"""정적 WebP 자산 회귀검사.

1) ui/web 아래 모든 PNG에 짝이 되는 WebP가 있으면, 투명 PNG는 반드시 Alpha가
   살아 있는 RGBA WebP이고 완전 투명 픽셀(알파 0)이 있어야 한다. (검은 사각 배경 방지)
   불투명 PNG는 RGB WebP여야 한다.
2) 화면(html/css/js)이 참조하는 assets/... .webp 가 실제로 있는지 확인한다.
3) ui_server 의 MIME 표가 .webp 를 image/webp 로 내보내는지 확인한다.
"""
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WEB = os.path.join(ROOT, 'ui', 'web')
SERVER = os.path.join(ROOT, 'ui', 'server', 'ui_server.py')

problems = []
checked = 0


def note(msg):
    problems.append(msg)


def has_alpha(im):
    if im.mode in ('RGBA', 'LA'):
        return True
    if im.mode == 'P' and 'transparency' in im.info:
        return True
    return False


def check_pairs():
    global checked
    for dirpath, _dirnames, filenames in os.walk(WEB):
        for name in filenames:
            if not name.lower().endswith('.png'):
                continue
            png = os.path.join(dirpath, name)
            webp = os.path.splitext(png)[0] + '.webp'
            if not os.path.isfile(webp):
                continue                      # 아직 변환하지 않은 원본은 대상 아님
            checked += 1
            with Image.open(png) as src:
                alpha = has_alpha(src)
            with Image.open(webp) as dst:
                mode, extrema = dst.mode, dst.getextrema()
            rel = os.path.relpath(webp, ROOT)
            if alpha:
                if mode not in ('RGBA', 'LA'):
                    note('%s: 투명 PNG인데 mode=%s (Alpha 채널 없음)' % (rel, mode))
                elif extrema[-1][0] != 0:
                    note('%s: 알파 최솟값=%d (완전 투명 픽셀이 없음)'
                         % (rel, extrema[-1][0]))
            else:
                if mode not in ('RGB', 'L'):
                    note('%s: 불투명 PNG인데 mode=%s' % (rel, mode))


def check_references():
    pattern = re.compile(r'assets/[A-Za-z0-9_./-]+\.webp')
    for dirpath, _dirnames, filenames in os.walk(WEB):
        for name in filenames:
            if not name.lower().endswith(('.html', '.css', '.js')):
                continue
            path = os.path.join(dirpath, name)
            try:
                text = open(path, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            for ref in set(pattern.findall(text)):
                target = os.path.join(WEB, ref)
                if not os.path.isfile(target):
                    note('%s: 참조한 %s 파일이 없음'
                         % (os.path.relpath(path, ROOT), ref))


def check_mime():
    text = open(SERVER, encoding='utf-8').read()
    m = re.search(r'MIME\s*=\s*\{(.*?)\}', text, re.S)
    if not m:
        note('ui_server.py 에서 MIME 표를 찾지 못함')
        return
    table = m.group(1)
    if not re.search(r"'\.webp'\s*:\s*'image/webp", table):
        note("ui_server.py MIME 에 '.webp': 'image/webp' 가 없음")
    if not re.search(r"'\.png'\s*:\s*'image/png", table):
        note("ui_server.py MIME 에 '.png': 'image/png' 가 없음")


def main():
    check_pairs()
    check_references()
    check_mime()
    if problems:
        print('\n'.join(problems))
        print('WEBP ASSET CHECK FAIL (%d건)' % len(problems))
        return 1
    print('WEBP ASSET CHECK OK (%d 쌍)' % checked)
    return 0


if __name__ == '__main__':
    sys.exit(main())
