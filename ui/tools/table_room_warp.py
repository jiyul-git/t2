#!/usr/bin/env python3
"""room.png v11 -> v12: 테이블 아래쪽을 위로 줄이는 세로 압축(결정적 픽셀 작업).

가운데(펠트 중심)보다 아래쪽을 세로로만 kk 배로 압축한다. 위쪽 벽·선반·먼 자리
캐릭터는 y0 위라 그대로 두고, y0~y1 에서 완만하게 압축률이 붙는다.
압축이 끝난 아래쪽 빈 바닥은 마지막 나무 바닥 띠를 이어 붙여 채운다.
"""
import sys
import numpy as np
from PIL import Image

SRC = sys.argv[1] if len(sys.argv) > 1 else 'work/v12/room_v11_base.png'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'work/v12/warp.png'
KK = float(sys.argv[3]) if len(sys.argv) > 3 else 0.88      # 아래쪽 압축 배율
Y0 = float(sys.argv[4]) if len(sys.argv) > 4 else 620.0     # 압축 시작 행
Y1 = float(sys.argv[5]) if len(sys.argv) > 5 else 900.0     # 압축이 꽉 붙는 행

im = Image.open(SRC).convert('RGB')
W, H = im.size
a = np.asarray(im)

# 행마다의 세로 배율: 1 -> kk (Y0~Y1 사이 선형)
ys = np.arange(H, dtype=np.float64)
scale = np.ones(H)
for y in range(H):
    if y <= Y0:
        scale[y] = 1.0
    elif y < Y1:
        scale[y] = 1.0 + (KK - 1.0) * (y - Y0) / (Y1 - Y0)
    else:
        scale[y] = KK

# 누적 변위(연속 근사): f(y) = sum scale
fsrc = np.concatenate([[0.0], np.cumsum(scale)[:-1]])
# 목적 행 -> 원본 행 (역매핑, 선형 보간 인덱스)
dst = np.arange(H, dtype=np.float64)
src_idx = np.interp(dst, fsrc, ys)
src_rows = np.clip(np.rint(src_idx).astype(int), 0, H - 1)

out = a[src_rows]
last = int(np.count_nonzero(src_idx <= H - 1))  # 실제로 채워진 마지막 행
# 남은 아래쪽은 마지막 나무 바닥 띠를 반복해 채운다(이미지 맨 아래 어두운 바닥).
filled = int(np.floor(fsrc[-1]))
band = out[max(0, filled - 70):filled].copy()
if len(band):
    reps = (H - filled) // len(band) + 1
    tail = np.vstack([band] * reps)[:H - filled]
    out[filled:] = tail

Image.fromarray(out).save(OUT)
print('warp', SRC, '->', OUT, 'kk', KK, 'filled_from', filled, 'of', H,
      'felt_center_y_px', round(Y0 + (853 - Y0) * ((1 + KK) / 2) if False else 0))
