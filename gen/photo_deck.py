"""사진 배경형 캐러셀 (theme: photo)

참고 스타일: 행사 홍보 포스트. 사진 전면 배경 + 어두운 그라데이션,
흰색 굵은 고딕 제목, 형광 연두 강조(단어·라벨 상자), 인용형 보조문.

post.json:
  photos: {"cover": "kyoto_bus", ...}  → assets/photos/<이름>.jpg
  story[i].photo: 장별 사진 이름 (없으면 cover 사진)
  제목·head 안의 [[단어]] 는 연두색 강조
"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, M = 1080, 1350, 80
LIME = (182, 242, 58)
WHITE = (255, 255, 255)
SOFTW = (225, 228, 222)
DARK = (14, 17, 14)


def load_photo(name):
    p = os.path.join(ROOT, 'assets', 'photos', f'{name}.jpg')
    if not name or not os.path.exists(p):
        return Image.new('RGB', (W, H), (30, 38, 32))
    im = Image.open(p).convert('RGB')
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def overlay(im, strength=1.0, blur=0):
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    im = ImageEnhance.Brightness(im).enhance(0.85)
    g = Image.new('L', (1, H))
    for y in range(H):
        t = y / H
        # 위는 살짝, 가운데 아래로 갈수록 진하게
        a = 120 + 110 * max(0, (t - 0.25) / 0.75)
        g.putpixel((0, y), int(min(255, a * strength)))
    g = g.resize((W, H))
    black = Image.new('RGB', (W, H), DARK)
    return Image.composite(black, im, g)


GRAD_START = float(os.environ.get('COVER_GRAD_START', 0.32))  # 그라데이션 시작 높이(0~1)
GRAD_MAX = int(os.environ.get('COVER_GRAD_MAX', 250))           # 맨 아래 검정 진하기(0~255)


def cover_overlay(im):
    """표지용: 사진 위쪽은 밝게 그대로, 아래쪽만 검정 그라데이션 (피드가 어둡지 않게)."""
    g = Image.new('L', (1, H))
    for y in range(H):
        t = y / H
        if t < 0.14:          # 맨 위 로고·진행막대 읽히게 아주 살짝
            a = 70 * (1 - t / 0.14)
        elif t < GRAD_START:  # 사진 그대로
            a = 0
        else:                 # 아래로 갈수록 진한 검정
            u = (t - GRAD_START) / (1 - GRAD_START)
            a = GRAD_MAX * min(1, u ** 0.85 * 1.15)
        g.putpixel((0, y), int(min(255, a)))
    g = g.resize((W, H))
    black = Image.new('RGB', (W, H), (8, 10, 9))
    return Image.composite(black, im, g)


def tokens(text):
    """'[[강조]]는 일반' → 단어 목록. 단어 = [(조각, 강조여부), ...] (조사가 강조어에 붙어 있으면 띄우지 않음)"""
    words, cur, hl, i = [], [], False, 0
    buf = ''
    def flush_seg():
        nonlocal buf
        if buf:
            cur.append((buf, hl)); buf = ''
    while i < len(text):
        if text.startswith('[[', i):
            flush_seg(); hl = True; i += 2; continue
        if text.startswith(']]', i):
            flush_seg(); hl = False; i += 2; continue
        ch = text[i]
        if ch == ' ':
            flush_seg()
            if cur:
                words.append(cur); cur = []
        else:
            buf += ch
        i += 1
    flush_seg()
    if cur:
        words.append(cur)
    return words


def rich(d, x, y, text, font, maxw, color=WHITE, hcolor=LIME, gap=1.28):
    lines, cur, curw = [], [], 0
    sp = d.textlength(' ', font=font)
    for w in tokens(text):
        ww = sum(d.textlength(t, font=font) for t, _ in w)
        if cur and curw + sp + ww > maxw:
            lines.append(cur); cur, curw = [], 0
        cur.append(w); curw += (sp if curw else 0) + ww
    if cur:
        lines.append(cur)
    for ln in lines:
        xx = x
        for w in ln:
            for t, h in w:
                d.text((xx, y), t, font=font, fill=hcolor if h else color)
                xx += d.textlength(t, font=font)
            xx += sp
        y += int(font.size * gap)
    return y


TITLE_SIZE = 84
NUM_SIZE = 64  # 제목과 같은 크기(12-11 사용자: 숫자만 너무 크다)


def rich_lines(d, text, font, maxw):
    """[[강조]] 표시를 유지한 채 maxw 안으로 줄을 나눠 문자열 목록으로 돌려준다."""
    out, cur, curw = [], [], 0
    sp = d.textlength(' ', font=font)
    for w in text.split(' '):
        ww = d.textlength(w.replace('[[', '').replace(']]', ''), font=font)
        if cur and curw + sp + ww > maxw:
            out.append(' '.join(cur)); cur, curw = [], 0
        cur.append(w); curw += (sp if curw else 0) + ww
    if cur:
        out.append(' '.join(cur))
    # 강조가 줄을 넘어가면 양쪽 줄에서 닫고 연다
    fixed, open_ = [], False
    for ln in out:
        s = ('[[' if open_ else '') + ln
        open_ = s.count('[[') > s.count(']]')
        fixed.append(s + (']]' if open_ else ''))
    return fixed


def balanced(d, s, font, maxw, wrapf):
    """줄 끝에 한두 단어만 남지 않게, 줄 수는 그대로 두고 폭을 줄여 고르게 나눈다."""
    lines = wrapf(d, s, font, maxw)
    if len(lines) < 2:
        return lines
    best, w = lines, maxw
    while w > maxw * 0.55:
        w -= 20
        cand = wrapf(d, s, font, w)
        if len(cand) != len(lines):
            break
        best = cand
    return best


def plain(d, x, y, items, font, maxw, color, gap=1.55, wrapf=None):
    for s in items:
        for ln in balanced(d, s, font, maxw, wrapf):
            d.text((x, y), ln, font=font, fill=color)
            y += int(font.size * gap)
        y += int(font.size * 0.35)
    return y


class PhotoDeck:
    def __init__(self, post, F, wrap, handle, brand, minimal=False):
        # minimal: 릴스용 장(12-22 분석: 화면 글자 줄이기). 장마다 제목 한 줄만, 설명은 나레이션으로.
        self.minimal = minimal
        self.p, self.F, self.wrap = post, F, wrap
        self.handle, self.brand = handle, brand
        self.style = post.get('style', 'list')
        self.photos = post.get('photos', {})

    def chrome(self, d, n, total):
        F = self.F
        d.text((M, 64), self.brand, font=F('k', 28), fill=WHITE)
        if self.minimal:
            return
        fo = F('b', 26); w = d.textlength(self.handle, font=fo)
        d.text((W - M - w, 66), self.handle, font=fo, fill=SOFTW)
        # 진행 막대
        bw = (W - 2 * M - (total - 1) * 8) / total
        for i in range(total):
            x = M + i * (bw + 8)
            d.rectangle((x, 120, x + bw, 126), fill=LIME if i < n else (90, 96, 88))
        if n < total:
            a = '넘겨서 보기  →'; fo = F('b', 28); w = d.textlength(a, font=fo)
            d.text((W - M - w, H - 96), a, font=fo, fill=LIME)
        d.text((M, H - 96), f'{n:02d} / {total:02d}', font=F('b', 28), fill=SOFTW)

    def label(self, d, x, y, text, filled=True, size=30):
        fo = self.F('k', size); w = d.textlength(text, font=fo)
        if filled:
            d.rectangle((x, y, x + w + 36, y + size + 26), fill=LIME)
            d.text((x + 18, y + 9), text, font=fo, fill=DARK)
        else:
            d.rounded_rectangle((x, y, x + w + 40, y + size + 24), radius=(size + 24) // 2, outline=LIME, width=3)
            d.text((x + 20, y + 9), text, font=fo, fill=LIME)
        return y + size + 26

    def cover(self, n, total):
        F, p = self.F, self.p
        im = cover_overlay(load_photo(self.photos.get('cover')))
        d = ImageDraw.Draw(im)
        self.chrome(d, n, total)
        # 제목은 아래 검정 영역에 크게
        # 피드 통일감: 제목 크기 고정(줄이 길면 줄여서 맞추지 않고 다음 줄로 넘김)
        fo = F('k', TITLE_SIZE)
        lines = []
        for s in p['title']:
            lines += rich_lines(d, s, fo, W - 2 * M)
        sub = '' if self.minimal else p.get('subtitle', '')
        subf = F('b', 36)
        sub_lines = self.wrap(d, sub, subf, W - 2 * M - 30)
        chip_h = 0 if self.minimal else 26 + 24
        block_h = len(lines) * int(fo.size * 1.22) + 30 + len(sub_lines) * int(subf.size * 1.5) + 34 + chip_h
        y = H - 160 - block_h
        for s in lines:
            y = rich(d, M, y, s, fo, 10 ** 6, gap=1.22)
        y += 30
        if sub_lines:
            d.rectangle((M, y + 4, M + 8, y + len(sub_lines) * int(subf.size * 1.5) - 6), fill=LIME)
        for ln in sub_lines:
            d.text((M + 30, y), ln, font=subf, fill=SOFTW); y += int(subf.size * 1.5)
        y += 34
        if self.minimal:
            return im
        # 작은 태그 칩 (제목 아래)
        x = M
        for t in [p.get('tag', 'ESG × TOURISM')] + ([p['source'].replace('출처 · ', '')] if p.get('source') else []):
            fo2 = F('b', 24); w = d.textlength(t, font=fo2)
            if x + w + 36 > W - M:
                break
            d.rounded_rectangle((x, y, x + w + 36, y + chip_h), radius=chip_h // 2, outline=(235, 235, 230), width=2)
            d.text((x + 18, y + 11), t, font=fo2, fill=WHITE)
            x += w + 36 + 14
        return im

    def story(self, n, total, i, st):
        F = self.F
        im = overlay(load_photo(st.get('photo') or self.photos.get('cover')), 1.12, blur=2)
        d = ImageDraw.Draw(im)
        self.chrome(d, n, total)
        maxw = W - 2 * M
        # 본문 높이 계산 후 아래쪽 정렬
        probe = ImageDraw.Draw(Image.new('RGB', (W, H)))

        def draw(dr, y):
            y0 = y
            if not self.minimal:
                y = self.label(dr, M, y, f"{i + 1:02d}  {st.get('label', '')}") + 40
            if self.style == 'number' and st.get('num'):
                fo = F('k', NUM_SIZE)  # 모든 장 같은 크기
                while dr.textlength(st['num'], font=fo) > maxw and fo.size > 90:
                    fo = F('k', fo.size - 10)
                dr.text((M, y), st['num'], font=fo, fill=LIME)
                y += int(fo.size * 1.28)
            if self.style == 'qa' and st.get('q'):
                y = rich(dr, M, y, 'Q. ' + st['q'], F('k', 58), maxw, gap=1.3) + 26
                body_items = st['body']
                dr.text((M, y), 'A.', font=F('k', 44), fill=LIME)
                y = plain(dr, M + 70, y + 2, body_items, F('b', 38), maxw - 70, SOFTW, wrapf=self.wrap)
            else:
                y = rich(dr, M, y, st['head'], F('k', 64), maxw, gap=1.28) + 30
                if self.minimal:
                    return y - y0
                y = plain(dr, M, y, ((['“' + st['body'][0] + '”'] + st['body'][1:]) if st.get('quote') else st['body']), F('b', 38), maxw, SOFTW, wrapf=self.wrap)
            return y - y0

        h = draw(probe, 0)
        draw(d, max(200, H - 160 - h))
        return im

    def takeaway(self, n, total):
        F, p = self.F, self.p
        tk = p.get('takeaway', {})
        im = overlay(load_photo(self.photos.get('end') or self.photos.get('cover')), 1.3, blur=6)
        d = ImageDraw.Draw(im)
        self.chrome(d, n, total)
        y = self.label(d, M, 200, '한 문장으로 정리') + 50
        for s in tk.get('title', []):
            y = rich(d, M, y, s, F('k', 70), W - 2 * M, gap=1.25)
        y += 50
        for k, s in enumerate([] if self.minimal else tk.get('items', [])[:3]):
            d.text((M, y), f'{k + 1}', font=F('k', 54), fill=LIME)
            yy = plain(d, M + 70, y + 8, [s], F('b', 38), W - 2 * M - 70, WHITE, wrapf=self.wrap)
            y = max(yy, y + 80) + 20
        return im

    def cta(self, n, total, cta):
        F = self.F
        im = overlay(load_photo(self.photos.get('end') or self.photos.get('cover')), 1.45, blur=8)
        d = ImageDraw.Draw(im)
        self.chrome(d, n, total)
        y = self.label(d, M, 200, cta['tag'], filled=False, size=26) + 50
        for s in cta['title']:
            d.text((M, y), s, font=F('k', 80), fill=WHITE); y += 104
        y += 20
        if self.minimal:
            d.text((M, y + 20), cta['action'], font=F('k', 44), fill=LIME)
            return im
        y = plain(d, M, y, cta['body'], F('b', 36), W - 2 * M, SOFTW, wrapf=self.wrap) + 40
        # 프로필 카드
        d.rounded_rectangle((M, y, W - M, y + 300), radius=28, fill=(250, 250, 248))
        d.ellipse((M + 44, y + 44, M + 154, y + 154), fill=DARK)
        d.text((M + 66, y + 80), 'ESG', font=F('k', 32), fill=LIME)
        d.text((M + 184, y + 58), self.handle, font=F('k', 36), fill=DARK)
        d.text((M + 184, y + 108), 'ESG 강의 · 지속가능 관광', font=F('r', 28), fill=(90, 90, 90))
        bw = (W - 2 * M - 88 - 20) // 2; bx = M + 44; by = y + 190
        d.rounded_rectangle((bx, by, bx + bw, by + 74), radius=14, fill=(232, 232, 228))
        t = '팔로우'; d.text((bx + bw / 2 - d.textlength(t, font=F('b', 30)) / 2, by + 18), t, font=F('b', 30), fill=DARK)
        bx2 = bx + bw + 20
        d.rounded_rectangle((bx2, by, bx2 + bw, by + 74), radius=14, fill=LIME)
        t = '연락처'; d.text((bx2 + bw / 2 - d.textlength(t, font=F('k', 30)) / 2, by + 18), t, font=F('k', 30), fill=DARK)
        d.text((M, y + 340), cta['action'], font=F('k', 38), fill=LIME)
        return im

    def build(self, cta):
        story = self.p.get('story', [])[:6]
        has_tk = bool(self.p.get('takeaway'))
        total = 1 + len(story) + (1 if has_tk else 0) + 1
        out = [self.cover(1, total)]
        for i, st in enumerate(story):
            out.append(self.story(2 + i, total, i, st))
        if has_tk:
            out.append(self.takeaway(total - 1, total))
        out.append(self.cta(total, total, cta))
        return out
