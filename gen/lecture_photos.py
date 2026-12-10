#!/usr/bin/env python3
"""실제 강의 사진 → 캐러셀 배경 사진 준비 (얼굴 흐림 포함)

사용자 규칙 (2026-12-10): 참가자 얼굴은 항상 흐리게, 강사 본인 얼굴만 그대로.

  python3 gen/lecture_photos.py <사진폴더> <강의id> [--keep 2:0,3:1] [--add 4:x,y,w,h] [--review 검토폴더]

  - 사진폴더의 jpg/jpeg/png/heic(가능하면)를 읽어 assets/photos/lec_<강의id>_<n>.jpg 로 저장
  - 회전(EXIF) 바로잡기, 위치정보 등 메타데이터 제거, 긴 변 1600px
  - 얼굴을 자동으로 찾아 흐림. 자동 검출은 놓치는 얼굴이 있으므로 검토 사진을 꼭 눈으로 확인
      --keep n:i,j    n번 사진의 i,j번 얼굴은 흐리지 않음 (강사 본인)
      --add  n:x,y,w,h 자동으로 못 찾은 부분을 추가로 흐림 (원본 1600px 기준 좌표, 여러 번 가능)
      --skip n        n번 사진은 쓰지 않음
  - 검토 폴더(기본 /tmp/lec_review/<id>)에 review_<n>.jpg : 빨강=흐림, 초록=유지, 번호 표시
"""
import argparse, glob, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = ('.jpg', '.jpeg', '.png', '.heic', '.webp')


def load(path):
    if path.lower().endswith('.heic'):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            print(f'HEIC 읽기 불가: pip install pillow-heif 후 다시 실행 ({path})'); return None
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    s = 1600 / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    return im


YUNET = os.path.join(ROOT, 'assets', 'models', 'face_detection_yunet_2023mar.onnx')


def detect(im):
    """YuNet(딥러닝) 우선, 모델이 없으면 Haar. 작은 얼굴도 잡도록 2배 확대본도 함께 검사"""
    import cv2
    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    except AttributeError:
        pass
    bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    if os.path.exists(YUNET):
        boxes = []
        for sc in (1.0, 2.0):
            img = cv2.resize(bgr, None, fx=sc, fy=sc) if sc != 1 else bgr
            det = cv2.FaceDetectorYN_create(YUNET, '', (img.shape[1], img.shape[0]), 0.55, 0.3, 5000)
            _, faces = det.detect(img)
            for f in (faces if faces is not None else []):
                boxes.append(tuple(int(v / sc) for v in f[:4]))
        return merge(boxes)
    print('(YuNet 모델 없음: Haar 사용, 놓치는 얼굴이 많으니 검토 필수)')
    g = cv2.equalizeHist(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY))
    d = cv2.data.haarcascades
    boxes = []
    mins = max(18, im.width // 70)
    for name in ['haarcascade_frontalface_default.xml', 'haarcascade_frontalface_alt2.xml']:
        c = cv2.CascadeClassifier(d + name)
        boxes += [tuple(b) for b in c.detectMultiScale(g, 1.08, 5, minSize=(mins, mins))]
    prof = cv2.CascadeClassifier(d + 'haarcascade_profileface.xml')
    boxes += [tuple(b) for b in prof.detectMultiScale(g, 1.08, 5, minSize=(mins, mins))]
    for x, y, w, h in prof.detectMultiScale(cv2.flip(g, 1), 1.08, 5, minSize=(mins, mins)):
        boxes.append((im.width - x - w, y, w, h))
    return merge(boxes)


def merge(boxes):
    out = []
    for b in sorted(boxes, key=lambda b: -b[2] * b[3]):
        x, y, w, h = b
        cx, cy = x + w / 2, y + h / 2
        if any(abs(cx - (o[0] + o[2] / 2)) < o[2] * 0.6 and abs(cy - (o[1] + o[3] / 2)) < o[3] * 0.6 for o in out):
            continue
        out.append(tuple(int(v) for v in b))
    return sorted(out, key=lambda b: (b[1] // 200, b[0]))


def blur(im, box):
    x, y, w, h = box
    px, py = int(w * 0.3), int(h * 0.35)
    x0, y0 = max(0, x - px), max(0, y - py)
    x1, y1 = min(im.width, x + w + px), min(im.height, y + h + py)
    reg = im.crop((x0, y0, x1, y1))
    k = max(4, (x1 - x0) // 10)
    small = reg.resize((max(1, reg.width // k), max(1, reg.height // k)), Image.BILINEAR)
    reg2 = small.resize(reg.size, Image.NEAREST).filter(ImageFilter.GaussianBlur(k * 0.6))
    mask = Image.new('L', reg.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, reg.width - 1, reg.height - 1), fill=255)
    im.paste(reg2, (x0, y0), mask.filter(ImageFilter.GaussianBlur(3)))


def parse_map(items, cast):
    m = {}
    for it in items or []:
        for part in it.split(';'):
            if not part.strip():
                continue
            n, v = part.split(':', 1)
            m.setdefault(int(n), []).append(cast(v))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('lid')
    ap.add_argument('--keep', action='append'); ap.add_argument('--add', action='append')
    ap.add_argument('--skip', default='')
    ap.add_argument('--no-blur', action='store_true', help='사용자가 이 강의는 동의를 받았다고 할 때만')
    ap.add_argument('--review')
    a = ap.parse_args()
    if not a.lid.replace('_', '').isalnum() or not a.lid.isascii():
        sys.exit('강의id 는 영문 소문자·숫자·_ 만 (예: 20261210_daejeon)')
    keep = {n: {int(i) for v in vs for i in v.split(',') if i} for n, vs in parse_map(a.keep, str).items()}
    add = parse_map(a.add, lambda v: tuple(int(t) for t in v.split(',')))
    skip = {int(s) for s in a.skip.split(',') if s}
    rev = a.review or f'/tmp/lec_review/{a.lid}'
    os.makedirs(rev, exist_ok=True)
    dst = os.path.join(ROOT, 'assets', 'photos')
    files = sorted(f for f in glob.glob(os.path.join(a.src, '*')) if f.lower().endswith(EXT))
    report, n = [], 0
    for f in files:
        im = load(f)
        if im is None:
            continue
        n += 1
        if n in skip:
            continue
        faces = [] if a.no_blur else detect(im)
        show = im.copy(); d = ImageDraw.Draw(show)
        for i, b in enumerate(faces):
            kept = i in keep.get(n, set())
            if not kept:
                blur(im, b)
            x, y, w, h = b
            col = (40, 220, 60) if kept else (255, 40, 40)
            d.rectangle((x, y, x + w, y + h), outline=col, width=4)
            d.text((x, max(0, y - 14)), str(i), fill=col)
        for b in add.get(n, []):
            blur(im, b)
            x, y, w, h = b
            d.rectangle((x, y, x + w, y + h), outline=(255, 160, 0), width=4)
        name = f'lec_{a.lid}_{n}'
        clean = Image.frombytes('RGB', im.size, im.tobytes())
        clean.save(os.path.join(dst, name + '.jpg'), 'JPEG', quality=88)
        show.thumbnail((1000, 1000)); show.save(os.path.join(rev, f'review_{n}.jpg'), quality=80)
        report.append({'n': n, 'file': os.path.basename(f), 'photo': name, 'size': im.size,
                       'faces': len(faces), 'kept': sorted(keep.get(n, [])), 'added': len(add.get(n, []))})
    cred = os.path.join(dst, 'CREDITS.txt'); line = f'lec_{a.lid}_*.jpg 강사 본인 강의 현장 사진 (참가자 얼굴 흐림)\n'
    if line not in open(cred, encoding='utf-8').read():
        open(cred, 'a', encoding='utf-8').write(line)
    json.dump(report, open(os.path.join(rev, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for r in report:
        print(f"{r['n']}. {r['file']} → {r['photo']}  얼굴 {r['faces']}개(유지 {r['kept']}), 추가 흐림 {r['added']}")
    print('검토 사진:', rev)


if __name__ == '__main__':
    main()
