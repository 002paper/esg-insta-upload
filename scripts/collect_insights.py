#!/usr/bin/env python3
"""게시물 반응 수집 → data/insights.json, 계정 지표 → data/account.json
게시 후 7일 동안 매번 갱신하고, 그 뒤로는 마지막 값을 유지한다."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import ig

KST = dt.timezone(dt.timedelta(hours=9))
METRICS = ['reach', 'views', 'likes', 'comments', 'saved', 'shares', 'total_interactions', 'profile_visits', 'follows']


def load(p, default):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default


ERRS = []


def basic(mid):
    # 인사이트 권한 없이도 되는 기본값 (좋아요·댓글)
    try:
        r = ig.call('GET', mid, fields='like_count,comments_count')
        return {'likes': r.get('like_count'), 'comments': r.get('comments_count')}
    except ig.ApiError as e:
        ERRS.append(f'기본값 {mid}: {e}')
        return {}


def media_insights(mid):
    out = {}
    try:
        r = ig.call('GET', f'{mid}/insights', metric=','.join(METRICS))
        for m in r.get('data', []):
            out[m['name']] = m['values'][0]['value'] if m.get('values') else m.get('total_value', {}).get('value')
        return out
    except ig.ApiError as e:
        ERRS.append(f'인사이트 {mid}: {e}')
    for m in METRICS:  # 지원 안 하는 지표가 섞이면 하나씩
        try:
            r = ig.call('GET', f'{mid}/insights', metric=m)
            d = r.get('data', [])
            if d:
                out[m] = d[0]['values'][0]['value'] if d[0].get('values') else d[0].get('total_value', {}).get('value')
        except ig.ApiError:
            out[m] = None
    return out


def main():
    now = dt.datetime.now(KST)
    posts = load('data/posts.json', [])
    ins = load('data/insights.json', {})
    for p in posts:
        if p.get("status") == "deleted":
            continue
        mid = p.get('media_id')
        if not mid:
            continue
        pub = dt.datetime.fromisoformat(p['published_at'].replace('Z', '+00:00').replace('+0000', '+00:00'))
        age_h = (now - pub).total_seconds() / 3600
        if mid in ins and age_h > 24 * 7 + 12:
            continue
        m = media_insights(mid)
        if p.get('kind') == 'reel':  # 릴스: 평균 시청 시간(초) — 첫 3초 훅이 통했는지 보는 지표
            for name, key in [('ig_reels_avg_watch_time', 'avg_watch_sec'), ('ig_reels_video_view_total_time', 'total_watch_sec')]:
                try:
                    d = ig.call('GET', f'{mid}/insights', metric=name).get('data', [])
                    if d:
                        v = d[0]['values'][0]['value'] if d[0].get('values') else d[0].get('total_value', {}).get('value')
                        m[key] = round(v / 1000, 1) if v is not None else None
                except ig.ApiError:
                    pass
        for k, v in basic(mid).items():
            if m.get(k) is None:
                m[k] = v
        m['age_hours'] = round(age_h, 1)
        m['updated_at'] = now.isoformat(timespec='minutes')
        hist = ins.get(mid, {}).get('history', [])
        hist.append({k: m.get(k) for k in ['age_hours', 'reach', 'saved', 'shares', 'profile_visits', 'follows']})
        m['history'] = hist[-60:]
        ins[mid] = m
        print(p.get('id'), '도달', m.get('reach'), '좋아요', m.get('likes'), '댓글', m.get('comments'))
    json.dump(ins, open('data/insights.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    acc = load('data/account.json', {'daily': []})
    try:
        info = ig.call('GET', ig.UID, fields='username,followers_count,follows_count,media_count')
        today = now.date().isoformat()
        acc['daily'] = [d for d in acc['daily'] if d['date'] != today]
        acc['daily'].append({'date': today, **{k: info.get(k) for k in ['followers_count', 'follows_count', 'media_count']}})
        acc['username'] = info.get('username')
        # 오늘 프로필 조회·이메일 버튼 탭 (계정 인사이트)
        try:
            since = int(dt.datetime.combine(now.date(), dt.time(), KST).timestamp())
            r = ig.call('GET', f'{ig.UID}/insights', metric='profile_views', period='day', metric_type='total_value', since=since)
            acc['daily'][-1]['profile_views'] = r['data'][0]['total_value']['value']
        except (ig.ApiError, KeyError, IndexError):
            pass
        try:
            r = ig.call('GET', f'{ig.UID}/insights', metric='profile_links_taps', period='day', metric_type='total_value',
                        breakdown='contact_button_type', since=since)
            taps = {}
            for b in r['data'][0]['total_value'].get('breakdowns', [{}])[0].get('results', []):
                taps[b['dimension_values'][0]] = b['value']
            acc['daily'][-1]['email_taps'] = taps.get('EMAIL', 0)
        except (ig.ApiError, KeyError, IndexError):
            pass
        # 팔로워가 언제 접속하는지 (팔로워 100명 이상부터 제공)
        try:
            r = ig.call('GET', f'{ig.UID}/insights', metric='online_followers', period='lifetime')
            acc['online_followers'] = r.get('data', [{}])[0].get('values', [{}])[-1].get('value')
        except (ig.ApiError, KeyError, IndexError):
            pass
    except ig.ApiError as e:
        print('계정 지표 실패:', e)
    for e in ERRS[:5]:
        print('오류:', e)
    json.dump(acc, open('data/account.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
