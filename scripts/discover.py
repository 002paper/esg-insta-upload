#!/usr/bin/env python3
"""다른 비즈니스·크리에이터 계정의 공개 정보 조회 (Business Discovery, 읽기 전용).
사용: python3 scripts/discover.py "a,b,c" [--snowball N]
결과: 로그에 JSON 한 줄씩 (DISC {...}). 팔로우·좋아요·댓글 등 어떤 행동도 하지 않음."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import ig

FIELDS = ('business_discovery.username({u}){{username,name,biography,website,followers_count,'
          'follows_count,media_count,media.limit(6){{caption,permalink,timestamp,like_count,comments_count,media_type}}}}')

def look(u):
    try:
        r = ig.call('GET', ig.UID, fields=FIELDS.format(u=u))
        return r.get('business_discovery')
    except ig.ApiError as e:
        return {'username': u, 'error': str(e)[:160]}

names = [x.strip().lstrip('@') for x in sys.argv[1].replace('\n', ',').split(',') if x.strip()]
snow = int(sys.argv[sys.argv.index('--snowball') + 1]) if '--snowball' in sys.argv else 0
seen, extra = set(), []
for u in names:
    if u.lower() in seen:
        continue
    seen.add(u.lower())
    d = look(u)
    print('DISC', json.dumps(d, ensure_ascii=False), flush=True)
    if d and 'error' not in d:
        for m in d.get('media', {}).get('data', []):
            for h in re.findall(r'@([A-Za-z0-9_.]{3,30})', m.get('caption') or ''):
                h = h.rstrip('.')
                if h.lower() not in seen and h not in extra:
                    extra.append(h)
    time.sleep(1)
for u in extra[:snow]:
    if u.lower() in seen:
        continue
    seen.add(u.lower())
    print('DISC2', json.dumps(look(u), ensure_ascii=False), flush=True)
    time.sleep(1)
