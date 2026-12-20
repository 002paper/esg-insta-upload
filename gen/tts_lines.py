"""lines.json(문장 목록)을 문장별 mp3로 만든다: <폴더>/tts/line_01.mp3 ...
2D 애니메이션 릴스처럼 영상은 따로 그리고 나레이션만 필요할 때 쓴다."""
import asyncio, json, os, subprocess, sys
import edge_tts

folder = sys.argv[1]
cfg = json.load(open(os.path.join(folder, 'lines.json'), encoding='utf-8'))
out = os.path.join(folder, 'tts'); os.makedirs(out, exist_ok=True)
trim = 'silenceremove=start_periods=1:start_threshold=-45dB'
for i, text in enumerate(cfg['lines'], 1):
    p = os.path.join(out, f'line_{i:02d}.mp3')
    async def run():
        await edge_tts.Communicate(text, cfg.get('voice', 'ko-KR-SunHiNeural'),
                                   rate=cfg.get('rate', '+0%'), pitch=cfg.get('pitch', '+0Hz')).save(p + '.raw.mp3')
    asyncio.run(run())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p + '.raw.mp3', '-af',
                    f'{trim},areverse,{trim},areverse', p], check=True)
    os.remove(p + '.raw.mp3')
    print('ok', p)
