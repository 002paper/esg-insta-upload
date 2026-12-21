"""AI 영상 원본 오디오에서 목소리를 빼고(demucs) 또렷한 TTS 나레이션을 시간에 맞춰 다시 얹는다.
사용: python3 gen/revoice.py <폴더>  (폴더에 orig.wav, voice.json) → <폴더>/revoiced.m4a"""
import json, subprocess, sys, asyncio, os, glob
import edge_tts
F = sys.argv[1]
cfg = json.load(open(f'{F}/voice.json', encoding='utf-8'))
os.makedirs('/tmp/rv', exist_ok=True)
subprocess.run(['python3', '-m', 'demucs', '--two-stems=vocals', '-o', '/tmp/rv/sep', f'{F}/orig.wav'], check=True)
bed = glob.glob('/tmp/rv/sep/*/orig/no_vocals.wav')[0]
def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode())
async def tts(text, out):
    await edge_tts.Communicate(text, cfg['voice'], rate=cfg.get('rate', '+0%'), pitch=cfg.get('pitch', '+0Hz')).save(out)
inputs, filt = ['-i', bed], []
for i, L in enumerate(cfg['lines']):
    p = f'/tmp/rv/l{i}.mp3'
    asyncio.run(tts(L['text'], p))
    d, slot = dur(p), L['end'] - L['t']
    tempo = min(max(d / slot, 1.0), 1.6)
    print(f"{i}: {d:.2f}s / slot {slot:.2f}s -> atempo {tempo:.2f}")
    inputs += ['-i', p]
    ms = int(L['t'] * 1000)
    filt.append(f"[{i+1}:a]atempo={tempo:.3f},aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms},volume=1.6[v{i}]")
n = len(cfg['lines'])
filt.append('[0:a]volume=0.8[bed]')
filt.append('[bed]' + ''.join(f'[v{i}]' for i in range(n)) + f'amix=inputs={n+1}:duration=first:normalize=0,alimiter=limit=0.95[out]')
subprocess.run(['ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', ';'.join(filt), '-map', '[out]', '-c:a', 'aac', '-b:a', '192k', f'{F}/revoiced.m4a'], check=True)
subprocess.run(['cp', bed, f'{F}/bed.wav'])
