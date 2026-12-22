#!/usr/bin/env python3
"""대시보드에서 고른 후보 3개를 예약 대기열에 넣는다.
  python3 scripts/apply_selection.py 2026-12-09 1,2,5        (일간)
  python3 scripts/apply_selection.py W2026-12-14 1,4,...(21개) (주간)
선택 순서대로 슬롯 1, 2, 3 에 배정(12-20부터 주간은 날마다 정리형 1개를 슬롯 1 캐러셀로, 나머지는 슬롯 2·3 릴스로). 12-14부터는 완성본을 사용자에게 보여주고 확인받은 뒤 scripts/approve.py 로 approved=true."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def log_preferences(cid, cand, nums):
    """고른 것·안 고른 것을 모두 기록 → 몇 달 뒤 선호 학습용 (data/preferences/picks.csv)"""
    import csv, datetime as dt
    path = os.path.join(ROOT, 'data', 'preferences', 'picks.csv')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = []
    if os.path.exists(path):
        rows = [r for r in csv.DictReader(open(path, encoding='utf-8')) if r['batch'] != cid]
    rank = {n: i + 1 for i, n in enumerate(nums)}
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec='minutes')
    for it in cand['items']:
        rows.append({'batch': cid, 'no': it['no'], 'picked': int(it['no'] in rank), 'rank': rank.get(it['no'], ''),
                     'title': it.get('title', ''), 'summary': it.get('summary', ''), 'source': it.get('source', ''),
                     'url': it.get('url', ''), 'tags': ' '.join(it.get('tags', [])), 'logged_at': now})
    cols = ['batch', 'no', 'picked', 'rank', 'title', 'summary', 'source', 'url', 'tags', 'logged_at']
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)


SAVE_KINDS = {'term', 'checklist', 'glossary'}


def is_save_type(item):
    """12-20 사용자 규칙: 캐러셀은 저장할 만한 정리형(용어·체크리스트)만. 나머지는 릴스."""
    return item.get('format') == 'carousel' or item.get('kind') in SAVE_KINDS


def arrange_daily(nums, by_no, sizes):
    """12-22 사용자 규칙: 하루 2개 = 캐러셀 1(슬롯 1, 정리형) + 릴스 1(슬롯 2). (12-20엔 3개였음, 하루 개수는 schedule 이 정함)
    날마다 정리형 1개를 슬롯 1에, 나머지를 뒤에 둔다. 다른 순서는 그대로(골고루 섞기 유지)."""
    save = [n for n in nums if is_save_type(by_no[n])]
    reel = [n for n in nums if not is_save_type(by_no[n])]
    out = []
    for size in sizes:
        day = []
        if save:
            day.append(save.pop(0))
        while len(day) < size and (reel or save):
            day.append(reel.pop(0) if reel else save.pop(0))
        out += day
    return out + reel + save


def main(date, nums):
    cp = os.path.join(ROOT, 'data', 'candidates', f'{date}.json')
    cand = json.load(open(cp, encoding='utf-8'))
    need = cand.get('need', 3)
    nums = [int(x) for x in nums.replace(' ', '').split(',') if x]
    nums = list(dict.fromkeys(nums))  # 중복 제거, 순서 유지
    if cand.get('mode') != 'weekly':
        nums = nums[:need]  # 일간은 3개까지. 주간은 21개 넘으면 일정을 늘린다
    if cand.get('status') == 'selected' and cand.get('build') != 'pending':
        sys.exit(f'{date} 후보는 이미 선택됨: {cand.get("selected")}')
    pub = cand.get('publish_date', date)
    by_no = {i['no']: i for i in cand['items']}
    # 내용(content)이 아직 없으면 선택만 기록 → Claude가 캐러셀 제작 후 반영
    cdir = os.path.join(ROOT, 'data', 'content', date)
    has = lambda n: 'content' in by_no[n] or os.path.exists(os.path.join(cdir, f'{n}.json'))
    if cand.get('build') == 'pending' and len(sys.argv) < 3:
        nums = cand['selected']
    if len(sys.argv) >= 3:
        log_preferences(date, cand, nums)
        if cand.get('mode') == 'weekly' and cand.get('schedule'):
            from collections import Counter
            cnt = Counter(s['date'] for s in cand['schedule'])
            sizes = [cnt[d] for d in sorted(cnt)]
            nums = arrange_daily(nums, by_no, sizes)
    if not all(has(n) for n in nums) and not PARTIAL:
        cand['status'] = 'selected'; cand['selected'] = nums; cand['build'] = 'pending'
        json.dump(cand, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        sp = os.path.join(ROOT, 'data', 'candidates.json')
        if os.path.exists(sp):
            simple = json.load(open(sp, encoding='utf-8'))
            if simple.get('id', simple.get('date')) == date:
                simple['status'] = 'selected'; simple['selected'] = nums
                json.dump(simple, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'{date}: {nums} 선택 기록, 캐러셀 제작 대기')
        return
    # 배정표: 주간은 schedule[{date,time}], 일간은 publish_date + slots
    if cand.get('schedule'):
        plan = [(s['date'], s['time']) for s in cand['schedule']]
        if len(nums) > len(plan):  # 21개 초과 선택: 날마다 슬롯을 하나씩 더한다 (하루 4개 이상 가능)
            days = sorted({d for d, _ in plan})
            extra = ['17:30', '10:30', '15:30', '22:30']
            k = 0
            while len(plan) < len(nums):
                d = days[k % len(days)]
                plan.append((d, extra[(k // len(days)) % len(extra)]))
                k += 1
            plan.sort()
            cand['schedule'] = [{'date': d, 'time': t} for d, t in plan]
    else:
        plan = [(pub, t) for t in (cand.get('slots') or [None] * 3)]
    per_day = {}
    for (d, t), n in zip(plan, nums):
        per_day[d] = per_day.get(d, 0) + 1
        slot = per_day[d]
        if not has(n):  # --partial: 아직 안 만든 것은 다음에
            continue
        if os.path.exists(os.path.join(ROOT, 'queue', d, str(slot), 'post.json')):
            continue  # 이미 예약됨(승인 상태 보존)
        tmp = f'/tmp/cand_{date}_{n}.json'
        content = by_no[n]['content'] if 'content' in by_no[n] else json.load(open(os.path.join(ROOT, 'data', 'content', date, f'{n}.json'), encoding='utf-8'))
        json.dump(content, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
        args = [sys.executable, os.path.join(ROOT, 'scripts', 'queue_post.py'), '--date', d, '--slot', str(slot), tmp]  # 12-14 사용자 규칙: 완성본을 사용자가 확인한 뒤 scripts/approve.py 로 승인
        if t:
            args[2:2] = ['--time', t]
        subprocess.run(args, check=True)
    cand['status'] = 'selected'
    cand['selected'] = nums
    cand['build'] = 'done' if all(has(n) for n in nums) else 'pending'
    json.dump(cand, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    lp = os.path.join(ROOT, 'data', 'candidates', 'latest.json')
    if os.path.exists(lp) and json.load(open(lp, encoding='utf-8')).get('date') == date:
        json.dump(cand, open(lp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sp = os.path.join(ROOT, 'data', 'candidates.json')
    if os.path.exists(sp):
        simple = json.load(open(sp, encoding='utf-8'))
        if simple.get('id', simple.get('date')) == date:
            simple['status'] = 'selected'; simple['selected'] = nums
            json.dump(simple, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{date}: {nums} 예약 완료 (게시일 {pub})')


PARTIAL = '--partial' in sys.argv  # 만든 것부터 먼저 예약 (이른 날짜 미리보기·승인용)
if PARTIAL:
    sys.argv.remove('--partial')

if __name__ == '__main__':
    # 선택 기록 후 내용 작성이 끝나면: python3 scripts/apply_selection.py <id>  (번호 생략 = 기록된 선택 사용)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '')
