#!/usr/bin/env python3
"""입장 테이블 예약 검증(scheduled_runtime._reserve).

1. 입장 요청 직후 첫 계산에서 앉을 테이블이 정해진다(admission_reserve).
2. 실제 좌석은 여전히 그 테이블의 핸드가 끝나는 경계, 입장 가능 시각 이후에만 배정된다
   (예약했다고 과거 핸드의 블라인드·인원 수에 끼지 않는다).
3. 배정되면 예약이 지워진다.
4. 예약한 테이블이 깨지거나 가득 차면 다른 테이블로 다시 예약된다(있을 때).
"""
import copy
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('T2_TELEMETRY', '0')

import formats as FM
import scheduled_runtime as SR
from tournament_store import active_seconds


def make_event(bots):
    fmt = FM.get('standard')
    from table import BLINDS
    rules = dict(fmt='standard', minute=0, buyin=1000, bot_entries=bots, late_minutes=60,
                 max_reentries=2, name=fmt['name'], seats=9, max_entries=1000,
                 start_stack=int(fmt['start_bb']) * int(BLINDS[0][2]),
                 level_minutes=FM.level_minutes('standard'), itm_frac=fmt['itm_frac'],
                 payout_flat=fmt['payout_flat'], reentry=True, seed=12345,
                 field_backend='real')
    return {'id': 'standard:0', 'starts_at': 0.0, 'closes_at': 3600.0, 'closed': 0,
            'finished': 0, 'rules': rules, 'state': None, 'entries': [],
            'enter_requested': False, 'enter_requested_at': None, 'revision': 0}


def step(ev, target, budget=18):
    out = SR.advance(ev, target, budget=budget, parallel=False)
    ev['state'] = out['state']
    for e in ev['entries']:
        pid = out['assignments'].get(e['entry_no'])
        if pid is not None:
            e['pid'] = pid
            e['status'] = 'playing'
    return out


def verify():
    ev = make_event(int(os.environ.get('T2_VERIFY_RESERVE_BOTS', '20')))
    step(ev, 120.0)
    assert not ev['state'].get('admission_reserve'), 'no reservation before any request'

    created = 150.0
    ev['entries'].append({'entry_no': 1, 'created_at': created, 'status': 'waiting',
                          'pid': None, 'rank': None, 'payout': None})
    ev['enter_requested'] = True
    ev['enter_requested_at'] = created
    bg = float(ev['state'].get('background_seconds') or 0)
    # 목표 시각을 올리지 않은 첫 계산에서도 예약은 바로 생긴다.
    step(ev, bg, budget=1)
    res = ev['state'].get('admission_reserve') or {}
    assert '1' in res, 'reservation right after the entry request: %r' % res
    first = int(res['1']['table'])
    tables = ev['state']['field']['tables']
    assert str(first) in tables, 'reserved an existing table'

    eligible = active_seconds(created)
    target = bg
    seated_at = None
    reserved_seen = {first}
    while ev['entries'][0]['pid'] is None:
        target += 30.0
        assert target < 2000, 'entry was never seated'
        step(ev, target)
        cur = (ev['state'].get('admission_reserve') or {}).get('1')
        if cur:
            reserved_seen.add(int(cur['table']))
    pid = ev['entries'][0]['pid']
    fd = ev['state']['field']
    p = fd['players'][str(pid)]
    seated_at = float(fd['tables'][str(p['table'])].get('vclock_seconds', 0) or 0)
    assert int(p['table']) in reserved_seen, (
        'seated at a reserved table: %s not in %s' % (p['table'], sorted(reserved_seen)))
    assert seated_at >= eligible - 1e-6, 'seated no earlier than eligible (%s < %s)' % (
        seated_at, eligible)
    assert p['stack'] == ev['rules']['start_stack'], 'no blinds were taken before seating'
    assert '1' not in (ev['state'].get('admission_reserve') or {}), 'reservation cleared'
    print('PASS admission reserve: reserved table %s at request, seated at table %s '
          '(t=%.1f >= eligible %.1f), reservations seen %s' % (
              first, p['table'], seated_at, eligible, sorted(reserved_seen)))


if __name__ == '__main__':
    verify()
