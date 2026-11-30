#!/usr/bin/env python3
"""카드 앞면의 모서리 인덱스(랭크+작은 문양)와 중앙 문양이 겹치지 않는지 검사한다.

  python3 ui/tools/verify_card_layout.py

2026-12-01 사진: 좌석 mini 카드(9♥·A♥)와 보드 카드(K♥·6♦)에서 모서리 아래 작은 문양이
중앙 큰 문양에 붙어 하트가 두 개 겹쳐 보였다. 원인은 CSS 의 모서리 여백이 3px/2px 고정이고
중앙 문양이 카드 폭의 44% 라, 카드가 작을수록 두 상자가 겹치는 것이다.

이 검사는 style.css/theme.css 에서 **실제 값을 읽어** 카드 크기별로 두 상자의 사각형이
겹치는지 계산한다(브라우저 레이아웃 없이). 글자 폭은 보수적으로 잡는다(랭크 0.80em,
문양 글리프 0.95em). 겹치면 실패한다.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CSS = os.path.join(ROOT, 'ui', 'web', 'style.css')
THEME = os.path.join(ROOT, 'ui', 'web', 'theme.css')

# 글자 폭/높이 보수값(em). 실제 기기 글꼴은 이보다 좁다.
RANK_EM = 0.80
SUIT_EM = 0.95
LINE_EM = 1.0            # .card 는 line-height: 1

fail = []


def ok(name, detail=''):
    print('  ok   %s%s' % (name, (' — ' + detail) if detail else ''))


def bad(name, detail=''):
    print('  FAIL %s%s' % (name, (' — ' + detail) if detail else ''))
    fail.append(name)


def read(path):
    with open(path, encoding='utf-8') as fp:
        return fp.read()


def num(pat, text, what, default=None):
    m = re.search(pat, text, re.S)
    if not m:
        if default is not None:
            return default
        raise SystemExit('검사 불가: style.css 에서 %s 를 찾지 못했습니다' % what)
    return float(m.group(1))


def rule(text, selector):
    """ selector 의 선언 블록 본문. 첫 번째 매칭만."""
    pat = re.escape(selector) + r'\s*\{([^}]*)\}'
    m = re.search(pat, text)
    return m.group(1) if m else None


def px_or_var(body, prop, var_value=None):
    m = re.search(prop + r'\s*:\s*([^;]+)', body or '')
    if not m:
        return None
    raw = m.group(1).strip()
    if var_value is not None and 'var(' in raw:
        return var_value
    m2 = re.match(r'(-?[\d.]+)px', raw)
    return float(m2.group(1)) if m2 else None


def main():
    css = read(CSS)
    theme = read(THEME)
    root = rule(css, ':root')
    if root is None:
        raise SystemExit('검사 불가: style.css 의 :root 를 찾지 못했습니다')

    base_w = px_or_var(root, '--card-w')
    base_h = px_or_var(root, '--card-h')
    if not base_w or not base_h:
        raise SystemExit('검사 불가: --card-w/--card-h 를 읽지 못했습니다')

    # ---- CSS 값 ----
    ix_body = rule(css, '.card .ix')
    tl_body = rule(css, '.card .ix.tl')
    i_body = rule(css, '.card .ix i')
    pip_body = rule(css, '.card .pip')
    hero_pip_body = rule(css, '#herocards .hero-slot .card .pip')
    mini_body = rule(css, '.card.mini')
    mini_ix_body = rule(css, '.card.mini .ix')
    mini_i_body = rule(css, '.card.mini .ix i')
    mini_pip_body = rule(css, '.card.mini .pip')
    reveal_body = rule(css, '.pod .backs.reveal .flip > .card')

    for body, name in ((ix_body, '.card .ix'), (tl_body, '.card .ix.tl'),
                       (pip_body, '.card .pip'), (mini_body, '.card.mini'),
                       (mini_pip_body, '.card.mini .pip')):
        if body is None:
            raise SystemExit('검사 불가: %s 규칙을 찾지 못했습니다' % name)

    ix_font_ratio = num(r'font-size\s*:\s*calc\(var\(--card-w\)\s*\*\s*([\d.]+)\)',
                        ix_body, '.card .ix font-size')
    left_ratio = num(r'left\s*:\s*calc\(var\(--card-w\)\s*\*\s*([\d.]+)\)',
                     tl_body, '.card .ix.tl left')
    top_ratio = num(r'top\s*:\s*calc\(var\(--card-h\)\s*\*\s*([\d.]+)\)',
                    tl_body, '.card .ix.tl top')
    gap_px = num(r'gap\s*:\s*([\d.]+)px', ix_body, '.card .ix gap', default=0.0)
    suit_ratio = num(r'font-size\s*:\s*([\d.]+)em', i_body or '', '.card .ix i font-size',
                     default=0.0) if i_body else 0.0
    pip_pct = num(r'width\s*:\s*([\d.]+)%', pip_body, '.card .pip width') / 100.0
    hero_pip_pct = (num(r'width\s*:\s*([\d.]+)%', hero_pip_body, '히어로 pip width') / 100.0
                    if hero_pip_body else pip_pct)
    mini_pip_pct = num(r'width\s*:\s*([\d.]+)%', mini_pip_body,
                       '.card.mini .pip width') / 100.0
    mini_ix_font = num(r'font-size\s*:\s*([\d.]+)px', mini_ix_body or '',
                       '.card.mini .ix font-size', default=0.0) if mini_ix_body else 0.0
    mini_suit = mini_i_body is not None and 'display' not in mini_i_body
    reveal_w = px_or_var(reveal_body or '', '--card-w')
    reveal_h = px_or_var(reveal_body or '', '--card-h')
    narrow = re.search(
        r'@media\s*\(max-width:359px\)\s*\{.*?#board\s+\.card\s*\{\s*--card-w\s*:\s*([\d.]+)px\s*;'
        r'\s*--card-h\s*:\s*([\d.]+)px', theme, re.S)
    hero_rule = rule(css, '#herocards')
    hero_w = px_or_var(hero_rule or '', '--hero-card-w')
    hero_h = px_or_var(hero_rule or '', '--hero-card-h')

    cases = [
        ('보드 카드(기본)', base_w, base_h, ix_font_ratio * base_w, suit_ratio, pip_pct, True),
    ]
    if reveal_w and reveal_h:
        cases.append(('쇼다운 공개 카드', reveal_w, reveal_h,
                      ix_font_ratio * reveal_w, suit_ratio, pip_pct, True))
    if narrow:
        w, h = float(narrow.group(1)), float(narrow.group(2))
        cases.append(('좁은 화면 보드 카드', w, h, ix_font_ratio * w, suit_ratio, pip_pct, True))
    if hero_w and hero_h:
        cases.append(('히어로 카드', hero_w, hero_h,
                      ix_font_ratio * hero_w, suit_ratio, hero_pip_pct, True))
    cases.append(('좌석 mini 카드', base_w and 24.0, 34.0,
                  mini_ix_font, suit_ratio if mini_suit else 0.0, mini_pip_pct, False))

    print('카드 레이아웃 검사 — 모서리 인덱스 vs 중앙 문양 (겹치면 실패)')
    print('  규칙: 모서리 left %.3f·w, top %.3f·h / ix %.3f·w / 중앙 %.0f%% (히어로 %.0f%%, mini %.0f%%)'
          % (left_ratio, top_ratio, ix_font_ratio, pip_pct * 100,
             hero_pip_pct * 100, mini_pip_pct * 100))
    for name, w, h, ix_font, suit_font, pip_pct_use, has_br in cases:
        left = left_ratio * w
        top = top_ratio * h
        # 랭크는 최대 두 글자(예: 10)까지 허용해 계산한다.
        rank_w = 2 * RANK_EM * ix_font
        suit_w = SUIT_EM * suit_font * ix_font if suit_font else 0.0
        block_w = max(rank_w, suit_w)
        block_h = LINE_EM * ix_font + (gap_px + LINE_EM * suit_font * ix_font if suit_font else 0.0)
        side = min(pip_pct_use * w, pip_pct_use * h)
        pip_l, pip_r = (w - side) / 2, (w + side) / 2
        pip_t, pip_b = (h - side) / 2, (h + side) / 2

        def overlaps(bx0, by0, bx1, by1):
            return bx0 < pip_r and bx1 > pip_l and by0 < pip_b and by1 > pip_t

        tl = overlaps(left, top, left + block_w, top + block_h)
        detail = ('%.0fx%.0f  모서리 %.1f..%.1f x %.1f..%.1f  중앙 %.1f..%.1f x %.1f..%.1f'
                  % (w, h, left, left + block_w, top, top + block_h,
                     pip_l, pip_r, pip_t, pip_b))
        if tl:
            bad(name + ' 좌상 모서리', detail)
        else:
            gap = max(pip_l - (left + block_w), pip_t - (top + block_h))
            ok(name + ' 좌상 모서리', '가로/세로 여유 %.1fpx+ · %s' % (gap, detail))
        if has_br:
            bl = overlaps(w - left - block_w, h - top - block_h, w - left, h - top)
            if bl:
                bad(name + ' 우하 모서리', detail)
            else:
                ok(name + ' 우하 모서리')

    # mini 는 모서리 작은 문양을 숨긴다(24px 에서는 랭크+큰 문양만).
    print()
    if mini_i_body is not None and 'display' in mini_i_body and 'none' in mini_i_body:
        ok('mini 모서리 작은 문양 숨김')
    else:
        bad('mini 모서리 작은 문양 숨김', '.card.mini .ix i { display: none } 이 없다')

    print()
    if fail:
        print('CARD LAYOUT FAIL: %d' % len(fail))
        return 1
    print('CARD LAYOUT OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
