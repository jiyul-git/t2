#!/usr/bin/env python3
"""chromium_screen_verify.py 가 남긴 frames.json/result.json 을 수치로 분석한다.

  python3 playtest/chromium_analyze.py <결과 폴더> [--json]

② 좌석 링이 켜지는 순간 실행 중이던 모션(칩·폴드·말풍선·카드) 애니메이션
③ 히어로 기본 시계 → 타임뱅크 전환(텍스트·호 비율)
① 대기 관전 진행(보드·팟 변화)과 착석 전환
④ 카드 모서리 인덱스 vs 중앙 문양 교차 면적
"""
import json
import pathlib
import sys

MOTION_HINTS = ('t:left', 't:top', 't:opacity', 't:transform', 'a:foldout', 'a:pop', 'a:deal',
                'a:flipcard', 'a:dealin', 'a:sh1', 'a:sh3')


def load(folder):
    folder = pathlib.Path(folder)
    frames = json.loads((folder / 'frames.json').read_text())
    result = json.loads((folder / 'result.json').read_text())
    return frames, result


def rings_by_seat(frames):
    """좌석별 '링이 처음 나타난 시각' 목록. 연속 구간이 끊기면 새 이벤트."""
    events = []
    prev = {}
    for f in frames:
        if 'err' in f:
            continue
        cur = {}
        for slot, num, cls, dash, on in (f.get('rings') or []):
            if cls is None:            # .actclock 요소가 없으면 링이 아니다(값은 null)
                continue
            cur[slot] = (num, cls, dash)
        for slot, val in cur.items():
            before = prev.get(slot)
            if before is None:
                events.append({'t': f['w'], 'seat': slot, 'num': val[0], 'dash': val[2],
                               'cls': val[1]})
        prev = cur
    return events


def anim_windows(frames):
    """애니메이션 구간(시작·끝·대상)의 합집합. 대상이 같은 것끼리 이어 붙인다."""
    seen = {}
    for f in frames:
        for slot, name, start, end, cls in (f.get('anim') or []):
            if start is None or end is None:
                continue
            key = (slot, name, cls, start, end)
            seen[key] = max(seen.get(key, 0), 1)
    out = []
    for (slot, name, cls, start, end), _ in seen.items():
        out.append({'slot': slot, 'name': name, 'start': start, 'end': end, 'cls': cls})
    out.sort(key=lambda a: a['start'])
    return out


def analyze_rings(frames):
    rings = rings_by_seat(frames)
    anims = anim_windows(frames)
    motion = [a for a in anims if a['name'] in MOTION_HINTS or 'chips' in a['cls']
              or 'backs' in a['cls'] or 'card' in a['cls'] or 'bubble' in a['cls']]
    rows = []
    for r in rings:
        running = [a for a in motion if a['start'] - 30 <= r['t'] <= a['end'] + 30]
        fresh = [a for a in motion if a['start'] <= r['t'] and a['end'] > r['t'] + 20]
        # 이 링보다 앞서 시작한 모션 중 가장 늦게 끝난 것과의 간격(양수면 모션이 먼저 끝났다)
        before = [a for a in motion if a['start'] < r['t']]
        last_end = max((a['end'] for a in before), default=None)
        rows.append({'seat': r['seat'], 't_ms': round(r['t']), 'num': r['num'],
                     'gap_after_last_motion_ms': (None if last_end is None else round(r['t'] - last_end)),
                     'active_motions': [{'slot': a['slot'], 'name': a['name'],
                                         'end_minus_ring': round(a['end'] - r['t'])} for a in running],
                     'still_running_after_ring': len(fresh)})
    gaps = [r['gap_after_last_motion_ms'] for r in rows if r['gap_after_last_motion_ms'] is not None]
    return {'ring_events': len(rows), 'violations': [r for r in rows if r['still_running_after_ring']],
            'min_gap_after_motion_ms': min(gaps) if gaps else None,
            'median_gap_after_motion_ms': (sorted(gaps)[len(gaps) // 2] if gaps else None),
            'rows': rows, 'motion_windows': len(motion)}


def analyze_hero_clock(result):
    item = (result.get('items') or {}).get('3_hero_base_to_bank') or {}
    samples = item.get('samples') or []
    seq = []
    for s in samples:
        txt = s.get('text')
        if txt is None:
            continue
        if not seq or seq[-1]['text'] != txt or seq[-1]['cls'] != s.get('cls'):
            seq.append(s)
    trans = item.get('transition')
    return {'seen_bank': item.get('seen_bank'), 'transition': trans,
            'text_sequence': seq[-25:], 'first': seq[0] if seq else None,
            'bank_frames': [s for s in samples if 'TIME BANK' in (s.get('text') or '')][:6]}


def analyze_cards(result):
    item = (result.get('items') or {}).get('2_play') or {}
    unique = item.get('card_unique') or []
    worst = []
    sizes = {}
    for sample in unique:
        for c in sample:
            sizes.setdefault('%sx%s' % (c['w'], c['h']), 0)
            sizes['%sx%s' % (c['w'], c['h'])] += 1
            if (c.get('overlapTL') or 0) > 0.5 or (c.get('overlapBR') or 0) > 0.5:
                worst.append(c)
    codes = sorted({c['code'] for sample in unique for c in sample})
    return {'distinct_cards_seen': len(codes), 'codes_sample': codes[:20],
            'card_sizes': sizes, 'overlap_cases': worst,
            'total_card_observations': sum(len(s) for s in unique)}


def analyze_wait(frames, result):
    item = (result.get('items') or {}).get('1_wait_spectate') or {}
    # 대기 띠가 떠 있는 동안 보드·팟·좌석 스택이 바뀐 시각
    events = []
    prev = None
    for f in frames:
        if not f.get('band'):
            continue
        key = (tuple(f.get('board') or []), f.get('pot'))
        if key != prev:
            events.append({'t_ms': round(f['w']), 'board': key[0], 'pot': key[1]})
            prev = key
    return {'wait_report': {k: item.get(k) for k in ('wait_seen', 'seated', 'seconds',
                                                     'first_band', 'frames')},
            'transitions': item.get('transitions'), 'spectate_events': events[:40],
            'spectate_event_count': len(events)}


def main():
    folder = pathlib.Path(sys.argv[1])
    frames, result = load(folder)
    out = {
        'mode': result.get('mode'),
        'console_errors': result.get('console_errors'),
        'frames': len(frames),
        'rings': analyze_rings(frames),
        'hero_clock': analyze_hero_clock(result),
        'cards': analyze_cards(result),
        'wait': analyze_wait(frames, result),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
