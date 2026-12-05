#!/usr/bin/env python3
"""테이블 장면(room.png)에서 '초록 펠트' 가림막을 뽑는다.

좌석 캐릭터를 테이블에 앉은 것처럼 보이게 하는 데 쓴다. 캐릭터 그림에 이 마스크를
씌우면 펠트(과 그 안쪽)에 닿는 부분이 지워져, 테이블 레일이 캐릭터의 허리를
가로지르는 것처럼 보인다.

  python3 ui/tools/make_table_mask.py            # room.png 로 table_mask.png 생성
  python3 ui/tools/make_table_mask.py --check     # 현재 마스크가 room.png 와 맞는지 확인

출력: ui/web/assets/pixel/table/table_mask.png (room.png 와 같은 크기, RGBA)
  알파 255 = 보임(캐릭터가 그려지는 곳) / 알파 0 = 가림(펠트·테이블 안쪽)

규칙 (2026-12-05 7차 개정)
  - room.png 의 초록 펠트 픽셀을 찾아 **그 바깥 경계**만 부드러운 곡선으로 다시 그린다.
    (예전에는 색 검출 마스크를 Max/Min 필터로 깎아 쓰느라 경계가 7px 계단·직각으로
     남았고, 그 직선이 캐릭터 얼굴을 ㄱ자로 잘라 먹었다.)
  - 펠트 경계에는 좌석마다 놓인 금장식(작은 금속 고리)이 홈을 파 놓는다. 그 홈이
    8군데 직각처럼 파여 캐릭터를 물어뜯었으므로, 경계를 한 바퀴 따라가며 호 길이
     방향으로 평균해 홈을 지우고 매끄러운 곡선으로 다시 그린다.
  - 가장자리는 가우시안으로 2~3px 페더를 준다(칼자국 방지).
  - PAD 만큼 바깥(레일 쪽)으로 조금 밀어, 잘린 선이 레일 안쪽에 숨게 한다.
  - 마스크는 room.png 와 픽셀 단위로 1:1 이어야 한다(크기가 다르면 실패).
"""
import argparse
import hashlib
import os
import sys
from collections import deque

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ROOM = os.path.join(ROOT, 'ui/web/assets/pixel/table/room.png')
MASK = os.path.join(ROOT, 'ui/web/assets/pixel/table/table_mask.png')
SRC_SHA = os.path.join(ROOT, 'ui/web/assets/pixel/table/table_mask.src.sha256')

# 곡선을 만들기 전에 펠트를 바깥으로 부풀리는 픽셀. 호 길이 평균이 곡선을
# 안쪽으로 당기는 만큼(금장식 홈에서 특히) 미리 메워 둔다.
DILATE = 10
# 펠트 경계를 바깥(레일 쪽)으로 더 밀어 넣는 픽셀(room.png 기준).
PAD = 2
# 경계를 따라가며 평균할 호 길이(px). 금장식 홈(폭 40px 안팎)을 지울 만큼 길게.
SMOOTH_LEN = 160
SMOOTH_PASS = 3
# 가장자리 페더(가우시안 반지름, px). 0 이면 칼같은 경계.
FEATHER = 1.6
SS = 4               # 슈퍼샘플링 배율


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def felt_binary(im):
    """초록 펠트 픽셀(장면의 나무·등잔과 구분). room.png 기준 8비트 L 마스크."""
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    out = Image.new('L', (w, h), 0)
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if g > 40 and g > r * 1.25 and g > b * 1.3 and r < 95:
                op[x, y] = 255
    return out


def largest_component(mask):
    """가장 큰 연결 성분만 남긴다(선반 위 초록 병 같은 잡음 제거)."""
    w, h = mask.size
    px = mask.load()
    seen = bytearray(w * h)
    best = []
    for sy in range(h):
        for sx in range(w):
            if seen[sy * w + sx] or px[sx, sy] < 128:
                continue
            comp = []
            q = deque([(sx, sy)])
            seen[sy * w + sx] = 1
            while q:
                x, y = q.popleft()
                comp.append((x, y))
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        j = ny * w + nx
                        if not seen[j] and px[nx, ny] >= 128:
                            seen[j] = 1
                            q.append((nx, ny))
            if len(comp) > len(best):
                best = comp
    out = Image.new('L', (w, h), 0)
    op = out.load()
    for x, y in best:
        op[x, y] = 255
    return out


def fill_holes(mask):
    """펠트 위에 그려진 카드·칩 때문에 생긴 구멍을 메운다."""
    w, h = mask.size
    px = mask.load()
    outside = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not outside[y * w + x] and px[x, y] < 128:
                outside[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not outside[y * w + x] and px[x, y] < 128:
                outside[y * w + x] = 1
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not outside[ny * w + nx] and px[nx, ny] < 128:
                outside[ny * w + nx] = 1
                q.append((nx, ny))
    out = Image.new('L', (w, h), 0)
    op = out.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] >= 128 or not outside[y * w + x]:
                op[x, y] = 255
    return out


def trace_contour(mask):
    """마스크 외곽을 시계 방향으로 한 바퀴 따라가 좌표 목록을 만든다(무어 이웃 추적)."""
    w, h = mask.size
    px = mask.load()
    # 시작점: 가장 위쪽 행에서 가장 왼쪽 펠트 픽셀
    start = None
    for y in range(h):
        for x in range(w):
            if px[x, y] >= 128:
                start = (x, y)
                break
        if start:
            break
    if not start:
        sys.exit('펠트를 찾지 못했습니다: %s' % ROOM)
    nbr = [(-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1)]
    contour = [start]
    prev_dir = 6                      # 오른쪽 위에서 시작(바깥으로 나가지 않게)
    cur = start
    for _ in range(w * h):
        found = None
        for k in range(8):
            d = (prev_dir + 6 + k) % 8   # 오른쪽(바깥) 방향부터 훑는다
            dx, dy = nbr[d]
            nx, ny = cur[0] + dx, cur[1] + dy
            if 0 <= nx < w and 0 <= ny < h and px[nx, ny] >= 128:
                found = (nx, ny)
                prev_dir = d
                break
        if not found or found == start:
            break
        contour.append(found)
        cur = found
    return contour


def resample(pts, step=1.0):
    """호 길이가 일정하도록 다시 표본화한다(닫힌 곡선)."""
    import math
    n = len(pts)
    seg = []
    total = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        d = math.hypot(x1 - x0, y1 - y0)
        seg.append(d)
        total += d
    out = []
    target = 0.0
    acc = 0.0
    i = 0
    while target < total:
        while acc + seg[i] < target:
            acc += seg[i]
            i = (i + 1) % n
        t = (target - acc) / seg[i] if seg[i] else 0.0
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        target += step
    return out


def smooth(pts, window, passes):
    """닫힌 곡선을 호 길이 방향 이동 평균으로 매끄럽게."""
    n = len(pts)
    k = max(1, int(window) // 2)
    wts = [k + 1 - abs(j) for j in range(-k, k + 1)]
    tot = sum(wts)
    for _ in range(passes):
        out = []
        for i in range(n):
            sx = sy = 0.0
            for j, wt in enumerate(wts):
                x, y = pts[(i + j - k) % n]
                sx += x * wt
                sy += y * wt
            out.append((sx / tot, sy / tot))
        pts = out
    return pts


def offset_out(pts, d):
    """닫힌 곡선을 바깥(무게중심 반대쪽)으로 d px 민다."""
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    out = []
    for x, y in pts:
        vx, vy = x - cx, y - cy
        L = (vx * vx + vy * vy) ** 0.5 or 1.0
        out.append((x + vx / L * d, y + vy / L * d))
    return out


def build():
    if not os.path.exists(ROOM):
        sys.exit('room.png 가 없습니다: %s' % ROOM)
    im = Image.open(ROOM)
    im.load()
    size = im.size
    w, h = size
    felt = largest_component(felt_binary(im))
    felt = fill_holes(felt)
    if DILATE:
        felt = felt.filter(ImageFilter.MaxFilter(DILATE * 2 + 1))
    contour = trace_contour(felt)
    pts = resample(contour, 1.0)
    pts = smooth(pts, SMOOTH_LEN, SMOOTH_PASS)
    if PAD:
        pts = offset_out(pts, PAD)
    big = Image.new('L', (w * SS, h * SS), 0)
    ImageDraw.Draw(big).polygon([(x * SS, y * SS) for x, y in pts], fill=255)
    cov = big.resize((w, h), Image.LANCZOS)
    if FEATHER:
        cov = cov.filter(ImageFilter.GaussianBlur(FEATHER))
    alpha = cov.point(lambda v: 255 - v)
    out = Image.new('RGBA', size, (0, 0, 0, 255))
    out.putalpha(alpha)
    out.save(MASK, 'PNG', optimize=True)
    with open(SRC_SHA, 'w', encoding='utf-8') as f:
        f.write(sha(ROOM) + '\n')

    covered = alpha.histogram()[0]
    hidden = alpha.point(lambda v: 255 if v < 128 else 0)
    bbox = hidden.getbbox()
    px = alpha.load()
    max_jump = 0
    for y in range(bbox[1], bbox[3]):
        prev = px[bbox[0], y]
        for x in range(bbox[0] + 1, bbox[2]):
            v = px[x, y]
            if abs(v - prev) > max_jump:
                max_jump = abs(v - prev)
            prev = v
    return {'mask': os.path.relpath(MASK, ROOT), 'size': size,
            'hidden_px': covered, 'felt_bbox': bbox,
            'felt_pct': [round(bbox[0] / size[0] * 100, 1), round(bbox[1] / size[1] * 100, 1),
                         round(bbox[2] / size[0] * 100, 1), round(bbox[3] / size[1] * 100, 1)],
            'contour_px': len(contour), 'max_alpha_jump_per_px': max_jump,
            'feather': FEATHER, 'pad': PAD, 'dilate': DILATE}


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
