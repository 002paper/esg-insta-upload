#!/usr/bin/env python3
"""예약 대기열 게시: queue/<날짜>/<번호>/post.json 중 게시 시각이 지난 것만 올린다.

게시 조건 (모두 만족해야 함)
  - approved: true   ← 사용자가 직접 고른 주제만 true 로 저장됨
  - status: "scheduled"
  - publish_at(한국시간) <= 지금, 그리고 지금으로부터 3시간 이내 (오래 밀린 건 자동 게시하지 않음)
결과는 post.json 의 status 와 data/posts.json 에 기록한다.
"""
import datetime as dt, glob, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import ig

KST = dt.timezone(dt.timedelta(hours=9))
REPO = os.environ.get('GITHUB_REPOSITORY', '002paper/esg-insta-upload')
SHA = os.environ.get('GITHUB_SHA', 'main')
DRY = '--dry-run' in sys.argv
LATE = dt.timedelta(hours=3)


def load(p):
    return json.load(open(p, encoding='utf-8'))


def save(p, obj):
    json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)


def main():
    now = dt.datetime.now(KST)
    # 인스타 '행동 차단' 등으로 잠시 멈출 때: data/pause.json {"until": ISO시각, "reason": ...}
    if os.path.exists('data/pause.json'):
        until = dt.datetime.fromisoformat(load('data/pause.json')['until'])
        if now < until:
            print(f'일시 중지 중 ({until.isoformat()} 까지) → 게시 안 함')
            return
    db_path = 'data/posts.json'
    db = load(db_path) if os.path.exists(db_path) else []
    did = 0
    for p in sorted(glob.glob('queue/*/*/post.json')):
        post = load(p)
        if post.get('status') != 'scheduled' or post.get('approved') is not True:
            continue
        at = dt.datetime.fromisoformat(post['publish_at'])
        if at.tzinfo is None:
            at = at.replace(tzinfo=KST)
        if at > now:
            continue
        folder = os.path.dirname(p)
        if now - at > LATE:
            post['status'] = 'skipped_late'
            save(p, post)
            print(f'{folder}: 예약 시각보다 3시간 넘게 지나 건너뜀')
            continue
        n = post.get('count') or len(glob.glob(f'{folder}/slide_*.jpg'))
        base = f'https://raw.githubusercontent.com/{REPO}/{SHA}/{folder}/'
        urls = [f'{base}slide_{i:02d}.jpg' for i in range(1, n + 1)]
        caption = open(f'{folder}/caption.txt', encoding='utf-8').read().strip()
        print(f'{folder}: "{post.get("title_text") or post.get("title")}" 게시 ({n}장, 예약 {post["publish_at"]})')
        if DRY:
            print('  --dry-run 이라 게시하지 않음')
            continue
        try:
            got = ig.find_recent(caption, minutes=24 * 60, strict=True)
            if got:
                print('  같은 캡션이 이미 올라가 있어 다시 올리지 않음')
                mid, link, ts = got
            elif post.get('kind') == 'reel':
                cover = 'cover.jpg' if os.path.exists(f'{folder}/cover.jpg') else 'slide_01.jpg'
                mid, link, ts = ig.publish_reel(base + 'reel.mp4', caption, None if post.get('no_cover') else base + cover,
                                                local_path=f'{folder}/reel.mp4' if post.get('resumable') else None)
            else:
                mid, link, ts = ig.publish_carousel(urls, caption)
        except ig.ApiError as e:
            post['status'] = 'error'; post['error'] = str(e)[:500]
            save(p, post)
            print('  실패:', e)
            continue
        post.update(status='published', media_id=mid, permalink=link, published_at=ts or now.isoformat())
        save(p, post)
        db.append({k: post.get(k) for k in [
            'id', 'date', 'day', 'slot', 'band', 'publish_at', 'published_at', 'media_id', 'permalink', 'kind',
            'title_text', 'topic', 'theme', 'style', 'cta', 'caption_type', 'hashtag_type', 'hashtags', 'count']})
        print('  완료:', link)
        did += 1
    save(db_path, db)
    print(f'게시 {did}건')


if __name__ == '__main__':
    main()
