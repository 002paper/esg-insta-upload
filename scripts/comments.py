#!/usr/bin/env python3
"""내 인스타 계정 게시물의 댓글 읽기·답글 달기.

  python3 scripts/comments.py list out.json [--days 30]   답글이 필요한 댓글을 파일로 저장
  python3 scripts/comments.py reply replies.json          [{"account", "comment_id", "text"}] 답글 달기

저장소가 공개라서 댓글 내용과 작성자는 화면(로그)에 찍지 않는다.
계정 목록: data/comment_accounts.json (계정 이름 → 인스타 계정 ID)
"""
import argparse, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import ig

ACCOUNTS = os.path.join(os.path.dirname(__file__), '..', 'data', 'comment_accounts.json')
MEDIA_LIMIT = 200  # 계정마다 살펴볼 최근 게시물 수


def when(ts):
    return dt.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%S%z')


def pages(path, limit=None, **params):
    """다음 쪽이 없을 때까지 이어서 읽는다."""
    out, after = [], None
    while True:
        r = ig.call('GET', path, **params, **({'after': after} if after else {}))
        out += r.get('data', [])
        paging = r.get('paging', {})
        after = paging.get('cursors', {}).get('after') if paging.get('next') else None
        if not after or (limit and len(out) >= limit):
            return out[:limit] if limit else out


def author(c):
    return c.get('username') or (c.get('from') or {}).get('username') or ''


def thread_replies(comment_id):
    return sorted(pages(f'{comment_id}/replies', fields='id,text,username,timestamp', limit=None), key=lambda r: when(r['timestamp']))


def needs_reply(me, comment, replies):
    """대화의 마지막 말이 내 것이면 답글이 필요 없다."""
    last = replies[-1] if replies else comment
    return author(last) != me


def list_comments(days):
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    out, failed = [], False
    for me, uid in json.load(open(ACCOUNTS, encoding='utf-8')).items():
        try:
            media = pages(f'{uid}/media', limit=MEDIA_LIMIT, fields='id,caption,permalink,timestamp,comments_count')
            found = 0
            for m in media:
                if not m.get('comments_count'):
                    continue
                for c in pages(f'{m["id"]}/comments', fields='id,text,username,timestamp,hidden'):
                    replies = thread_replies(c['id'])
                    newest = when((replies[-1] if replies else c)['timestamp'])
                    if c.get('hidden') or newest < since or not needs_reply(me, c, replies):
                        continue
                    found += 1
                    out.append({
                        'account': me, 'comment_id': c['id'], 'from': author(c), 'text': c.get('text', ''),
                        'at': c['timestamp'], 'post': m.get('permalink'), 'caption': (m.get('caption') or '')[:600],
                        'replies': [{'from': author(r), 'text': r.get('text', ''), 'at': r['timestamp']} for r in replies]})
            print(f'{me}: 게시물 {len(media)}개 확인, 답글이 필요한 댓글 {found}개')
        except ig.ApiError as e:
            failed = True
            print(f'{me}: 읽기 실패 {e}')
    return out, failed


def reply_all(items):
    accounts = json.load(open(ACCOUNTS, encoding='utf-8'))
    failed = False
    for it in items:
        me, cid, text = it['account'], it['comment_id'], it['text'].strip()
        if me not in accounts or not text:
            failed = True
            print(f'{cid}: 건너뜀 (등록되지 않은 계정이거나 빈 답글)')
            continue
        try:
            # 두 번 실행돼도 같은 답글이 겹치지 않게 한다
            if any(author(r) == me and r.get('text', '').strip() == text for r in thread_replies(cid)):
                print(f'{cid}: 이미 같은 답글이 있음')
                continue
            r = ig.call('POST', f'{cid}/replies', message=text)
            print(f'{cid}: 답글 등록 {r["id"]}')
            time.sleep(20)  # 한꺼번에 달면 활동 제한에 걸릴 수 있음
        except ig.ApiError as e:
            failed = True
            print(f'{cid}: 실패 {e}')
            if '"code":4' in str(e).replace(' ', '') or '2207051' in str(e):
                print('활동 제한 신호 → 나머지는 멈춤')
                break
    return failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['list', 'reply'])
    ap.add_argument('file')
    ap.add_argument('--days', type=int, default=30)
    a = ap.parse_args()
    if a.cmd == 'list':
        out, failed = list_comments(a.days)
        json.dump(out, open(a.file, 'w', encoding='utf-8'), ensure_ascii=False)
    else:
        failed = reply_all(json.load(open(a.file, encoding='utf-8')))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
