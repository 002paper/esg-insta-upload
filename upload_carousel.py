#!/usr/bin/env python3
"""인스타 캐러셀 업로드 (Instagram API with Instagram Login, graph.instagram.com)

사용법:
  export IG_ACCESS_TOKEN=...            # 토큰은 파일에 저장하지 말 것
  python3 upload_carousel.py --base-url https://example.com/slides/ \
      --caption caption_post.txt            # 준비만 (게시 안 함)
  python3 upload_carousel.py ... --publish  # 마지막에 'yes' 입력해야 게시
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request

API = "https://graph.instagram.com/v24.0"  # 토큰 종류에 따라 main()에서 바뀜

def call(method, path, token, _soft=False, **params):
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        if _soft:
            try:
                return json.loads(body)
            except Exception:
                return {"error": {"message": body}}
        sys.exit(f"API 오류 ({e.code}) {path}: {body}")

def wait_ready(cid, token, label):
    for _ in range(30):
        st = call("GET", cid, token, fields="status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            sys.exit(f"{label} 처리 실패: {st}")
        time.sleep(3)
    sys.exit(f"{label} 처리 시간 초과")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True, help="slide_01.jpg 등이 올라가 있는 공개 주소 (끝에 /)")
    ap.add_argument("--ig-user-id", help="인스타 계정 ID (시스템 사용자 토큰일 때 필요)")
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--caption", default="caption_post.txt")
    ap.add_argument("--publish", action="store_true", help="실제 게시 (확인 질문 있음)")
    ap.add_argument("--yes", action="store_true", help="확인 질문 생략 (깃허브 수동 실행용)")
    a = ap.parse_args()

    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        sys.exit("IG_ACCESS_TOKEN 환경변수가 없습니다.")
    caption = open(a.caption, encoding="utf-8").read().strip()
    urls = [f"{a.base_url}slide_{i:02d}.jpg" for i in range(1, a.count + 1)]

    global API
    uid_hint = a.ig_user_id or os.environ.get("IG_USER_ID")
    print(f"토큰 앞 2글자: {token[:2]} / 길이 {len(token)}")
    me, uid = None, None
    # 1) 인스타 로그인 토큰이면 graph.instagram.com/me 가 통함
    API = "https://graph.instagram.com/v24.0"
    r = call("GET", "me", token, _soft=True, fields="user_id,username")
    if r and "error" not in r:
        me, uid = r, r.get("user_id") or r.get("id")
    else:
        print("  graph.instagram.com/me 실패:", (r or {}).get("error", {}).get("message"))
        # 2) 페이스북/시스템 사용자 토큰이면 graph.facebook.com + 인스타 계정 ID
        API = "https://graph.facebook.com/v24.0"
        r2 = call("GET", "me", token, _soft=True, fields="id,name")
        print("  graph.facebook.com/me:", r2)
        if uid_hint:
            r3 = call("GET", uid_hint, token, _soft=True, fields="username")
            print(f"  graph.facebook.com/{uid_hint}:", r3)
            if r3 and "error" not in r3:
                me, uid = r3, uid_hint
        if not uid:
            # 시스템 사용자 토큰: 비즈니스에 연결된 인스타 계정 목록에서 찾기
            biz = call("GET", "me/assigned_business_asset_groups", token, _soft=True)
            r5 = call("GET", "me", token, _soft=True, fields="instagram_accounts{id,username},accounts{instagram_business_account{id,username}}")
            print("  me 연결 자산:", r5)
            cands = []
            for acc in (r5.get("accounts", {}) or {}).get("data", []):
                iba = acc.get("instagram_business_account")
                if iba: cands.append(iba)
            for ia in (r5.get("instagram_accounts", {}) or {}).get("data", []):
                cands.append(ia)
            if cands:
                me, uid = cands[0], cands[0]["id"]
        if not uid:
            sys.exit("인스타 계정을 찾지 못했어요. 위 로그를 확인하세요.")
    print(f"계정: @{me.get('username')} id={uid} (API {API})")
    lim = call("GET", f"{uid}/content_publishing_limit", token, fields="quota_usage,config")
    print("게시 한도:", json.dumps(lim.get("data", lim), ensure_ascii=False))

    children = []
    for n, u in enumerate(urls, 1):
        r = call("POST", f"{uid}/media", token, image_url=u, is_carousel_item="true")
        children.append(r["id"])
        print(f"  {n}/{len(urls)} 이미지 준비: {r['id']}")
    for n, c in enumerate(children, 1):
        wait_ready(c, token, f"이미지 {n}")

    car = call("POST", f"{uid}/media", token, media_type="CAROUSEL",
               children=",".join(children), caption=caption)
    wait_ready(car["id"], token, "캐러셀")
    print(f"캐러셀 준비 완료: {car['id']} (아직 게시 안 됨)")

    if not a.publish:
        print("--publish 없이 실행해서 여기서 멈춥니다. 피드에는 아무것도 올라가지 않았어요.")
        return
    if not a.yes and input(f"@{me.get('username')} 에 지금 게시할까요? (yes 입력) ").strip() != "yes":
        print("취소했습니다.")
        return
    pub = call("POST", f"{uid}/media_publish", token, creation_id=car["id"])
    info = call("GET", pub["id"], token, fields="permalink")
    print("게시 완료:", info.get("permalink", pub["id"]))

if __name__ == "__main__":
    main()
