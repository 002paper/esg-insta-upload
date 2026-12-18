"""인스타그램 Graph API 공통 함수 (시스템 사용자 토큰, graph.facebook.com)"""
import json, os, sys, time, urllib.parse, urllib.request

API = 'https://graph.facebook.com/v24.0'
TOKEN = os.environ.get('IG_ACCESS_TOKEN', '')
UID = os.environ.get('IG_USER_ID', '17841475342656451')  # esgtour.official


class ApiError(Exception):
    pass


def call(method, path, **params):
    if not TOKEN:
        sys.exit('IG_ACCESS_TOKEN 환경변수가 없습니다.')
    params['access_token'] = TOKEN
    data = urllib.parse.urlencode(params)
    url = f'{API}/{path}'
    req = urllib.request.Request(url + '?' + data) if method == 'GET' else \
        urllib.request.Request(url, data=data.encode(), method='POST')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(f'{e.code} {path}: {e.read().decode(errors="replace")}')


def find_recent(caption, minutes=20, strict=False):
    """같은 캡션으로 최근 올라간 게시물이 있으면 (id, permalink, timestamp) 반환."""
    import datetime as dt
    try:
        items = call('GET', f'{UID}/media', fields='id,caption,permalink,timestamp', limit=6).get('data', [])
    except ApiError:
        if strict:
            raise
        return None
    now = dt.datetime.now(dt.timezone.utc)
    head = caption.strip()[:60]
    for m in items:
        ts = dt.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z')
        if (m.get('caption') or '').strip()[:60] == head and now - ts < dt.timedelta(minutes=minutes):
            return m['id'], m.get('permalink', ''), m['timestamp']
    return None


def publish(creation_id, caption):
    """media_publish 가 '차단' 등 오류를 내도 실제로는 올라간 경우가 있어 확인 후 판단."""
    for attempt in range(6):
        try:
            pub = call('POST', f'{UID}/media_publish', creation_id=creation_id)
            break
        except ApiError as e:
            # 2207027 '아직 준비가 완료되지 않음' 은 잠시 뒤 다시 시도하면 됨
            if '2207027' in str(e) and attempt < 5:
                print('  미디어 준비 중 → 20초 뒤 다시 시도')
                time.sleep(20)
                continue
            err = e
            pub = None
            break
    if pub is None:
        time.sleep(10)
        got = find_recent(caption)
        if got:
            print('  오류 응답이었지만 실제로 게시됨 → 게시 완료로 기록')
            return got
        raise err
    info = call('GET', pub['id'], fields='permalink,timestamp')
    return pub['id'], info.get('permalink', ''), info.get('timestamp', '')


def wait_ready(cid, label):
    for _ in range(40):
        code = call('GET', cid, fields='status_code').get('status_code')
        if code == 'FINISHED':
            return
        if code in ('ERROR', 'EXPIRED'):
            raise ApiError(f'{label} 처리 실패: {code}')
        time.sleep(3)
    raise ApiError(f'{label} 처리 시간 초과')


def publish_carousel(urls, caption):
    children = []
    for n, u in enumerate(urls, 1):
        children.append(call('POST', f'{UID}/media', image_url=u, is_carousel_item='true')['id'])
        print(f'  {n}/{len(urls)} 이미지 준비')
    for n, c in enumerate(children, 1):
        wait_ready(c, f'이미지 {n}')
    car = call('POST', f'{UID}/media', media_type='CAROUSEL', children=','.join(children), caption=caption)
    wait_ready(car['id'], '캐러셀')
    return publish(car['id'], caption)


def upload_resumable(path, caption, cover_url=None):
    """video_url 방식이 500 을 낼 때 쓰는 직접 업로드(resumable)."""
    params = dict(media_type='REELS', upload_type='resumable', caption=caption, share_to_feed='true')
    if cover_url:
        params['cover_url'] = cover_url
    c = call('POST', f'{UID}/media', **params)
    data = open(path, 'rb').read()
    uri = c.get('uri') or f'https://rupload.facebook.com/ig-api-upload/v24.0/{c["id"]}'
    req = urllib.request.Request(uri, data=data, method='POST', headers={
        'Authorization': f'OAuth {TOKEN}', 'offset': '0', 'file_size': str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            print('  업로드:', r.read().decode(errors='replace')[:200])
    except urllib.error.HTTPError as e:
        raise ApiError(f'{e.code} rupload: {e.read().decode(errors="replace")}')
    return c


def publish_reel(video_url, caption, cover_url=None, local_path=None):
    if local_path:
        c = upload_resumable(local_path, caption, cover_url)
    else:
        params = dict(media_type='REELS', video_url=video_url, caption=caption, share_to_feed='true')
        if cover_url:
            params['cover_url'] = cover_url
        c = call('POST', f'{UID}/media', **params)
    for _ in range(100):  # 영상 처리는 오래 걸림
        code = call('GET', c['id'], fields='status_code').get('status_code')
        if code == 'FINISHED':
            break
        if code in ('ERROR', 'EXPIRED'):
            raise ApiError(f'릴스 처리 실패: {code}')
        time.sleep(6)
    return publish(c['id'], caption)
