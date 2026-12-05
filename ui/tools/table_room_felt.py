#!/usr/bin/env python3
"""펠트(초록 천)의 얼룩·조명 자국을 지우고 은은한 타원 그라데이션만 남긴다.

1) 초록 펠트를 가운데에서 flood fill 로 딴다(레일·캐릭터는 안 들어온다).
2) 펠트 안에서만 계산한 흐림(S)으로 국소 밝기장을 만들고,
   펠트 중심 기준 정규화 반지름별 '중앙값'으로 만든 매끈한 타원 프로파일을 목표로 삼는다.
   각도 방향으로 중앙값을 내므로 얼룩(국소 밝기 이상)은 사라지고 조명 그라데이션만 남는다.
3) 픽셀 = RGB * (목표밝기 / 현재밝기). 결(고주파 질감)은 그대로 유지된다.
4) 원본 팔레트로 다시 양자화해 픽셀아트 색을 유지한다.
"""
import sys
from collections import deque

import numpy as np
from PIL import Image


def felt_mask(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = (g > r + 15) & (g > b + 15) & (g > 45)
    h, w = m.shape
    seed = (h // 2, w // 2)
    while not m[seed]:
        seed = (seed[0], seed[1] + 1)
    seen = np.zeros_like(m)
    dq = deque([seed])
    seen[seed] = True
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True
                dq.append((yy, xx))
    return seen


def box_masked(vals, weight, k):
    """가중치(마스크) 안에서만 평균낸 박스 흐림."""
    pv = np.pad(vals * weight, ((k // 2, k // 2), (k // 2, k // 2)), mode='edge')
    pw = np.pad(weight, ((k // 2, k // 2), (k // 2, k // 2)), mode='edge')
    def box(x):
        cs = np.cumsum(np.cumsum(x, 0), 1)
        cs = np.pad(cs, ((1, 0), (1, 0)))
        return cs[k:, k:] - cs[:-k, k:] - cs[k:, :-k] + cs[:-k, :-k]
    num, den = box(pv), box(pw)
    return np.where(den > 0, num / np.maximum(den, 1e-6), 0.0), den


def main():
    src, out = sys.argv[1], sys.argv[2]
    im = Image.open(src)
    palette_img = im.quantize(colors=256) if im.mode != 'P' else None
    a = np.asarray(im.convert('RGB')).astype(np.float64)
    h, w = a.shape[:2]
    fm = felt_mask(a)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]

    # 펠트 가장자리 4px 는 레일 그림자·안티에일리어싱이 섞여 있으니 뺀다
    k = 31
    S, den = box_masked(lum, fm.astype(float), k)
    ys, xs = np.nonzero(fm)
    cy, cx = ys.mean(), xs.mean()
    ay, ax = (ys.max() - ys.min()) / 2.0, (xs.max() - xs.min()) / 2.0

    rr = np.sqrt(((np.arange(h)[:, None] - cy) / ay) ** 2 + ((np.arange(w)[None, :] - cx) / ax) ** 2)
    # 반지름 0~1.05 를 22칸으로 나눠 중앙값 → 매끈한 타원 프로파일
    bins = np.linspace(0.0, 1.05, 23)
    prof = []
    for i in range(len(bins) - 1):
        sel = fm & (rr >= bins[i]) & (rr < bins[i + 1])
        prof.append(np.median(S[sel]) if sel.sum() > 500 else np.nan)
    prof = np.array(prof)
    good = ~np.isnan(prof)
    prof = np.interp(np.arange(len(prof)), np.nonzero(good)[0], prof[good])
    # 살짝만 부드럽게(3칸 이동평균)
    prof = np.convolve(np.pad(prof, 1, mode='edge'), np.ones(3) / 3.0, mode='valid')
    target = np.interp(rr, (bins[:-1] + bins[1:]) / 2.0, prof)

    ratio = np.clip(target / np.maximum(S, 1e-6), 0.80, 1.25)
    # 혹시라도 S 가 비어 있는 곳은 1
    ratio = np.where(S > 1, ratio, 1.0)
    tgt_lum = S * ratio
    scale = np.clip(target / np.maximum(S, 1e-6), 0.80, 1.25)
    scale = np.where(S > 1, scale, 1.0)

    b = a * scale[..., None]
    b = np.clip(b, 0, 255)
    # 펠트 밖은 원본 그대로
    out_rgb = np.where(fm[..., None], b, a)

    res = Image.fromarray(np.rint(out_rgb).astype(np.uint8))
    # 원본 팔레트(색감)로 양자화: 픽셀아트 색을 유지한다
    pal = Image.open(src).convert('RGB').quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    q = res.quantize(palette=pal, dither=Image.Dither.NONE)
    q.save(out, optimize=True)
    print('felt flatten', src, '->', out, 'profile', np.round(prof, 1))


if __name__ == '__main__':
    main()
