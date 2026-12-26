#!/usr/bin/env python3
"""ESG 투어 캐러셀 생성기 (1080x1350, JPG)

사용법:
  python3 gen/make_carousel.py queue/2026-12-10/1/post.json
  → 같은 폴더에 slide_01.jpg ... 와 preview.png 생성

post.json 주요 항목:
  theme  : olive | navy | terra | mono      (컬러 테스트)
  style  : list | qa | number               (요약 방식 테스트)
  cta    : A | B (강의 문의 문구 테스트), L (실제 강의 후기 전용)
  tag, title[], subtitle, source, summary[], points[], takeaway{title, items[]}
  points 형식
    list   : {"head": "...", "body": ["...", "..."]}
    qa     : {"q": "...", "a": ["...", "..."]}
    number : {"num": "30%", "label": "...", "body": ["..."]}
"""
import glob, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FD = '/usr/share/fonts/opentype/noto/'
FONTS = {
    'sr': FD + 'NotoSerifCJK-Regular.ttc', 'sb': FD + 'NotoSerifCJK-Bold.ttc',
    'r': FD + 'NotoSansCJK-Regular.ttc', 'b': FD + 'NotoSansCJK-Bold.ttc',
    'k': FD + 'NotoSansCJK-Black.ttc',
}
_fc = {}
def F(kind, size):
    key = (kind, size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONTS[kind], size, index=1)
    return _fc[key]

W, H = 1080, 1350
M = 80  # 좌우 여백
HANDLE = '@esgtour.official'
BRAND = 'ESG TOUR'

# bg: 진한 배경, deep: 더 진한 배경, light: 밝은 종이, ink: 밝은 면 글자, soft: 보조 글자,
# accent: 강조, line: 구분선, texture: 종이 질감 세기, head: 제목 서체(sb=명조, k=고딕 블랙)
THEMES = {
    'olive': dict(bg=(110, 117, 86), deep=(74, 80, 60), light=(239, 232, 216), ink=(52, 56, 42),
                  soft=(120, 124, 104), accent=(110, 117, 86), line=(214, 206, 186), texture=1.0,
                  head='sb', body='sr', name='올리브 종이'),
    'navy': dict(bg=(26, 44, 70), deep=(15, 27, 45), light=(238, 242, 241), ink=(20, 32, 50),
                 soft=(96, 110, 128), accent=(72, 178, 150), line=(206, 216, 218), texture=0.35,
                 head='k', body='r', name='딥네이비·민트'),
    'terra': dict(bg=(178, 96, 66), deep=(120, 62, 42), light=(246, 237, 225), ink=(70, 40, 28),
                  soft=(150, 110, 90), accent=(178, 96, 66), line=(230, 212, 196), texture=0.8,
                  head='sb', body='sr', name='테라코타 웜톤'),
    'mono': dict(bg=(22, 22, 22), deep=(0, 0, 0), light=(246, 246, 243), ink=(18, 18, 18),
                 soft=(118, 118, 118), accent=(18, 18, 18), line=(220, 220, 216), texture=0.0,
                 head='k', body='r', name='흑백 미니멀'),
}

CTA = {
    'A': dict(tag='ESG LECTURE', title=['우리 조직에도', 'ESG 강의가', '필요하다면'],
              body=['관광·지역·기업 맞춤 ESG 강의와', '워크숍을 진행합니다.'],
              action='프로필 → 연락처 버튼으로 바로 문의'),
    'B': dict(tag='CONTACT', title=['오늘 내용,', '우리 팀과', '함께 나눠볼까요?'],
              body=['임직원·공무원·관광업 종사자 대상', 'ESG 실무 강의 요청을 받고 있어요.'],
              action='프로필의 [연락처] 버튼 한 번이면 끝'),
    # 실제 강의 후기 게시물 (lecture) 전용
    'L': dict(tag='ESG LECTURE', title=['이 강의,', '우리 기관에서도', '듣고 싶다면'],
              body=['기관·기업·지자체 맞춤으로', '현장 강의와 워크숍을 진행해요.'],
              action='프로필 → 연락처 버튼으로 바로 문의'),
}


def paper(color, strength, seed):
    if strength <= 0:
        return Image.new('RGB', (W, H), color)
    r = np.random.default_rng(seed)
    acc = np.zeros((H, W))
    for s, a in [(8, 26), (30, 18), (120, 10)]:
        n = r.normal(0, 1, (H // s + 2, W // s + 2))
        im = Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype('uint8')).resize((W, H), Image.BICUBIC)
        acc += (np.asarray(im.filter(ImageFilter.GaussianBlur(2)), dtype=float) / 255 - 0.5) * a
    n = r.normal(0, 1, (H // 40, W // 40))
    im = Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype('uint8')).resize((W, H), Image.BILINEAR).filter(ImageFilter.EMBOSS)
    acc += (np.asarray(im, dtype=float) - 128) * 0.18
    acc += r.normal(0, 3, (H, W))
    out = np.clip(np.array(color, dtype=float)[None, None, :] + acc[..., None] * strength, 0, 255).astype('uint8')
    return Image.fromarray(out, 'RGB')


def wrap(d, s, font, maxw):
    """한글 줄바꿈: 띄어쓰기 기준, 한 단어가 너무 길면 글자 단위."""
    out, cur = [], ''
    for word in s.split(' '):
        t = (cur + ' ' + word).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
            continue
        if cur:
            out.append(cur)
        cur = ''
        for ch in word:
            if d.textlength(cur + ch, font=font) > maxw and cur:
                out.append(cur); cur = ch
            else:
                cur += ch
    if cur:
        out.append(cur)
    return out


def block(d, x, y, items, font, fill, maxw, gap=1.5):
    for s in items:
        for ln in wrap(d, s, font, maxw):
            d.text((x, y), ln, font=font, fill=fill)
            y += int(font.size * gap)
    return y


def fit_title(d, items, kind, size, maxw, minsize=48):
    while size > minsize and any(d.textlength(s, font=F(kind, size)) > maxw for s in items):
        size -= 4
    return F(kind, size)


class Deck:
    def __init__(self, post):
        if isinstance(post.get('title'), str):
            post['title'] = [post['title']]
        self.p = post
        self.t = THEMES[post.get('theme', 'olive')]
        self.style = post.get('style', 'list')
        self.seed = abs(hash(post.get('id', 'x'))) % 1000

    # 공통 요소
    def canvas(self, dark, k):
        t = self.t
        return paper(t['bg'] if dark else t['light'], t['texture'] * (1 if dark else 0.7), self.seed + k)

    def chrome(self, d, n, total, dark):
        t = self.t
        c = t['light'] if dark else t['soft']
        d.text((M, 62), BRAND, font=F('b', 26), fill=c)
        fo = F('r', 26); w = d.textlength(HANDLE, font=fo)
        d.text((W - M - w, 62), HANDLE, font=fo, fill=c)
        d.line((M, 108, W - M, 108), fill=c, width=1)
        s = f'{n:02d} / {total:02d}'
        d.text((M, H - 90), s, font=fo, fill=c)
        if n < total:
            a = '넘겨서 보기  →'; w = d.textlength(a, font=fo)
            d.text((W - M - w, H - 90), a, font=fo, fill=c)

    def pill(self, d, x, y, s, color, size=24):
        fo = F('b', size); w = d.textlength(s, font=fo)
        d.rounded_rectangle((x, y, x + w + 56, y + size + 28), radius=(size + 28) // 2, outline=color, width=2)
        d.text((x + 28, y + 11), s, font=fo, fill=color)

    def card(self, im, box, color, k):
        x0, y0, x1, y1 = box
        if self.t['texture'] > 0:
            sh = Image.new('L', (W, H), 0)
            ImageDraw.Draw(sh).rectangle((x0 + 10, y0 + 18, x1 + 10, y1 + 18), fill=110)
            im.paste(Image.new('RGB', (W, H), (30, 32, 24)), (0, 0), sh.filter(ImageFilter.GaussianBlur(22)))
            im.paste(paper(color, 0.55 * self.t['texture'], self.seed + 50 + k).crop((0, 0, x1 - x0, y1 - y0)), (x0, y0))
        else:
            ImageDraw.Draw(im).rectangle(box, fill=color)
        return ImageDraw.Draw(im)

    # 슬라이드
    def cover(self, n, total):
        t, p = self.t, self.p
        im = self.canvas(True, 1); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, True)
        d = self.card(im, (110, 190, 970, 1190), t['light'], 1)
        d.text((160, 235), p.get('issue', 'ESG × TOURISM'), font=F('r', 24), fill=t['soft'])
        self.pill(d, 160, 300, p.get('tag', 'ESG NEWS'), t['accent'])
        fo = fit_title(d, p['title'], t['head'], 88, 760)
        y = 390
        for i, s in enumerate(p['title']):
            d.text((160, y), s, font=fo, fill=t['accent'] if i == 0 else t['ink'])
            y += int(fo.size * 1.28)
        y += 30
        d.line((160, y, 920, y), fill=t['line'], width=2)
        y = block(d, 160, y + 34, [p.get('subtitle', '')], F(t['body'], 38), t['soft'], 760, 1.45)
        if p.get('source'):
            d.text((160, 1110), p['source'], font=F('r', 24), fill=t['soft'])
        return im

    def summary(self, n, total):
        t, p = self.t, self.p
        im = self.canvas(True, 2); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, True)
        self.pill(d, M, 170, 'WHAT HAPPENED', t['light'])
        d.text((M, 262), '무슨 일이', font=F(t['head'], 80), fill=t['light'])
        d.text((M, 366), '있었나요?', font=F(t['head'], 80), fill=t['light'])
        d = self.card(im, (M, 540, W - M, 1180), t['light'], 2)
        y = 600
        for i, s in enumerate(p.get('summary', [])[:4]):
            d.text((M + 50, y), f'0{i + 1}', font=F('sb' if t['head'] == 'sb' else 'k', 40), fill=t['accent'])
            y = block(d, M + 140, y + 4, [s], F(t['body'], 34), t['ink'], W - 2 * M - 190, 1.5) + 34
        return im

    def point(self, n, total, i, pt, dark):
        t = self.t
        im = self.canvas(dark, 10 + i); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, dark)
        tc = t['light'] if dark else t['ink']
        sc = t['light'] if dark else t['soft']
        ac = t['light'] if dark else t['accent']
        self.pill(d, M, 170, {'qa': f'Q{i + 1}', 'number': pt.get('label', f'POINT {i + 1}')}.get(self.style, f'POINT {i + 1:02d}'), ac)
        if self.style == 'list':
            num = f'{i + 1:02d}'
            fo = F('sb' if t['head'] == 'sb' else 'k', 170)
            w = d.textlength(num, font=fo)
            faint = tuple(int(a * 0.75 + b * 0.25) for a, b in zip(t['bg'] if dark else t['light'], tc))
            d.text((W - M - w, 120), num, font=fo, fill=faint)
        # 내용 높이를 먼저 재고 화면 가운데(위쪽 살짝)에 배치
        probe = ImageDraw.Draw(Image.new('RGB', (W, H)))
        h = self.point_body(probe, 0, pt, tc, sc, ac) 
        y0 = max(290, 250 + (1200 - 250 - h) // 2 - 40)
        self.point_body(d, y0, pt, tc, sc, ac)
        return im

    def point_body(self, d, y, pt, tc, sc, ac):
        t = self.t
        y0 = y
        if self.style == 'qa':
            fo = fit_title(d, [pt['q']], t['head'], 68, W - 2 * M)
            y = block(d, M, y, [pt['q']], fo, tc, W - 2 * M, 1.35) + 60
            d.text((M, y - 4), 'A.', font=F('k', 64), fill=ac)
            y = block(d, M + 100, y + 8, pt['a'], F(t['body'], 40), sc, W - 2 * M - 100, 1.65)
        elif self.style == 'number':
            fo = fit_title(d, [pt['num']], 'k', 240, W - 2 * M, 100)
            d.text((M - 6, y - int(fo.size * 0.2)), pt['num'], font=fo, fill=ac)
            y += int(fo.size * 1.05)
            d.line((M, y, W - M, y), fill=sc, width=2)
            y = block(d, M, y + 44, [pt.get('head', '')], F(t['head'], 58), tc, W - 2 * M, 1.35) + 30
            y = block(d, M, y, pt['body'], F(t['body'], 40), sc, W - 2 * M, 1.65)
        else:
            fo = fit_title(d, [pt['head']], t['head'], 76, W - 2 * M)
            y = block(d, M, y, [pt['head']], fo, tc, W - 2 * M - 40, 1.32) + 50
            d.line((M, y, M + 120, y), fill=ac, width=6)
            y = block(d, M, y + 54, pt['body'], F(t['body'], 40), sc, W - 2 * M, 1.65)
        return y - y0

    def takeaway(self, n, total):
        t, p = self.t, self.p
        tk = p.get('takeaway', {})
        im = self.canvas(False, 30); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, False)
        self.pill(d, M, 170, 'FOR TOURISM', t['accent'])
        fo = fit_title(d, tk.get('title', ['관광 현장에서는', '이렇게 봐요']), t['head'], 76, W - 2 * M)
        y = 262
        for s in tk.get('title', ['관광 현장에서는', '이렇게 봐요']):
            d.text((M, y), s, font=fo, fill=t['ink']); y += int(fo.size * 1.3)
        y += 40
        for i, s in enumerate(tk.get('items', [])[:3]):
            lines = wrap(d, s, F('b', 34), W - 2 * M - 180)
            h = max(130, 60 + len(lines) * 50)
            d = self.card(im, (M, y, W - M, y + h), t['line'], 31 + i)
            d.rectangle((M, y, M + 22, y + h), fill=t['accent'])
            d.text((M + 56, y + 34), f'0{i + 1}', font=F('k', 44), fill=t['accent'])
            yy = y + (h - len(lines) * 50) // 2 - 4
            for ln in lines:
                d.text((M + 160, yy), ln, font=F('b', 34), fill=t['ink']); yy += 50
            y += h + 22
        return im

    def cta(self, n, total):
        t = self.t
        c = CTA[self.p.get('cta', 'A')]
        im = self.canvas(True, 40); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, True)
        self.pill(d, M, 170, c['tag'], t['light'])
        y = 270
        for s in c['title']:
            d.text((M, y), s, font=F(t['head'], 84), fill=t['light']); y += 110
        y = block(d, M, y + 30, c['body'], F(t['body'], 36), t['light'], W - 2 * M, 1.55) + 50
        # 프로필 연락처 버튼 모양
        d = self.card(im, (M, y, W - M, y + 330), t['light'], 41)
        d.ellipse((M + 50, y + 50, M + 160, y + 160), fill=t['bg'])
        d.text((M + 76, y + 70), 'ESG', font=F('k', 30), fill=t['light'])
        d.text((M + 190, y + 62), HANDLE, font=F('b', 34), fill=t['ink'])
        d.text((M + 190, y + 112), 'ESG 강의 · 지속가능 관광', font=F('r', 28), fill=t['soft'])
        bw = (W - 2 * M - 100 - 20) // 2
        bx = M + 50; by = y + 200
        d.rounded_rectangle((bx, by, bx + bw, by + 76), radius=14, fill=t['line'])
        d.text((bx + bw / 2 - d.textlength('팔로우', font=F('b', 30)) / 2, by + 18), '팔로우', font=F('b', 30), fill=t['ink'])
        bx2 = bx + bw + 20
        d.rounded_rectangle((bx2, by, bx2 + bw, by + 76), radius=14, fill=t['bg'])
        d.text((bx2 + bw / 2 - d.textlength('연락처', font=F('b', 30)) / 2, by + 18), '연락처', font=F('b', 30), fill=t['light'])
        # 손가락 대신 화살표 표시
        d.polygon([(bx2 + bw - 40, by + 100), (bx2 + bw - 60, by + 130), (bx2 + bw - 20, by + 130)], fill=t['bg'])
        d = ImageDraw.Draw(im)
        d.text((M, y + 370), c['action'], font=F('b', 36), fill=t['light'])
        return im

    def story_slide(self, n, total, i, st, dark):
        """이야기형 장: 단계 라벨 + 완결된 문장 제목 + 설명. 요약 방식(style)에 따라 표현만 바뀜."""
        t = self.t
        im = self.canvas(dark, 10 + i); d = ImageDraw.Draw(im)
        self.chrome(d, n, total, dark)
        tc = t['light'] if dark else t['ink']
        sc = t['light'] if dark else t['soft']
        ac = t['light'] if dark else t['accent']
        if not dark:  # 밝은 장 본문은 더 진하게 (가독성)
            sc = tuple(int(a * 0.7 + b * 0.3) for a, b in zip(t['ink'], t['soft']))
        label = st.get('label', f'{i + 1}')
        self.pill(d, M, 170, f'{i + 1:02d}  {label}', ac)
        maxw = W - 2 * M
        probe = ImageDraw.Draw(Image.new('RGB', (W, H)))

        def body(dr, y):
            y0 = y
            if self.style == 'number' and st.get('num'):
                fo = fit_title(dr, [st['num']], 'k', 200, maxw, 90)
                dr.text((M - 4, y - int(fo.size * 0.18)), st['num'], font=fo, fill=ac)
                y += int(fo.size * 1.05)
                dr.line((M, y, W - M, y), fill=sc, width=2)
                y += 40
            head = st['q'] if self.style == 'qa' and st.get('q') else st['head']
            if self.style == 'qa' and st.get('q'):
                dr.text((M, y), 'Q.', font=F('k', 56), fill=ac)
                y = block(dr, M + 90, y, [head], F(t['head'], 54), tc, maxw - 90, 1.35) + 36
                dr.text((M, y - 2), 'A.', font=F('k', 56), fill=ac)
                y = block(dr, M + 90, y + 6, st['body'], F(t['body'], 38), sc, maxw - 90, 1.62)
            else:
                y = block(dr, M, y, [head], F(t['head'], 60), tc, maxw, 1.32) + 40
                dr.line((M, y, M + 110, y), fill=ac, width=6)
                y = block(dr, M, y + 46, st['body'], F(t['body'], 38), sc, maxw, 1.62)
            return y - y0

        h = body(probe, 0)
        body(d, max(270, 250 + (1200 - 250 - h) // 2 - 30))
        return im

    def build(self):
        if self.p.get('story'):
            story = self.p['story'][:6]
            has_tk = bool(self.p.get('takeaway'))
            total = 1 + len(story) + (1 if has_tk else 0) + 1
            slides = [self.cover(1, total)]
            for i, st in enumerate(story):
                slides.append(self.story_slide(2 + i, total, i, st, dark=(i % 2 == 0)))
            if has_tk:
                slides.append(self.takeaway(total - 1, total))
            slides.append(self.cta(total, total))
            return slides
        pts = self.p.get('points', [])[:5]
        total = 2 + len(pts) + 1 + 1
        slides = [self.cover(1, total), self.summary(2, total)]
        for i, pt in enumerate(pts):
            slides.append(self.point(3 + i, total, i, pt, dark=(i % 2 == 1)))
        slides.append(self.takeaway(total - 1, total))
        slides.append(self.cta(total, total))
        return slides


def photos_of(post):
    ph = set((post.get('photos') or {}).values()) | {s.get('photo') for s in post.get('story', [])}
    ph.discard(None)
    return ph


def photo_ids():
    """이름 → Unsplash 사진 ID (같은 사진을 다른 이름으로 받아도 잡아내기 위해)."""
    ids = {}
    cr = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'photos', 'CREDITS.txt')
    if os.path.exists(cr):
        for ln in open(cr, encoding='utf-8'):
            parts = ln.split()
            if len(parts) >= 2 and '/photos/' in parts[1]:
                ids[parts[0].rsplit('.', 1)[0]] = parts[1].rstrip('/').split('/photos/')[-1]
    return ids


def check_photo_reuse(post, out):
    """사용자 규칙(12-11): 한 번 쓴 사진은 다른 게시물에 다시 쓰지 않는다."""
    if os.environ.get('ALLOW_PHOTO_REUSE') == '1':
        return
    qroot = os.path.dirname(os.path.dirname(out))
    if os.path.basename(qroot) != 'queue':
        return
    me = os.path.relpath(out, qroot)
    ids = photo_ids()
    key = lambda n: ids.get(n, n)
    mine = {key(n): n for n in photos_of(post)}
    clash = {}
    for f in glob.glob(os.path.join(qroot, '*', '*', 'post.json')):
        rel = os.path.relpath(os.path.dirname(f), qroot)
        base = rel[:-5] if rel.endswith('-reel') else rel  # 같은 게시물의 릴스만 예외
        if base == me:
            continue
        try:
            other = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for k in set(mine) & {key(n) for n in photos_of(other)}:
            clash.setdefault(mine[k], []).append(rel)
    if clash:
        raise SystemExit(f'사진 중복(다른 게시물에서 이미 씀): {clash}  → 새 사진으로 바꾸세요')


def main(path):
    post = json.load(open(path, encoding='utf-8'))
    out = os.path.dirname(os.path.abspath(path))
    if post.get('theme') == 'photo':
        check_photo_reuse(post, out)
    if post.get('theme') == 'photo':
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from photo_deck import PhotoDeck
        slides = PhotoDeck(post, F, wrap, HANDLE, BRAND).build(CTA[post.get('cta', 'A')])
    else:
        slides = Deck(post).build()
    reel = []
    if post.get('theme') == 'photo':  # 릴스용: 글자 줄인 같은 장(make_reel 이 reel_*.jpg 를 먼저 씀)
        reel = PhotoDeck(post, F, wrap, HANDLE, BRAND, minimal=True).build(CTA[post.get('cta', 'A')])
    for f in os.listdir(out):
        if (f.startswith('slide_') or f.startswith('reel_')) and f.endswith('.jpg'):
            os.remove(os.path.join(out, f))
    for i, im in enumerate(slides, 1):
        im.save(os.path.join(out, f'slide_{i:02d}.jpg'), 'JPEG', quality=90)
    for i, im in enumerate(reel, 1):
        im.save(os.path.join(out, f'reel_{i:02d}.jpg'), 'JPEG', quality=90)
    cols = 5
    rows = (len(slides) + cols - 1) // cols
    pv = Image.new('RGB', (cols * 216, rows * 270), (255, 255, 255))
    for i, im in enumerate(slides):
        pv.paste(im.resize((216, 270)), ((i % cols) * 216, (i // cols) * 270))
    pv.save(os.path.join(out, 'preview.png'))
    post['count'] = len(slides)
    json.dump(post, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(f'{path}: {len(slides)}장 생성')


if __name__ == '__main__':
    for p in sys.argv[1:]:
        main(p)
