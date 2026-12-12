#!/usr/bin/env python3
"""15일 테스트 분석 → data/summary.json (대시보드·확정 판단용)

점수(도달 100명당) = (저장×2 + 공유×3 + 프로필 방문×3 + 팔로우×5 + 좋아요 + 댓글×2) / 도달 × 100
강의 문의가 목적이라 프로필 방문·팔로우에 가중치를 더 줌.
게시 후 48시간 이상 지난 게시물만 비교에 사용 (막 올린 건 숫자가 덜 쌓임)."""
import json, os
from collections import defaultdict

W = dict(saved=2, shares=3, profile_visits=3, follows=5, likes=1, comments=2)
LABEL = {
    'olive': '올리브 종이', 'navy': '딥네이비·민트', 'terra': '테라코타 웜톤', 'mono': '흑백 미니멀',
    'list': '리스트형', 'qa': 'Q&A형', 'number': '숫자 카드형', 'A': 'CTA A(강의 필요?)', 'B': 'CTA B(팀과 나눠요)',
    'short': '짧은 캡션', 'long': '정보+질문 캡션', 'broad': '대형 해시태그', 'niche': '니치 해시태그',
}


def load(p, d):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else d


def score(m):
    reach = m.get('reach') or 0
    if reach <= 0:
        return None
    return round(sum((m.get(k) or 0) * w for k, w in W.items()) / reach * 100, 2)


def group(rows, key):
    g = defaultdict(list)
    for r in rows:
        g[r.get(key)].append(r)
    out = []
    for k, v in g.items():
        sc = [r['score'] for r in v if r['score'] is not None]
        out.append({'value': k, 'label': LABEL.get(k, k), 'n': len(v),
                    'avg_score': round(sum(sc) / len(sc), 2) if sc else None,
                    'avg_reach': round(sum(r['reach'] for r in v) / len(v), 1),
                    'avg_profile_visits': round(sum(r['profile_visits'] for r in v) / len(v), 2)})
    return sorted(out, key=lambda x: -(x['avg_score'] or -1))


def main():
    posts = load('data/posts.json', [])
    ins = load('data/insights.json', {})
    rows = []
    for p in posts:
        if p.get("status") == "deleted":
            continue
        m = ins.get(p.get('media_id'), {})
        if not m or (m.get('age_hours') or 0) < 48:
            continue
        rows.append({**p, 'time': (p.get('publish_at') or '')[11:16], 'score': score(m),
                     'combo': f"{p.get('theme')}+{p.get('style')}",
                     **{k: m.get(k) or 0 for k in ['reach', 'saved', 'shares', 'profile_visits', 'follows', 'likes', 'comments']}})
    summary = {'n_posts': len(rows), 'weights': W}
    for key in ['time', 'band', 'theme', 'style', 'combo', 'cta', 'caption_type', 'hashtag_type']:
        summary[key] = group(rows, key) if rows else []
    if rows:
        best_time = {}
        for band in ['아침', '점심', '저녁']:
            g = group([r for r in rows if r.get('band') == band], 'time')
            if g:
                best_time[band] = g[0]['value']
        summary['recommend'] = {
            'times': best_time,
            'design_types': [c['value'] for c in summary['combo'] if c['n'] >= 2][:3],
            'cta': summary['cta'][0]['value'] if summary['cta'] else None,
            'caption_type': summary['caption_type'][0]['value'] if summary['caption_type'] else None,
            'hashtag_type': summary['hashtag_type'][0]['value'] if summary['hashtag_type'] else None,
        }
    summary['top_posts'] = sorted([{'id': r.get('id'), 'title': r.get('title') or r.get('title_text') or r.get('topic'), 'score': r.get('score'),
                                    'reach': r.get('reach'), 'permalink': r.get('permalink')} for r in rows],
                                  key=lambda x: -(x['score'] or -1))[:5]
    json.dump(summary, open('data/summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(summary.get('recommend', {}), ensure_ascii=False))


DESIGN = {'olive': 'D1', 'navy': 'D2', 'terra': 'D3', 'mono': 'D4'}


def export_csv():
    """대시보드용 CSV: data/posts.csv, data/account_daily.csv"""
    import csv
    posts = load('data/posts.json', [])
    ins = load('data/insights.json', {})
    cols = ['date', 'post_id', 'media_id', 'slot', 'band', 'format', 'design', 'design_name', 'summary_style',
            'cta', 'caption_style', 'hashtag_set', 'topic', 'reach', 'likes', 'comments', 'saves', 'shares',
            'profile_visits', 'follows', 'permalink']
    with open('data/posts.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(cols)
        for p in posts:
            if p.get("status") == "deleted":
                continue
            m = ins.get(p.get('media_id'), {})
            w.writerow([p.get('date'), p.get('id'), p.get('media_id'), (p.get('publish_at') or '')[11:16], p.get('band'),
                        '릴스' if p.get('kind') == 'reel' else '캐러셀', DESIGN.get(p.get('theme'), ''),
                        LABEL.get(p.get('theme'), ''), LABEL.get(p.get('style'), ''), p.get('cta'),
                        LABEL.get(p.get('caption_type'), ''), {'broad': 'H1 대형', 'niche': 'H2 니치'}.get(p.get('hashtag_type'), ''),
                        p.get('topic') or p.get('title'), m.get('reach'), m.get('likes'), m.get('comments'), m.get('saved'),
                        m.get('shares'), m.get('profile_visits'), m.get('follows'), p.get('permalink')])
    acc = load('data/account.json', {'daily': []})
    leads = load('data/leads.json', {})  # 실제 강의 문의 건수 (사용자가 알려주면 기록)
    with open('data/account_daily.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['date', 'followers', 'profile_views', 'email_taps', 'lecture_inquiries'])
        for d in acc['daily']:
            w.writerow([d['date'], d.get('followers_count'), d.get('profile_views'), d.get('email_taps'), leads.get(d['date'], 0)])


if __name__ == '__main__':
    export_csv()
    main()
