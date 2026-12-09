#!/usr/bin/env python3
"""15일 테스트 계획표 생성 → plan/schedule.json
게시 시간(묶음별 2개 시간대), 컬러 4종 × 요약 3종, CTA 2종, 캡션 2종, 해시태그 2종을 고르게 섞는다."""
import json, sys, datetime as dt
from collections import Counter

START = sys.argv[1] if len(sys.argv) > 1 else '2026-12-10'
DAYS = 15
TIMES = {'아침': ['07:30', '08:30'], '점심': ['12:10', '13:10'], '저녁': ['19:00', '21:30']}
THEMES = ['olive', 'navy', 'terra', 'mono']
STYLES = ['list', 'qa', 'number']

def build(start, ndays=DAYS):
    s = dt.date.fromisoformat(start)
    days, k = [], 0
    for d in range(ndays):
        date = s + dt.timedelta(days=d)
        pick = {'아침': d % 2, '점심': (d + 1) % 2, '저녁': (d // 2) % 2}
        slots = []
        for j, (band, opts) in enumerate(TIMES.items()):
            slots.append({
                'slot': j + 1, 'band': band, 'time': opts[pick[band]],
                'theme': THEMES[k % 4], 'style': STYLES[(k + k // 3) % 3],
                'cta': 'AB'[(k // 2) % 2], 'caption': ['short', 'long'][(d + j) % 2],
                'hashtag': ['broad', 'niche'][(d // 2 + j) % 2],
            })
            k += 1
        days.append({'day': d + 1, 'date': date.isoformat(), 'weekday': '월화수목금토일'[date.weekday()], 'slots': slots})
    return {'start': start, 'days': days, 'note': '16일째부터는 analyze 결과로 확정된 시간·유형 사용'}

if __name__ == '__main__':
    p = build(START)
    json.dump(p, open('plan/schedule.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    allslots = [s for d in p['days'] for s in d['slots']]
    for key in ['time', 'theme', 'style', 'cta', 'caption', 'hashtag']:
        print(key, dict(Counter(s[key] for s in allslots)))
    print('theme×style', len(Counter((s['theme'], s['style']) for s in allslots)), '조합')
    print('slot×style', dict(Counter((s['slot'], s['style']) for s in allslots)))
    print('slot×theme', dict(Counter((s['slot'], s['theme']) for s in allslots)))
