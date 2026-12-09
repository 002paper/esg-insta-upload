#!/usr/bin/env python3
"""대시보드에서 고른 후보 3개를 예약 대기열에 넣는다.
  python3 scripts/apply_selection.py 2026-12-09 1,2,5        (일간)
  python3 scripts/apply_selection.py W2026-12-14 1,4,...(21개) (주간)
선택 순서대로 슬롯 1, 2, 3 에 배정. 사용자가 고른 것만 approved=true."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(date, nums):
    cp = os.path.join(ROOT, 'data', 'candidates', f'{date}.json')
    cand = json.load(open(cp, encoding='utf-8'))
    need = cand.get('need', 3)
    nums = [int(x) for x in nums.replace(' ', '').split(',') if x][:need]
    if cand.get('status') == 'selected':
        sys.exit(f'{date} 후보는 이미 선택됨: {cand.get("selected")}')
    pub = cand.get('publish_date', date)
    by_no = {i['no']: i for i in cand['items']}
    # 배정표: 주간은 schedule[{date,time}], 일간은 publish_date + slots
    if cand.get('schedule'):
        plan = [(s['date'], s['time']) for s in cand['schedule']]
    else:
        plan = [(pub, t) for t in (cand.get('slots') or [None] * 3)]
    per_day = {}
    for (d, t), n in zip(plan, nums):
        per_day[d] = per_day.get(d, 0) + 1
        slot = per_day[d]
        tmp = f'/tmp/cand_{date}_{n}.json'
        json.dump(by_no[n]['content'], open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
        args = [sys.executable, os.path.join(ROOT, 'scripts', 'queue_post.py'), '--date', d, '--slot', str(slot), '--approved', tmp]
        if t:
            args[2:2] = ['--time', t]
        subprocess.run(args, check=True)
    cand['status'] = 'selected'
    cand['selected'] = nums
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


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
