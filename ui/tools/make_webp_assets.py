#!/usr/bin/env python3
"""PNG 정적 자산을 화면용 WebP로 만든다. 투명 배경(Alpha)은 반드시 보존한다.

초상화처럼 RGBA 원본을 RGB WebP로 저장하면 브라우저가 투명 영역을 검게 칠해
검은 사각 배경이 보인다. 그래서 이 도구는 원본 모드를 그대로 따라간다.
  - Alpha가 있는 원본(RGBA/LA/투명 P) -> RGBA WebP
  - 완전히 불투명한 원본(RGB/L)     -> RGB WebP

사용:
    python3 ui/tools/make_webp_assets.py                 # 기본 목록 전체
    python3 ui/tools/make_webp_assets.py ui/web/assets/portraits/01.png   # 개별(320px)
    # 개별 경로는 항상 320px 상한을 쓴다. 원본 크기를 유지하려면 --full.
    python3 ui/tools/make_webp_assets.py --check         # 변환 없이 모드만 검사
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, 'ui', 'web')

# 화면이 .webp로 직접 참조하는 자산. (원본 PNG -> WebP, 축소 상한)
# 초상화만 긴 쪽 320px로 줄인다. 배경(hanok.png)은 이미 RGB WebP로 커밋된
# 원본 해상도 자산이므로 이 도구의 기본 목록에 넣지 않는다.
DEFAULT_SOURCES = [('assets/portraits/%02d.png' % i, 320) for i in range(1, 10)]
MAX_SIDE = 320          # 세로/가로 중 긴 쪽 기준. 작은 초상화를 320px에 맞춘다.
QUALITY = 88
METHOD = 6


def has_alpha(im):
    if im.mode in ('RGBA', 'LA'):
        return True
    if im.mode == 'P':
        return 'transparency' in im.info
    return False


def to_webp(src, max_side=MAX_SIDE, quality=QUALITY, method=METHOD):
    """src(PNG 경로) -> WebP 바이트와 최종 이미지. Alpha가 있으면 RGBA로 유지."""
    with Image.open(src) as im:
        im.load()
        alpha = has_alpha(im)
        im = im.convert('RGBA' if alpha else 'RGB')
        if max_side:
            w, h = im.size
            scale = max_side / float(max(w, h))
            if scale < 1.0:
                im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))),
                               Image.LANCZOS)
        import io
        buf = io.BytesIO()
        kwargs = {'format': 'WEBP', 'quality': quality, 'method': method}
        if im.mode == 'RGBA':
            kwargs['exact'] = True       # 투명 영역의 RGB도 손대지 않는다
        im.save(buf, **kwargs)
        return buf.getvalue(), im


def check_webp(path, alpha_expected=True):
    """저장된 WebP가 기대 모드/알파를 유지하는지 확인. 문제 목록을 돌려준다."""
    problems = []
    with Image.open(path) as im:
        mode = im.mode
        if not alpha_expected:
            return problems
        if mode not in ('RGBA', 'LA'):
            return ['%s: mode=%s (투명 원본인데 Alpha 없음)' % (path, mode)]
        if im.getextrema()[-1][0] != 0:
            problems.append('%s: 알파 최솟값=%d (완전 투명 픽셀이 없음)'
                            % (path, im.getextrema()[-1][0]))
    return problems


def main(argv):
    check_only = '--check' in argv
    full = '--full' in argv
    quality = QUALITY
    for a in argv:
        if a.startswith('--quality='):
            quality = int(a.split('=', 1)[1])
    args = [a for a in argv if not a.startswith('--')]
    jobs = ([(a, 0 if full else MAX_SIDE) for a in args] if args
            else [(os.path.join(WEB, p), side) for p, side in DEFAULT_SOURCES])
    problems = []
    for src, max_side in jobs:
        if not os.path.isfile(src):
            print('건너뜀(원본 없음): %s' % src)
            continue
        dst = os.path.splitext(src)[0] + '.webp'
        with Image.open(src) as im:
            alpha = has_alpha(im)
        if check_only:
            if os.path.isfile(dst):
                problems += check_webp(dst, alpha)
            else:
                problems.append('%s: WebP 없음' % dst)
            continue
        data, im = to_webp(src, max_side=max_side, quality=quality)
        with open(dst, 'wb') as fp:
            fp.write(data)
        rel = os.path.relpath(dst, ROOT)
        print('%s %s %dx%d %d bytes' % (rel, im.mode, im.size[0], im.size[1], len(data)))
        problems += check_webp(dst, alpha)
    if problems:
        print('\n'.join(problems))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
