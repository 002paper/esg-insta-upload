#!/usr/bin/env python3
"""유사 계정 벤치마킹 (Business Discovery, 읽기 전용 — 팔로우·좋아요 등 어떤 행동도 하지 않음).

data/benchmark/accounts.txt 계정마다 최근 게시물 30개의 좋아요·댓글을 모아,
'그 계정 자기 평균(중앙값)보다 몇 배 반응이 좋았나'(lift)로 잘 된 게시물을 고른다.
계정 크기가 달라도 공정하게 비교하려고 절대값 대신 lift 를 쓴다.

결과: data/benchmark/latest.json, data/benchmark/history/<날짜>.json,
      상위 게시물 표지 이미지 data/benchmark/thumbs/<날짜>/ (표지 스타일 비교용, 540px)"""
import datetime as dt, json, os, re, statistics, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import ig

KST = dt.timezone(dt.timedelta(hours=9))
FIELDS = ('business_discovery.username({u}){{username,name,followers_count,media_count,'
          'media.limit(30){{id,caption,permalink,timestamp,like_count,comments_count,media_type,'
          'media_product_type,media_url,thumbnail_url}}}}')
TOP_N = 30
THUMBS = 12


def accounts():
    out = []
    for line in open('data/benchmark/accounts.txt', encoding='utf-8'):
        u = line.split('#')[0].strip().lstrip('@')
        if u and u.lower() not in [x.lower() for x in out]:
            out.append(u)
    return out


def fmt(m):
    if m.get('media_product_type') == 'REELS' or m.get('media_type') == 'VIDEO':
        return '릴스'
    return {'CAROUSEL_ALBUM': '캐러셀', 'IMAGE': '단일 이미지'}.get(m.get('media_type'), m.get('media_type'))


def hook(caption):
    lines = [x.strip() for x in (caption or '').splitlines() if x.strip()]
    return lines[0][:80] if lines else ''


def save_thumb(url, path):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            raw = r.read()
        try:
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(raw)).convert('RGB')
            im.thumbnail((540, 675))
            im.save(path, 'JPEG', quality=80)
        except ImportError:
            open(path, 'wb').write(raw)
        return True
    except Exception as e:  # noqa
        print('  표지 저장 실패', e)
        return False


def main():
    now = dt.datetime.now(KST)
    today = now.strftime('%Y-%m-%d')
    accs, posts, errors = [], [], []
    for u in accounts():
        try:
            try:
                d = ig.call('GET', ig.UID, fields=FIELDS.format(u=u)).get('business_discovery') or {}
            except ig.ApiError as e:
                if 'thumbnail_url' not in str(e) and 'nonexisting field' not in str(e):
                    raise
                d = ig.call('GET', ig.UID, fields=FIELDS.replace(',thumbnail_url', '').format(u=u)).get('business_discovery') or {}
        except ig.ApiError as e:
            errors.append({'username': u, 'error': str(e)[:200]})
            print('실패', u, str(e)[:120])
            time.sleep(1)
            continue
        media = d.get('media', {}).get('data', [])
        eng = [(m.get('like_count') or 0) + (m.get('comments_count') or 0) for m in media]
        med = statistics.median(eng) if eng else 0
        accs.append({'username': u, 'name': d.get('name'), 'followers': d.get('followers_count'),
                     'media_count': d.get('media_count'), 'median_eng': med, 'n': len(media)})
        print(u, '팔로워', d.get('followers_count'), '게시물', len(media), '반응 중앙값', med)
        for m in media:
            e = (m.get('like_count') or 0) + (m.get('comments_count') or 0)
            cap = m.get('caption') or ''
            posts.append({
                'account': u, 'followers': d.get('followers_count'), 'format': fmt(m),
                'timestamp': m.get('timestamp'), 'permalink': m.get('permalink'),
                'likes': m.get('like_count'), 'comments': m.get('comments_count'), 'eng': e,
                'lift': round(e / med, 2) if med else None,
                'er': round(e / d['followers_count'] * 100, 2) if d.get('followers_count') else None,
                'hook': hook(cap), 'caption_len': len(cap),
                'hashtags': len(re.findall(r'#\w+', cap)), 'question': '?' in cap[-200:],
                'caption': cap[:1500],
                'img': m.get('thumbnail_url') or m.get('media_url'),
            })
        time.sleep(1)

    # 최근 60일 게시물만, 자기 평균의 1.5배 이상 잘 된 것 = '잘 된 게시물'
    cut = (now - dt.timedelta(days=60)).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    recent = [p for p in posts if (p['timestamp'] or '') >= cut and p['lift'] is not None]
    # 경품·이벤트·공지 글은 반응이 튀어서 '내용' 비교에서 따로 본다
    EV = re.compile(r'EVENT|이벤트|경품|추첨|증정|공모전|선물|당첨|모집|마감|종료|안내|달성|출시|OPEN', re.I)
    for p in recent:
        p['is_event'] = bool(EV.search(p['caption'][:300]))
        lines = [x.strip() for x in p['caption'].splitlines() if x.strip() and not x.strip().startswith('#')]
        p['ending'] = lines[-1][:120] if lines else ''
    top = sorted(recent, key=lambda p: -p['lift'])[:TOP_N]
    top_content = sorted([p for p in recent if not p['is_event']], key=lambda p: -p['lift'])[:TOP_N]

    by_fmt = {}
    for f in sorted({p['format'] for p in recent}):
        ls = [p['lift'] for p in recent if p['format'] == f]
        by_fmt[f] = {'n': len(ls), 'median_lift': round(statistics.median(ls), 2),
                     'share_of_top': sum(1 for p in top if p['format'] == f)}
    def med(key, rows):
        v = [p[key] for p in rows if p.get(key) is not None]
        return round(statistics.median(v), 1) if v else None
    summary = {
        'by_format': by_fmt,
        'caption_len': {'top': med('caption_len', top), 'all': med('caption_len', recent)},
        'hashtags': {'top': med('hashtags', top), 'all': med('hashtags', recent)},
        'event_share_of_top': round(sum(p['is_event'] for p in top) / len(top), 2) if top else None,
        'question_ending_content_top': round(sum(p['question'] for p in top_content) / len(top_content), 2) if top_content else None,
        'question_ending': {'top': round(sum(p['question'] for p in top) / len(top), 2) if top else None,
                            'all': round(sum(p['question'] for p in recent) / len(recent), 2) if recent else None},
    }

    tdir = f'data/benchmark/thumbs/{today}'
    os.makedirs(tdir, exist_ok=True)
    for i, p in enumerate(top_content[:THUMBS], 1):
        if p.get('img'):
            path = f'{tdir}/{i:02d}_{p["account"]}.jpg'
            if save_thumb(p['img'], path):
                p['thumb'] = path
    for p in posts:
        p.pop('img', None)

    out = {'date': today, 'updated_at': now.isoformat(timespec='minutes'), 'accounts': accs,
           'errors': errors, 'summary': summary, 'top': top, 'top_content': top_content}
    os.makedirs('data/benchmark/history', exist_ok=True)
    for path in ['data/benchmark/latest.json', f'data/benchmark/history/{today}.json']:
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump([{k: v for k, v in p.items() if k != 'caption'} | {'caption': p['caption'][:600]} for p in recent],
              open('data/benchmark/posts.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('계정', len(accs), '실패', len(errors), '최근 게시물', len(recent), '상위', len(top))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
