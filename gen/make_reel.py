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


if __name__ == '__main__':
    main()
