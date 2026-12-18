#!/usr/bin/env python3
"""우리 게시물 주간 성과 정리 → data/review/latest.json (+ history/<날짜>.json)

- 게시 후 48시간 넘은 게시물만 비교 (막 올린 건 숫자가 덜 쌓임)
- 형식(캐러셀/릴스)별 평균, 잘 된 게시물·안 된 게시물, 캡션·해시태그·시간대별 비교
- '왜 잘 됐나' 해석과 다음 주 규칙은 주간 예약 작업(Claude)이 이 파일과
  data/benchmark/latest.json 을 읽고 gen/INSIGHTS.md 에 적는다."""
import datetime as dt, json, os, statistics
from collections import defaultdict

KST = dt.timezone(dt.timedelta(hours=9))
KEYS = ['reach', 'views', 'likes', 'comments', 'saved', 'shares', 'profile_visits', 'follows', 'avg_watch_sec']


def load(p, d):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else d


def score(m):
    """도달 100명당 반응 점수 (analyze.py 와 같은 가중치)"""
    r = m.get('reach') or 0
    if r <= 0:
        return None
    w = dict(saved=2, shares=3, profile_visits=3, follows=5, likes=1, comments=2)
    return round(sum((m.get(k) or 0) * v for k, v in w.items()) / r * 100, 1)


def avg(rows, k):
    v = [r[k] for r in rows if r.get(k) is not None]
    return round(statistics.mean(v), 1) if v else None


def main():
    now = dt.datetime.now(KST)
    posts, ins = load('data/posts.json', []), load('data/insights.json', {})
    rows = []
    for p in posts:
        m = ins.get(p.get('media_id') or '', {})
        if p.get('status') == 'deleted' or not m or (m.get('age_hours') or 0) < 48:
            continue
        rows.append({'id': p.get('id'), 'title': p.get('title_text') or p.get('topic'),
                     'format': '릴스' if p.get('kind') == 'reel' else '캐러셀',
                     'time': (p.get('publish_at') or p.get('published_at') or '')[11:16], 'band': p.get('band'),
                     'caption_type': p.get('caption_type'), 'hashtag_type': p.get('hashtag_type'),
                     'permalink': p.get('permalink'), 'score': score(m),
                     **{k: m.get(k) for k in KEYS}})
    groups = {}
    for key in ['format', 'band', 'caption_type', 'hashtag_type']:
        g = defaultdict(list)
        for r in rows:
            g[r.get(key) or '-'].append(r)
        groups[key] = {k: {'n': len(v), **{f'avg_{x}': avg(v, x) for x in ['reach', 'likes', 'saved', 'shares', 'profile_visits', 'follows', 'score']}}
                       for k, v in g.items()}
    week_ago = (now - dt.timedelta(days=7)).strftime('%Y-%m-%d')
    last7 = [r for r in rows if (r['id'] or '') >= week_ago]
    acc = load('data/account.json', {}).get('daily', [])
    out = {
        'date': now.strftime('%Y-%m-%d'), 'n': len(rows),
        'followers': [{'date': a['date'], 'followers': a.get('followers_count')} for a in acc[-14:]],
        'groups': groups,
        'best': sorted([r for r in rows if r['score'] is not None], key=lambda r: -r['score'])[:5],
        'best_reach': sorted(rows, key=lambda r: -(r['reach'] or 0))[:5],
        'worst': sorted([r for r in rows if r['score'] is not None], key=lambda r: r['score'])[:3],
        'last7': {'n': len(last7), 'avg_reach': avg(last7, 'reach'), 'avg_score': avg(last7, 'score')},
        'rows': rows,
    }
    os.makedirs('data/review/history', exist_ok=True)
    for path in ['data/review/latest.json', f'data/review/history/{out["date"]}.json']:
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(groups['format'], ensure_ascii=False))


if __name__ == '__main__':
    main()
