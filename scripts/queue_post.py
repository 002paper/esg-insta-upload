#!/usr/bin/env python3
"""사용자가 고른 주제를 예약 대기열에 넣는다.

  python3 scripts/queue_post.py --date 2026-12-10 --slot 1 content.json [--time 07:30]

content.json (제가 기사로 작성):
  topic, source_url, tag, title[], subtitle, source, summary[], points[], takeaway{},
  caption_short, caption_long, hashtags_broad[5], hashtags_niche[5]
시간·디자인·CTA·캡션·해시태그 유형은 plan/schedule.json (16일째부터 plan/final.json)에서 정한다.
approved 는 사용자가 이 주제를 직접 골랐을 때만 --approved 로 켠다.
"""
import argparse, json, os, subprocess, sys
from datetime import datetime, timezone, timedelta
KST = timezone(timedelta(hours=9))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTA_LINE = {
    'A': '📩 기업·기관·지자체 ESG 강의와 워크숍 문의는 프로필의 [연락처] 버튼으로 바로 보내주세요.',
    'B': '📩 우리 팀에도 이런 이야기가 필요하다면, 프로필 [연락처] 버튼으로 ESG 강의를 요청해 주세요.',
    # 실제 강의 후기 게시물 전용 (content 의 cta: "L")
    'L': '📩 우리 기관·기업에서도 이런 ESG 강의를 듣고 싶다면, 프로필 → [연락처] 버튼으로 편하게 문의해 주세요.',
}
DEFAULT_TAGS = {
    'broad': ['#ESG', '#지속가능성', '#친환경', '#여행', '#환경'],
    'niche': ['#지속가능관광', '#ESG관광', '#책임여행', '#친환경여행', '#ESG강의'],
}


HASHTAGS = json.load(open(os.path.join(ROOT, 'data', 'hashtags.json'), encoding='utf-8'))
FIXED_TAGS = HASHTAGS['fixed']  # 매 게시물 고정


def niche_tags(cands):
    """12-18 사용자 기준: 검색량 있는 태그만(data/hashtags.json ok 목록, 게시물 1천~10만).
    주제 태그 3개 + 고정 2개 = 5개. 목록에 없는 태그는 쓰지 않는다(새 태그는 먼저 게시물 수를 확인해 ok 에 추가)."""
    ok = {'#' + t for t in HASHTAGS['ok']}
    topic = [t for t in cands if t in ok and t not in FIXED_TAGS]
    for t in ['#친환경여행', '#착한여행', '#녹색여행', '#에코투어']:
        if len(topic) >= 3:
            break
        if t not in topic:
            topic.append(t)
    trial = HASHTAGS.get('trial')
    if trial and trial['from'] <= datetime.now(KST).strftime('%Y-%m-%d') <= trial['until']:
        # 12-23 사용자 선택: 2주간 주제 태그 3번째 자리를 작은 분야 태그(#ESG관광)로 시험
        topic = [t for t in topic if t != trial['tag']][:2] + [trial['tag']]
    return topic[:3] + FIXED_TAGS


def plan_slot(date, slot):
    # 하루 4개 이상일 때: 4번째부터는 1~3번 슬롯의 테스트 조건을 돌려 쓴다
    if slot > 3:
        day, s = plan_slot(date, (slot - 1) % 3 + 1)
        return day, dict(s, slot=slot)
    for f in ['plan/schedule.json', 'plan/final.json']:
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        plan = json.load(open(p, encoding='utf-8'))
        for d in plan.get('days', []):
            if d['date'] == date:
                return d['day'], next(s for s in d['slots'] if s['slot'] == slot)
        if 'default_slots' in plan:  # final.json: 매일 같은 확정 규칙
            return None, next(s for s in plan['default_slots'] if s['slot'] == slot)
    # 계획표 밖 날짜: 같은 규칙으로 디자인·캡션·해시태그 테스트를 이어감
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import make_plan
    import datetime as dt
    idx = (dt.date.fromisoformat(date) - dt.date(2026, 12, 9)).days
    d = make_plan.build('2026-12-09', idx + 1)['days'][idx]
    return None, next(s for s in d['slots'] if s['slot'] == slot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--slot', type=int, required=True)
    ap.add_argument('--time', help='계획 시간 대신 쓸 시간 (HH:MM)')
    ap.add_argument('--approved', action='store_true', help='사용자가 직접 고른 주제일 때만')
    ap.add_argument('content')
    a = ap.parse_args()

    c = json.load(open(a.content, encoding='utf-8'))
    day, s = plan_slot(a.date, a.slot)
    time = a.time or s['time']
    # 12-11 사용자 규칙: 본문은 항상 긴 형식(슬라이드 내용의 약 3분의 1). 짧은 본문 테스트는 중단.
    # 12-18 사용자 결정: 큰 태그(#여행 #ESG 등)는 신규 계정 글이 묻혀 검색에 안 보임 → 항상 니치 태그
    cap_type, tag_type = 'long', 'niche'
    tags = niche_tags(c.get('hashtags_niche') or DEFAULT_TAGS['niche'])
    cta = c.get('cta') if c.get('cta') in CTA_LINE else s['cta']  # 강의 후기(L)는 content 가 정함
    body = c['caption_short'] if cap_type == 'short' else c['caption_long']
    caption = f"{body.strip()}\n\n{CTA_LINE[cta]}\n\n{' '.join(tags)}"

    folder = os.path.join(ROOT, 'queue', a.date, str(a.slot))
    os.makedirs(folder, exist_ok=True)
    post = {k: v for k, v in c.items() if not k.startswith(('caption_', 'hashtags_'))}
    post.update({
        'id': f'{a.date}-{a.slot}', 'date': a.date, 'day': day, 'slot': a.slot, 'band': s['band'],
        'publish_at': f'{a.date}T{time}:00+09:00', 'kind': c.get('kind', 'carousel'),
        # 12-09 사용자 확정: 사진 배경 + 숫자형이 기본 디자인 (content 에 theme/style 이 있으면 그것 사용)
        'theme': c.get('theme', 'photo'), 'style': c.get('style', 'number'), 'cta': cta,
        'caption_type': cap_type, 'hashtag_type': tag_type, 'hashtags': tags,
        'title': c['title'], 'title_text': ' '.join(c['title']).replace('[[', '').replace(']]', ''), 'approved': bool(a.approved), 'status': 'scheduled',
    })
    # 요약 방식에 맞는 points 선택 (content 에 points_list / points_qa / points_number 가 있으면 사용)
    if c.get(f"points_{post['style']}"):
        post['points'] = c[f"points_{post['style']}"]
    for k in ['points_list', 'points_qa', 'points_number']:
        post.pop(k, None)
    pj = os.path.join(folder, 'post.json')
    json.dump(post, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(os.path.join(folder, 'caption.txt'), 'w', encoding='utf-8').write(caption + '\n')
    subprocess.run([sys.executable, os.path.join(ROOT, 'gen', 'make_carousel.py'), pj], check=True)
    print(f"{a.date} {time} 슬롯{a.slot}: {post['theme']}/{post['style']}/CTA {cta}/{cap_type}/{tag_type} 승인={post['approved']}")


if __name__ == '__main__':
    main()
