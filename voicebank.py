#!/usr/bin/env python3
"""ミュセラ音源: 録音の自動切り分けと、切り貼り合成。

使い方:
  python3 voicebank.py slice <録音ファイル> [開始行]   # リスト順に切り分けて units/ に保存
  python3 voicebank.py synth "よみがなのぶんしょう" <出力.wav>  # ひらがな文を合成
  python3 voicebank.py oto [音源名]  # oto.ini生成＋UTAU用zip作成
"""
import os, subprocess, sys, wave
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
UNITS = os.path.join(BASE, 'units')
ROWS = [
    'あ い う え お か き く け こ'.split(),
    'さ し す せ そ た ち つ て と'.split(),
    'な に ぬ ね の は ひ ふ へ ほ'.split(),
    'ま み む め も や ゆ よ ら り る れ ろ わ を ん'.split(),
    'が ぎ ぐ げ ご ざ じ ず ぜ ぞ だ ぢ づ で ど ば び ぶ べ ぼ'.split(),
    'ぱ ぴ ぷ ぺ ぽ きゃ きゅ きょ しゃ しゅ しょ ちゃ ちゅ ちょ'.split(),
    'にゃ にゅ にょ ひゃ ひゅ ひょ みゃ みゅ みょ りゃ りゅ りょ'.split(),
    'ぎゃ ぎゅ ぎょ じゃ じゅ じょ ぢゃ ぢゅ ぢょ びゃ びゅ びょ ぴゃ ぴゅ ぴょ ふぁ ふぃ ふぇ ふぉ てぃ でぃ とぅ どぅ うぃ うぇ うぉ しぇ ちぇ じぇ'.split(),
]
ALL = [u for row in ROWS for u in row]
SR = 48000

def load_wav(path):
    tmp = '/tmp/vb_in.wav'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', path, '-ar', str(SR), '-ac', '1', tmp], check=True)
    wf = wave.open(tmp)
    data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(float) / 32768
    return data

def save_wav(path, data):
    wf = wave.open(path, 'wb')
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((np.clip(data, -1, 1) * 32767).astype(np.int16).tobytes())
    wf.close()

def segments(data, thresh=0.02, min_gap=0.35, min_len=0.08):
    """無音区間で発話セグメントを切り出す。"""
    env = np.abs(data)
    win = int(0.02 * SR)
    env = np.convolve(env, np.ones(win) / win, mode='same')
    active = env > thresh
    segs, start = [], None
    gap = 0
    for i, a in enumerate(active):
        if a:
            if start is None: start = i
            gap = 0
        elif start is not None:
            gap += 1
            if gap > min_gap * SR:
                end = i - gap
                if (end - start) / SR >= min_len:
                    segs.append((start, end))
                start, gap = None, 0
    if start is not None and (len(data) - start) / SR >= min_len:
        segs.append((start, len(data)))
    return segs

def cmd_slice(path, start_row=1):
    data = load_wav(path)
    segs = segments(data)
    labels = [u for row in ROWS[start_row - 1:] for u in row]
    print(f'検出セグメント: {len(segs)} / 期待ラベル数: {len(labels)}')
    os.makedirs(UNITS, exist_ok=True)
    pad = int(0.10 * SR)
    for (s, e), label in zip(segs, labels):
        unit = data[max(0, s - pad):e + pad]
        # 音量正規化
        peak = np.abs(unit).max()
        if peak > 0: unit = unit / peak * 0.8
        save_wav(os.path.join(UNITS, label + '.wav'), unit)
        print(label, f'{(e-s)/SR:.2f}s')
    if len(segs) != len(labels):
        print('警告: 数が合いません。言い直しや余分な音がある場合は調整が必要です。')

SMALL = set('ゃゅょぁぃぅぇぉ')
def parse_mora(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c in '、。！？ 　\n':
            out.append(c); i += 1; continue
        if i + 1 < len(text) and text[i + 1] in SMALL:
            out.append(text[i:i + 2]); i += 2
        else:
            out.append(c); i += 1
    return out

def load_unit(label):
    p = os.path.join(UNITS, label + '.wav')
    if not os.path.exists(p):
        return None
    wf = wave.open(p)
    return np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(float) / 32768

def cmd_synth(text, out_path, mora_sec=0.28):
    parts = []
    fade = int(0.005 * SR)
    for m in parse_mora(text):
        if m in '、。':
            parts.append(np.zeros(int(0.35 * SR))); continue
        if m in '！？':
            parts.append(np.zeros(int(0.3 * SR))); continue
        if m in ' 　\n':
            parts.append(np.zeros(int(0.15 * SR))); continue
        if m == 'っ':
            parts.append(np.zeros(int(0.12 * SR))); continue
        if m == 'ー':
            # 直前の母音を伸ばす代わりに短い無音で近似（要改善）
            parts.append(np.zeros(int(0.08 * SR))); continue
        unit = load_unit(m)
        if unit is None:
            print('未収録:', m); continue
        # ピッチを変えずに冒頭部分（子音＋母音の立ち上がり）を切り取る
        target = int(mora_sec * SR)
        # 立ち上がり（子音の頭）を検出して少し前から切り取る
        env = np.abs(unit)
        onset = int(np.argmax(env > 0.08 * env.max())) if env.max() > 0 else 0
        start = max(0, onset - int(0.01 * SR))
        unit = unit[start:start + target]
        if len(unit) < target:
            unit = np.pad(unit, (0, target - len(unit)))
        unit[:fade] *= np.linspace(0, 1, fade)
        unit[-fade:] *= np.linspace(1, 0, fade)
        parts.append(unit)
    audio = np.concatenate(parts) if parts else np.zeros(SR)
    save_wav(out_path, audio)
    print('saved', out_path, f'{len(audio)/SR:.1f}s')


def cmd_oto(name='Musella Alcyone'):
    """units/ の wav から oto.ini（原音設定の自動推定）と character.txt を生成し、
    OpenUtau/UTAU にインストールできる zip を作る。"""
    import zipfile
    lines = []
    for f in sorted(os.listdir(UNITS)):
        if not f.endswith('.wav'):
            continue
        label = f[:-4]
        wf = wave.open(os.path.join(UNITS, f))
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(float) / 32768
        dur = len(data) / SR * 1000
        env = np.abs(data)
        onset = int(np.argmax(env > 0.08 * env.max())) / SR * 1000 if env.max() > 0 else 0
        left = max(0, onset - 20)
        consonant = 120
        right = -(dur - left - 300) if dur - left > 300 else 0
        lines.append(f"{f}={label},{left:.0f},{consonant},{right:.0f},80,40")
    with open(os.path.join(UNITS, 'oto.ini'), 'w', encoding='shift_jis', errors='replace') as fh:
        fh.write('\r\n'.join(lines) + '\r\n')
    with open(os.path.join(UNITS, 'character.txt'), 'w') as fh:
        fh.write(f'name={name}\r\n')
    zip_path = os.path.join(BASE, 'voicebank-utau.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(UNITS)):
            z.write(os.path.join(UNITS, f), f)
    print(f'oto.ini: {len(lines)} entries / saved {zip_path}')

if __name__ == '__main__':
    if sys.argv[1] == 'slice':
        cmd_slice(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif sys.argv[1] == 'oto':
        cmd_oto(sys.argv[2] if len(sys.argv) > 2 else 'Musella Alcyone')
    elif sys.argv[1] == 'synth':
        cmd_synth(sys.argv[2], sys.argv[3])
