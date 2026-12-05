#!/usr/bin/env python3
"""테이블 장면(room.png)에서 '초록 펠트' 가림막을 뽑는다.

좌석 캐릭터를 테이블에 앉은 것처럼 보이게 하는 데 쓴다. 캐릭터 그림에 이 마스크를
씌우면 펠트(과 그 안쪽)에 닿는 부분이 지워져, 테이블 레일이 캐릭터의 허리를
가로지르는 것처럼 보인다. 레일 위쪽 몇 픽셀은 남겨 두어 팔이 레일에 걸친 느낌을 준다.

  python3 ui/tools/make_table_mask.py            # room.png 로 table_mask.png 생성
  python3 ui/tools/make_table_mask.py --check     # 현재 마스크가 room.png 와 맞는지 확인

출력: ui/web/assets/pixel/table/table_mask.png (room.png 와 같은 크기, RGBA)
  알파 255 = 보임(캐릭터가 그려지는 곳) / 알파 0 = 가림(펠트·테이블 안쪽)

규칙
  - room.png 의 초록 펠트 픽셀을 찾아 그 영역을 알파 0 으로 둔다.
  - 펠트 경계에서 PAD 픽셀만큼 안쪽까지 확장한다(레일 위로 살짝 걸치게).
  - 마스크는 room.png 와 픽셀 단위로 1:1 이어야 한다(크기가 다르면 실패).
"""
import argparse
import hashlib
import os
import sys

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ROOM = os.path.join(ROOT, 'ui/web/assets/pixel/table/room.png')
MASK = os.path.join(ROOT, 'ui/web/assets/pixel/table/table_mask.png')
SRC_SHA = os.path.join(ROOT, 'ui/web/assets/pixel/table/table_mask.src.sha256')
# 펠트 안쪽으로 더 밀어 넣는 픽셀(room.png 기준). 작을수록 캐릭터가 레일에 더 얹힌다.
PAD = 8


def felt_mask(im):
    """초록 펠트 픽셀 마스크(8비트 L)."""
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    out = Image.new('L', (w, h), 0)
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            # 펠트는 초록이 지배적이고 붉은 성분이 낮다(장면의 나무·등잔과 구분).
            if g > 40 and g > r * 1.25 and g > b * 1.3 and r < 95:
                op[x, y] = 255
    # 픽셀 격자 사이의 잔구멍을 메운다(작은 카드·칩 그림 때문).
    out = out.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(7))
    out = out.filter(ImageFilter.MaxFilter(5))
    return out


def build():
    if not os.path.exists(ROOM):
        sys.exit('room.png 가 없습니다: %s' % ROOM)
    im = Image.open(ROOM)
    im.load()
    size = im.size
    felt = felt_mask(im)
    if PAD:
        # 안쪽으로 PAD 만큼 확장 = 바깥으로 PAD 만큼 줄인다.
        felt = felt.filter(ImageFilter.MinFilter(PAD * 2 + 1)).filter(ImageFilter.MaxFilter(PAD * 2 + 1))
    # 가림 영역(펠트)을 알파 0 으로.
    from PIL import ImageChops
    alpha = ImageChops.invert(felt)
    out = Image.new('RGBA', size, (0, 0, 0, 255))
    out.putalpha(alpha)
    out.save(MASK, 'PNG', optimize=True)
    with open(SRC_SHA, 'w', encoding='utf-8') as f:
        f.write(sha(ROOM) + '\n')
    covered = alpha.histogram()[0]
    bbox = felt.getbbox()
    return {'mask': os.path.relpath(MASK, ROOT), 'size': size,
            'hidden_px': covered, 'felt_bbox': bbox,
            'felt_pct': [round(bbox[0] / size[0] * 100, 1), round(bbox[1] / size[1] * 100, 1),
                         round(bbox[2] / size[0] * 100, 1), round(bbox[3] / size[1] * 100, 1)]}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def check():
    """마스크가 지금 room.png 와 같은 크기·같은 원본에서 나온 것인지."""
    room = Image.open(ROOM)
    if not os.path.exists(MASK):
        return {'ok': False, 'why': 'table_mask.png 없음'}
    mask = Image.open(MASK)
    if mask.size != room.size:
        return {'ok': False, 'why': '크기 %s != room %s' % (mask.size, room.size)}
    if not os.path.exists(SRC_SHA):
        return {'ok': False, 'why': 'table_mask.src.sha256 없음 (make_table_mask.py 를 다시 실행)'}
    old = open(SRC_SHA, encoding='utf-8').read().strip()
    if old != sha(ROOM):
        return {'ok': False, 'why': 'room.png 가 바뀜 (make_table_mask.py 를 다시 실행)'}
    return {'ok': True, 'mask_size': mask.size, 'room_size': room.size}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        r = check()
        print(('OK   ' if r['ok'] else 'DIFF ') + str(r))
        sys.exit(0 if r['ok'] else 1)
    print(build())
