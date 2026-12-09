#!/usr/bin/env python3
"""토큰 정보 확인 (토큰 값은 출력하지 않음)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import ig
for path, kw in [('me', {'fields': 'id,name'}), ('me/permissions', {}), ('debug_token', {'input_token': ig.TOKEN})]:
    try:
        r = ig.call('GET', path, **kw)
        if path == 'debug_token':
            d = r.get('data', {})
            r = {k: d.get(k) for k in ['app_id', 'type', 'application', 'expires_at', 'data_access_expires_at', 'is_valid', 'scopes', 'profile_id', 'user_id']}
        print(path, json.dumps(r, ensure_ascii=False))
    except Exception as e:
        print(path, '오류', e)
