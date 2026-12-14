"""게시 승인: 사용자가 완성본(슬라이드·캡션)을 확인하고 OK 한 게시물만 approved=true 로 바꾼다.
사용법: python3 scripts/approve.py 2026-12-15/1 2026-12-15/2-reel ...   (--off 로 승인 취소)
12-14 사용자 규칙: 게시하기 전에 반드시 사용자 확인."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
off = '--off' in sys.argv
for key in [a for a in sys.argv[1:] if not a.startswith('--')]:
    p = os.path.join(ROOT, 'queue', key, 'post.json')
    j = json.load(open(p, encoding='utf-8'))
    j['approved'] = not off
    j['review_status'] = 'awaiting_user' if off else 'user_approved'
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(p, 'a').write('\n')
    print(key, j.get('status'), 'approved=', j['approved'], j.get('publish_at'))
