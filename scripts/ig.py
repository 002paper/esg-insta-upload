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
    pub = call('POST', f'{UID}/media_publish', creation_id=car['id'])
    info = call('GET', pub['id'], fields='permalink,timestamp')
    return pub['id'], info.get('permalink', ''), info.get('timestamp', '')


def publish_reel(video_url, caption, cover_url=None):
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
    pub = call('POST', f'{UID}/media_publish', creation_id=c['id'])
    info = call('GET', pub['id'], fields='permalink,timestamp')
    return pub['id'], info.get('permalink', ''), info.get('timestamp', '')
