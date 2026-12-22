#!/usr/bin/env python3
"""캐러셀 → 릴스(숏폼) 영상 만들기

사용:
  python3 gen/make_reel.py <캐러셀 폴더> <출력 폴더> [--no-tts] [--subs]

캐러셀 폴더: slide_01.jpg ... + post.json (+ 있으면 reel.json)
출력 폴더:  reel.mp4 (1080x1920, 30fps, 나레이션), cover.jpg, narration.txt, post.json(kind=reel, 승인 전)

나레이션 대본
  - <캐러셀 폴더>/reel.json 의 "narration": ["1장 대사", "2장 대사", ...] 를 우선 사용
  - 없으면 post.json(제목·story·takeaway)에서 자동으로 만든다. 마지막 장은 강의 문의 안내.
음성: Microsoft Edge 신경망 TTS(edge-tts), 기본 ko-KR-SunHiNeural.
자막: 기본은 넣지 않음(사용자 기준 12-09: 나레이션만, 자막 불필요). --subs 를 주면 화면 아래에 자막을 넣는다.
--no-tts: 음성 없이 길이만 추정해 화면 확인용 영상을 만든다.

장면형(12-22 사용자 요청: 카드뉴스 넘기기 말고 전문가처럼 기획한 릴스)
  reel.json 에 "scenes" 가 있으면 캐러셀 장 대신 전체 화면 사진 장면으로 만든다.
  {"scenes": [{"photo": "사진이름" 또는 ["사진1", "사진2"], "text": "핵심어 한 줄([[강조]])", "say": "나레이션 한 문장"}, ...]}
  - 사진은 assets/photos/<이름>.jpg, 장면 안에서 약 2.6초마다 컷(사진 여러 장이면 번갈아), 확대·이동
  - 화면 글자는 장면당 한 줄. 설명은 나레이션(자막 없음)
"""
import asyncio, glob, json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VW, VH, FPS = 1080, 1920, 30
CARD_W, CARD_H, CARD_X, CARD_Y = 960, 1200, 60, 200   # 슬라이드 카드 위치 (위·아래 인스타 UI 피함)
SUB_Y = 1530                                          # 자막 중심 높이
GAP = 0.3                                             # 장 사이 쉼(초)
FADE = 0.35                                           # 장 전환(초)
TAIL = 1.5                                            # 마지막 장 여운(초)
VOICE = os.environ.get('REEL_VOICE', 'ko-KR-SunHiNeural')
RATE = os.environ.get('REEL_RATE', '+15%')
FD = '/usr/share/fonts/opentype/noto/'
CTA_LINE = '우리 팀에도 이런 이야기가 필요하다면, 프로필의 연락처 버튼으로 ESG 강의를 요청해 주세요.'


def font(size):
    return ImageFont.truetype(FD + 'NotoSansCJK-Bold.ttc', size, index=1)


def clean(s):
    return re.sub(r'\s+', ' ', s.replace('[[', '').replace(']]', '')).strip()


def auto_narration(post, n):
    """post.json 으로 장별 대사를 만든다 (reel.json 이 없을 때)."""
    lines = []
    title = clean(post.get('title_text') or ' '.join(post.get('title', [])))
    lines.append(title)
    for st in post.get('story', []):
        s = clean(st.get('head', ''))
        if st.get('body'):
            s += '. ' + clean(st['body'][0])
        lines.append(s)
    tk = post.get('takeaway')
    if tk:
        lines.append(clean(' '.join(tk.get('title', []))) + '. ' + clean(tk['items'][0]) if tk.get('items') else '')
    while len(lines) < n - 1:
        lines.append('')
    lines = lines[:n - 1] + [CTA_LINE]
    return lines


def chunks(text, maxlen=17):
    """자막 덩어리: 문장 단위로 나누고, 긴 건 어절로 줄바꿈 (한 덩어리 최대 2줄)."""
    parts = [p.strip() for p in re.split(r'(?<=[.?!])\s+', text) if p.strip()]
    out = []
    for p in parts:
        words, line, lines = p.split(' '), '', []
        for w in words:
            if line and len(line) + 1 + len(w) > maxlen:
                lines.append(line); line = w
            else:
                line = (line + ' ' + w).strip()
        if line:
            lines.append(line)
        for i in range(0, len(lines), 2):
            out.append('\n'.join(lines[i:i + 2]))
    return out


def sub_image(text):
    f = font(54)
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    box = d.multiline_textbbox((0, 0), text, font=f, spacing=14, align='center')
    tw, th = int(box[2] - box[0]) + 1, int(box[3] - box[1]) + 1
    pw, ph = 36, 24
    im = Image.new('RGBA', (tw + pw * 2, th + ph * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=22, fill=(0, 0, 0, 185))
    d.multiline_text((pw - box[0], ph - box[1]), text, font=f, fill=(255, 255, 255, 255), spacing=14, align='center')
    return im


def tts(text, path):
    import edge_tts
    async def run():
        await edge_tts.Communicate(text, VOICE, rate=RATE).save(path + '.raw.mp3')
    asyncio.run(run())
    # 앞뒤 무음 잘라내기 (장 사이 쉼은 GAP 으로 따로 줌)
    trim = 'silenceremove=start_periods=1:start_threshold=-45dB'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path + '.raw.mp3', '-af',
                    f'{trim},areverse,{trim},areverse', path], check=True)


def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def background(slide):
    s = max(VW / slide.width, VH / slide.height)
    bg = slide.resize((int(slide.width * s) + 1, int(slide.height * s) + 1), Image.BILINEAR)
    x, y = (bg.width - VW) // 2, (bg.height - VH) // 2
    bg = bg.crop((x, y, x + VW, y + VH)).filter(ImageFilter.GaussianBlur(40))
    return ImageEnhance.Brightness(bg).enhance(0.45)


def card_mask():
    m = Image.new('L', (CARD_W, CARD_H), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), radius=28, fill=255)
    return m


def shadow():
    sh = Image.new('RGBA', (VW, VH), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((CARD_X, CARD_Y + 14, CARD_X + CARD_W, CARD_Y + CARD_H + 14), radius=30,
                                         fill=(0, 0, 0, 150))
    return sh.filter(ImageFilter.GaussianBlur(22))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    no_tts = '--no-tts' in sys.argv
    with_subs = '--subs' in sys.argv
    global CARD_Y
    if not with_subs:  # 자막 자리가 필요 없으면 카드를 화면 가운데로
        CARD_Y = (VH - CARD_H) // 2
    src, out = args[0], args[1]
    os.makedirs(out, exist_ok=True)
    slides = sorted(glob.glob(os.path.join(src, 'slide_*.jpg')))
    rs = sorted(glob.glob(os.path.join(src, 'reel_*.jpg')))  # 12-22: 글자 줄인 릴스용 장이 있으면 그것을 씀
    if rs and len(rs) == len(slides) and '--full-text' not in sys.argv:
        slides = rs
    post = json.load(open(os.path.join(src, 'post.json'), encoding='utf-8'))
    rj = os.path.join(src, 'reel.json')
    rjd = json.load(open(rj, encoding='utf-8')) if os.path.exists(rj) else {}
    if rjd.get('scenes'):
        return make_scenes(rjd, post, src, out, no_tts)
    if rjd.get('slides'):  # 12-15 규칙: 릴스는 20초 이내, 3~4장만 (1부터 센 장 번호)
        slides = [slides[k - 1] for k in rjd['slides']]
    n = len(slides)
    lines = rjd['narration'] if rjd else auto_narration(post, n)
    assert len(lines) == n, f'대사 {len(lines)}개 ≠ 슬라이드 {n}장'

    tmp = tempfile.mkdtemp()
    # 1) 음성
    durs, wavs = [], []
    for i, text in enumerate(lines):
        p = os.path.join(tmp, f'seg{i}.mp3')
        if text and not no_tts:
            tts(text, p)
            d = duration(p)
        else:
            d = max(1.6, len(text) / 7.0)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono',
                            '-t', f'{d:.3f}', p], check=True)
        durs.append(d); wavs.append(p)
    # 장별 구간: 앞뒤 쉼 포함
    starts, t = [], 0.0
    spans = []
    for i, d in enumerate(durs):
        lead = 0.25 if i == 0 else GAP / 2
        tail = TAIL if i == n - 1 else GAP / 2
        starts.append(t)
        spans.append((t, t + lead, t + lead + d, t + lead + d + tail))  # 장 시작, 말 시작, 말 끝, 장 끝
        t += lead + d + tail
    total = t

    # 2) 오디오 합치기 (말 시작 시각에 맞춰 배치)
    audio = os.path.join(tmp, 'voice.m4a')
    inputs, filt = [], []
    for i, p in enumerate(wavs):
        inputs += ['-i', p]
        ms = int(spans[i][1] * 1000)
        filt.append(f'[{i}:a]aresample=44100,adelay={ms}|{ms}[a{i}]')
    filt.append(''.join(f'[a{i}]' for i in range(n)) + f'amix=inputs={n}:normalize=0,apad,atrim=0:{total:.3f}[out]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filt), '-map', '[out]',
                    '-c:a', 'aac', '-b:a', '160k', audio], check=True)

    # 3) 자막 일정: 대사 안에서 글자 수 비율로 나눔
    subs = []  # (시작, 끝, 이미지)
    for i, text in enumerate(lines if with_subs else []):
        cs = chunks(text)
        if not cs:
            continue
        a, b = spans[i][1], spans[i][2]
        tot = sum(len(c.replace('\n', '')) for c in cs)
        cur = a
        for c in cs:
            dd = (b - a) * len(c.replace('\n', '')) / tot
            subs.append((cur, cur + dd + (0.15 if c is cs[-1] else 0), sub_image(c)))
            cur += dd

    # 4) 화면
    imgs = [Image.open(p).convert('RGB') for p in slides]
    bgs = [background(im) for im in imgs]
    mask, sh = card_mask(), shadow()
    base = []  # 장별 배경+그림자
    for bg in bgs:
        b = bg.convert('RGBA'); b.alpha_composite(sh); base.append(b.convert('RGB'))

    def frame_of(i, local, dur):
        """i번째 장, 장 안에서 local초 지난 화면. 천천히 확대(1.00→1.05)."""
        z = 1.0 + 0.05 * (local / max(dur, 0.1))
        im = imgs[i]
        cw, ch = im.width / z, im.width / z * CARD_H / CARD_W
        if ch > im.height:
            ch = im.height; cw = ch * CARD_W / CARD_H
        x0, y0 = (im.width - cw) / 2, (im.height - ch) / 2
        card = im.resize((CARD_W, CARD_H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        f = base[i].copy()
        f.paste(card, (CARD_X, CARD_Y), mask)
        return f

    video = os.path.join(tmp, 'video.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{VW}x{VH}',
                           '-r', str(FPS), '-i', '-', '-i', audio, '-c:v', 'libx264', '-preset', 'medium', '-crf', '20',
                           '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-shortest', '-movflags', '+faststart', video],
                          stdin=subprocess.PIPE)
    nf = int(round(total * FPS))
    for k in range(nf):
        tt = k / FPS
        i = max(j for j in range(n) if spans[j][0] <= tt + 1e-9)
        s0, _, _, s3 = spans[i]
        dur = s3 - s0 + FADE
        f = frame_of(i, tt - s0 + FADE, dur)
        if i > 0 and tt - s0 < FADE:  # 앞 장에서 부드럽게 전환
            p0, _, _, p3 = spans[i - 1]
            prev = frame_of(i - 1, tt - p0 + FADE, p3 - p0 + FADE)
            f = Image.blend(prev, f, ease((tt - s0) / FADE))
        elif i == 0 and tt < 0.4:  # 첫 장 페이드인
            f = Image.blend(Image.new('RGB', (VW, VH)), f, ease(tt / 0.4))
        for a, b, si in subs:
            if a <= tt < b:
                fr = f.convert('RGBA')
                al = ease(min((tt - a) / 0.12, (b - tt) / 0.12, 1.0))
                if al < 1:
                    si = si.copy(); si.putalpha(si.getchannel('A').point(lambda v: int(v * al)))
                fr.alpha_composite(si, ((VW - si.width) // 2, SUB_Y - si.height // 2))
                f = fr.convert('RGB')
                break
        ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode:
        sys.exit('ffmpeg 실패')

    shutil.copy(video, os.path.join(out, 'reel.mp4'))
    frame_of(0, 0, 1).save(os.path.join(out, 'cover.jpg'), quality=92)
    with open(os.path.join(out, 'narration.txt'), 'w', encoding='utf-8') as fp:
        for i, text in enumerate(lines):
            fp.write(f'{i + 1}장 ({spans[i][0]:.1f}초~): {text}\n')
    meta = {k: post.get(k) for k in ['topic', 'source_url', 'title_text', 'hashtags', 'theme', 'style']}
    meta.update(kind='reel', source_folder=os.path.relpath(os.path.abspath(src), ROOT), duration=round(total, 1),
                voice=VOICE, approved=False, status='draft')
    op = os.path.join(out, 'post.json')
    if os.path.exists(op):  # 기존 예약 정보(승인·시각)는 유지
        old = json.load(open(op, encoding='utf-8'))
        old.update({k: v for k, v in meta.items() if k not in ('approved', 'status')})
        meta = old
    json.dump(meta, open(op, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    cap_src = os.path.join(src, 'caption.txt')
    if os.path.exists(cap_src) and not os.path.exists(os.path.join(out, 'caption.txt')):
        shutil.copy(cap_src, os.path.join(out, 'caption.txt'))
    print(f'완료: {out}/reel.mp4 ({total:.1f}초, {n}장)')


SHOT = 2.6     # 컷 최대 길이(초)
XF = 0.18      # 컷 전환(초)
TEXT_Y = 520   # 화면 글자 위치(위 인스타 UI 아래, 가운데보다 위)


def photo_full(name):
    p = os.path.join(ROOT, 'assets', 'photos', f'{name}.jpg')
    im = Image.open(p).convert('RGB') if name and os.path.exists(p) else Image.new('RGB', (VW, VH), (30, 38, 32))
    s = max(VW * 1.18 / im.width, VH * 1.18 / im.height)  # 움직일 여유
    return im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)


def grad_layer():
    g = Image.new('RGBA', (VW, VH), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for y in range(VH):  # 위 글자 자리·아래 인스타 UI 자리만 살짝 어둡게
        a = 0
        if y < 900:
            a = int(120 * max(0.0, 1 - abs(y - TEXT_Y) / 420))
        if y > VH * 0.72:
            a = max(a, int(150 * (y - VH * 0.72) / (VH * 0.28)))
        d.line((0, y, VW, y), fill=(0, 0, 0, a))
    return g


def text_layer(text):
    """핵심어 한 줄(필요하면 두 줄): 흰 굵은 글씨 + [[강조]] 연두, 검정 테두리."""
    lay = Image.new('RGBA', (VW, VH), (0, 0, 0, 0))
    if not text:
        return lay
    d = ImageDraw.Draw(lay)
    fo = font(92)
    lines = text.split('\n')
    y = TEXT_Y - len(lines) * 60
    for ln in lines:
        parts = re.split(r'(\[\[.*?\]\])', ln)
        segs = [(p[2:-2], (182, 242, 58)) if p.startswith('[[') else (p, (255, 255, 255)) for p in parts if p]
        w = sum(d.textlength(t, font=fo) for t, _ in segs)
        while w > VW - 120 and fo.size > 60:
            fo = font(fo.size - 4); w = sum(d.textlength(t, font=fo) for t, _ in segs)
        x = (VW - w) / 2
        for t, c in segs:
            d.text((x, y), t, font=fo, fill=c, stroke_width=7, stroke_fill=(0, 0, 0))
            x += d.textlength(t, font=fo)
        y += int(fo.size * 1.3)
    sh = lay.getchannel('A').filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.55))
    out = Image.new('RGBA', (VW, VH), (0, 0, 0, 0))
    out.putalpha(sh)
    out.alpha_composite(lay)
    return out


def make_scenes(rjd, post, src, out, no_tts):
    scenes = rjd['scenes']
    tmp = tempfile.mkdtemp()
    durs, wavs = [], []
    for i, sc in enumerate(scenes):
        text = sc.get('say', '')
        p = os.path.join(tmp, f'seg{i}.mp3')
        if text and not no_tts:
            tts(text, p); d = duration(p)
        else:
            d = max(1.6, len(text) / 7.0)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono',
                            '-t', f'{d:.3f}', p], check=True)
        durs.append(d); wavs.append(p)
    n = len(scenes)
    spans, t = [], 0.0
    for i, d in enumerate(durs):
        lead = 0.15 if i == 0 else 0.12
        tail = 1.0 if i == n - 1 else 0.12
        spans.append((t, t + lead, t + lead + d, t + lead + d + tail)); t += lead + d + tail
    total = t
    audio = os.path.join(tmp, 'voice.m4a')
    inputs, filt = [], []
    for i, p in enumerate(wavs):
        inputs += ['-i', p]; ms = int(spans[i][1] * 1000)
        filt.append(f'[{i}:a]aresample=44100,adelay={ms}|{ms}[a{i}]')
    filt.append(''.join(f'[a{i}]' for i in range(n)) + f'amix=inputs={n}:normalize=0,apad,atrim=0:{total:.3f}[out]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filt), '-map', '[out]',
                    '-c:a', 'aac', '-b:a', '160k', audio], check=True)
    # 컷 나누기: 장면을 SHOT 이하로 쪼개고 사진을 번갈아 쓴다
    cache, shots = {}, []  # (시작, 끝, 사진, 장면 번호, 움직임 번호)
    mv = 0
    for i, sc in enumerate(scenes):
        ph = sc.get('photo'); ph = ph if isinstance(ph, list) else [ph]
        a, b = spans[i][0], spans[i][3]
        k = max(1, -(-int((b - a) * 100) // int(SHOT * 100)))
        for j in range(k):
            shots.append((a + (b - a) * j / k, a + (b - a) * (j + 1) / k, ph[j % len(ph)], i, mv)); mv += 1
        for name in ph:
            if name not in cache:
                cache[name] = photo_full(name)
    texts = [text_layer(sc.get('text', '')) for sc in scenes]
    grad = grad_layer()
    moves = [(-1, 0, 1), (1, 0, -1), (0, -1, 1), (0, 1, -1)]  # (x방향, y방향, 확대 방향)

    def shot_frame(sh, tt):
        a, b, name, i, m = sh
        im = cache[name]
        u = ease((tt - a) / max(b - a, 0.1)) * 0.6 + (tt - a) / max(b - a, 0.1) * 0.4
        dx, dy, dz = moves[m % 4]
        z = 1.0 + 0.07 * (u if dz > 0 else 1 - u)
        cw = im.width / 1.18 / z
        ch = cw * VH / VW
        if ch > im.height:
            ch = im.height; cw = ch * VW / VH
        mx, my = (im.width - cw) / 2, (im.height - ch) / 2
        x0 = mx + dx * mx * (u - 0.5) * 0.9
        y0 = my + dy * my * (u - 0.5) * 0.9
        f = im.resize((VW, VH), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert('RGBA')
        f.alpha_composite(grad)
        return f

    def frame(tt):
        k = max(j for j in range(len(shots)) if shots[j][0] <= tt + 1e-9)
        sh = shots[k]
        f = shot_frame(sh, tt)
        if k > 0 and tt - sh[0] < XF:
            f = Image.blend(shot_frame(shots[k - 1], tt), f, ease((tt - sh[0]) / XF))
        i = sh[3]
        tl = texts[i]
        a = spans[i][0]
        al = ease(min(1.0, (tt - a) / 0.2))
        if al < 1:
            tl = tl.copy(); tl.putalpha(tl.getchannel('A').point(lambda v: int(v * al)))
        f.alpha_composite(tl, (0, int((1 - al) * 24)))
        d = ImageDraw.Draw(f)
        d.text((60, 96), 'ESG TOUR', font=font(30), fill=(255, 255, 255))
        d.rectangle((0, 0, int(VW * tt / total), 8), fill=(182, 242, 58))  # 진행 막대
        if tt < 0.3:
            f = Image.blend(Image.new('RGBA', (VW, VH), (0, 0, 0, 255)), f, ease(tt / 0.3))
        return f.convert('RGB')

    video = os.path.join(tmp, 'video.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{VW}x{VH}',
                           '-r', str(FPS), '-i', '-', '-i', audio, '-c:v', 'libx264', '-preset', 'medium', '-crf', '20',
                           '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-shortest', '-movflags', '+faststart', video],
                          stdin=subprocess.PIPE)
    for k in range(int(round(total * FPS))):
        ff.stdin.write(frame(k / FPS).tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode:
        sys.exit('ffmpeg 실패')
    os.makedirs(out, exist_ok=True)
    shutil.copy(video, os.path.join(out, 'reel.mp4'))
    frame(0.6).save(os.path.join(out, 'cover.jpg'), quality=92)
    with open(os.path.join(out, 'narration.txt'), 'w', encoding='utf-8') as fp:
        for i, sc in enumerate(scenes):
            fp.write(f'{i + 1}장면 ({spans[i][0]:.1f}초~) [{clean(sc.get("text", ""))}] {sc.get("say", "")}\n')
    meta = {k: post.get(k) for k in ['topic', 'source_url', 'title_text', 'hashtags', 'theme', 'style']}
    meta.update(kind='reel', mode='scenes', source_folder=os.path.relpath(os.path.abspath(src), ROOT),
                duration=round(total, 1), shots=len(shots), voice=VOICE, approved=False, status='draft')
    op = os.path.join(out, 'post.json')
    if os.path.exists(op):
        old = json.load(open(op, encoding='utf-8'))
        old.update({k: v for k, v in meta.items() if k not in ('approved', 'status')})
        meta = old
    json.dump(meta, open(op, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    cap_src = os.path.join(src, 'caption.txt')
    if os.path.exists(cap_src) and not os.path.exists(os.path.join(out, 'caption.txt')):
        shutil.copy(cap_src, os.path.join(out, 'caption.txt'))
    print(f'완료: {out}/reel.mp4 ({total:.1f}초, 장면 {n}개, 컷 {len(shots)}개)')


if __name__ == '__main__':
    main()
