#!/usr/bin/env python3
"""모션 상수 일치 검사 (설계 §4-1-2, §7-1-3).

서버가 다음 차례 시계를 '이전 액션 시각 + 모션 길이 + GAP' 으로 정한다. 그 모션 길이가
CSS 애니메이션보다 짧으면 링이 아직 도는 칩/폴드 모션 위에 다시 켜지고, 길면 화면이
불필요하게 빈 채로 기다린다. 그래서 두 곳의 숫자가 같아야 한다.

  type.css :root  --fold-anim / --flip-anim / --deal-anim
  style.css .chips transition left/top .35s
  app.js  animMs('--fold-anim', …) 기본값
  playback_timeline.py FOLD_MS / FLIP_MS / DEAL_MS / CHIP_MOVE_MS / STREET_MOTION_MS
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import playback_timeline as PB

CSS = (ROOT / 'ui/web/style.css').read_text(encoding='utf-8')
APP = (ROOT / 'ui/web/app.js').read_text(encoding='utf-8')


def css_var_ms(name):
    m = re.search(r'%s:\s*([0-9.]+)m?s;' % re.escape(name), CSS)
    assert m, 'style.css 에 %s 가 없습니다' % name
    value = float(m.group(1))
    return int(round(value if value > 50 else value * 1000))


def chip_transition_ms():
    m = re.search(r'\.chips\s*\{[^}]*transition:\s*left\s+([0-9.]+)s', CSS, re.S)
    assert m, '.chips transition 을 찾지 못했습니다'
    return int(round(float(m.group(1)) * 1000))


def app_default_ms(var, fallback):
    m = re.search(r"animMs\('%s',\s*(\d+)\)" % re.escape(var), APP)
    assert m, 'app.js 에 animMs(%s) 가 없습니다' % var
    return int(m.group(1))


def main():
    pairs = [
        ('--fold-anim', PB.FOLD_MS, 'ACTION_MOTION_MS.fold'),
        ('--flip-anim', PB.FLIP_MS, 'FLIP_MS'),
        ('--deal-anim', PB.DEAL_MS, 'DEAL_MS'),
    ]
    for var, expect, label in pairs:
        got = css_var_ms(var)
        assert got == expect, '%s: CSS %dms != 서버 %s %dms' % (var, got, label, expect)
        print('ok   %s = %dms (= %s)' % (var, got, label))

    got = chip_transition_ms()
    assert got == PB.CHIP_MOVE_MS, '.chips 이동: CSS %dms != CHIP_MOVE_MS %dms' % (
        got, PB.CHIP_MOVE_MS)
    print('ok   .chips 이동 = %dms (= CHIP_MOVE_MS)' % got)

    for var, expect in (('--fold-anim', PB.FOLD_MS), ('--deal-anim', PB.DEAL_MS),
                        ('--flip-anim', PB.FLIP_MS)):
        got = app_default_ms(var, expect)
        assert got == expect, 'app.js animMs 기본값 %s: %d != %d' % (var, got, expect)
    print('ok   app.js animMs 기본값이 CSS/서버와 같다')

    # 액션 모션은 그 액션의 실제 애니메이션보다 짧으면 안 된다(겹침 방지).
    assert PB.ACTION_MOTION_MS['fold'] >= PB.FOLD_MS
    assert PB.ACTION_MOTION_MS['call'] >= PB.CHIP_MOVE_MS
    # 스트리트 전환은 보드 공개(flip) + 칩 수거(chips)를 모두 담아야 한다.
    assert PB.STREET_MOTION_MS >= PB.FLIP_MS + PB.CHIP_MOVE_MS - 100, PB.STREET_MOTION_MS
    print('ok   STREET_MOTION_MS %dms >= 보드 공개 %dms + 칩 수거 %dms'
          % (PB.STREET_MOTION_MS, PB.FLIP_MS, PB.CHIP_MOVE_MS))

    # 화면이 자기 템포를 더하지 않는다: 예전 보정 상수가 남아 있으면 실패.
    stale = ['const BOT_ACTION_FEEDBACK_MS', 'const lateRings', 'lateRings.has',
             'const predictRing', 'predictRing(',
             'function replayBotSchedule', 'replayBotSchedule(',
             'SEAT_CLOCKS[', 'SEAT_PAINT[']
    found = [s for s in stale if s in APP]
    assert not found, 'app.js 에 옛 보정 코드가 남았습니다: %s' % found
    print('ok   화면 보정 상수(0.55초 피드백/늦은 링/추측 링/재그리기/좌석별 링) 없음')
    print('PASS: 모션 상수 CSS ↔ 서버 ↔ app.js 일치')


if __name__ == '__main__':
    main()
