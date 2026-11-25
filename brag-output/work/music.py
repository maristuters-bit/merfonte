# 90 BPM, B minor -> D major, 34 beats. Everything on one grid counted from frame 0.
import numpy as np, wave
SR = 48000; BPM = 90; B = 60 / BPM; BEATS = 34
DUR = BEATS * B; N = int(round(DUR * SR))
rng = np.random.default_rng(7)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def env_adsr(n, a, d, s, r, total):
    t = np.arange(n) / SR; e = np.ones(n)
    e = np.where(t < a, t / a, e)
    dd = (t >= a) & (t < a + d); e[dd] = 1 - (1 - s) * (t[dd] - a) / d
    e[(t >= a + d)] = s
    rel = t > total - r; e[rel] *= np.clip((total - t[rel]) / r, 0, 1)
    return e
def add(buf, start_s, sig):
    i = int(round(start_s * SR)); j = min(len(buf), i + len(sig))
    if i < len(buf): buf[i:j] += sig[:j - i]
def lowpass(x, fc):  # one-pole, vectorised in blocks via FFT filtering
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 4), len(x))
def highpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    h = (f / fc) ** 2 / np.sqrt(1 + (f / fc) ** 4); return np.fft.irfft(X * h, len(x))

# chords per bar (MIDI): Bm G D A Bm G D A | D
CH = [[47, 50, 54], [43, 47, 50], [50, 54, 57], [45, 49, 52],
      [47, 50, 54], [43, 47, 50], [50, 54, 57], [45, 49, 52], [50, 54, 57]]
ROOT = [35, 31, 38, 33, 35, 31, 38, 33, 38]

pad = np.zeros(N); keys = np.zeros(N); bass = np.zeros(N); perc = np.zeros(N); sfx = np.zeros(N)

# pad: soft additive voices, slow swell per bar
for bar, ch in enumerate(CH):
    st = bar * 4 * B; ln = min(4 * B + 1.2, DUR - st + 0.01)
    n = int(ln * SR); t = np.arange(n) / SR
    for m in ch + [ch[0] + 12]:
        for det in (-0.06, 0.06):
            f = hz(m + det)
            v = sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6)) / k ** 1.6 for k in (1, 2, 3, 4))
            add(pad, st, v * env_adsr(n, 1.1, 0.5, 0.85, 1.3, ln) * 0.045)

# felt keys: eighth-note arpeggio, warm harmonics, fast decay
def piano(m, ln=1.6, vel=1.0):
    n = int(ln * SR); t = np.arange(n) / SR; f = hz(m)
    v = sum(np.sin(2 * np.pi * f * k * t * (1 + 0.0004 * k * k)) * np.exp(-t * (2.2 + 1.6 * k)) / k ** 1.2 for k in range(1, 7))
    att = np.clip(t / 0.006, 0, 1)
    return v * att * vel
PAT = [0, 1, 2, 3, 2, 1, 3, 2]   # index into chord tones + octave
for e8 in range(BEATS * 2):
    beat = e8 / 2; bar = int(beat // 4)
    tones = [x + 12 for x in CH[bar]] + [CH[bar][0] + 24]
    if beat < 3 and e8 % 2: continue                 # sparse during the hook
    if beat >= 32: break                             # let the last chord ring
    vel = (0.55 if e8 % 2 else 0.8) * (0.75 if beat < 6 else 1)
    add(keys, beat * B, piano(tones[PAT[e8 % 8]], vel=vel))
add(keys, 32 * B, sum(piano(m + 12, 3.5, 0.6) for m in CH[8] + [CH[8][0] + 12]))

# bass + soft kick from the reveal (beat 6)
for bar in range(9):
    for half in (0, 2):
        beat = bar * 4 + half
        if beat < 6 or beat >= 34: continue
        ln = 2 * B; n = int(ln * SR); t = np.arange(n) / SR
        add(bass, beat * B, np.sin(2 * np.pi * hz(ROOT[bar]) * t) * env_adsr(n, 0.02, 0.3, 0.6, 0.3, ln) * 0.22)
for beat in range(6, 33, 2 if True else 1):
    if beat in (28,): pass
    n = int(0.5 * SR); t = np.arange(n) / SR
    f = 45 + 55 * np.exp(-t * 28); ph = 2 * np.pi * np.cumsum(f) / SR
    add(perc, beat * B, np.sin(ph) * np.exp(-t * 9) * (0.32 if beat % 4 == 2 else 0.24))
# brushed shaker on off-beats from beat 12, out for the outro hold
noise = highpass(rng.standard_normal(int(0.2 * SR)), 6000)
for beat in range(12, 31):
    n = len(noise); t = np.arange(n) / SR
    add(perc, (beat + 0.5) * B, noise * np.exp(-t * 38) * 0.045)

# water drops: a quick upward glide into a chord tone
def drop(m, vel=1.0):
    ln = 0.9; n = int(ln * SR); t = np.arange(n) / SR; f1 = hz(m)
    f = f1 * (0.55 + 0.45 * (1 - np.exp(-t * 70)))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + 0.25 * np.sin(2 * ph)) * np.exp(-t * 7) * np.clip(t / 0.003, 0, 1) * vel
add(sfx, 6 * B, drop(83, .5))                      # B5 — reveal
add(sfx, 12 * B, drop(78, .35))                    # F#5 — the name
for i, m in enumerate([81, 85, 88, 81, 85]):       # A C# E — one per icon, bar is A major... beats 19-23
    add(sfx, (19 + i) * B, drop(m - 12 + 12, .22))
add(sfx, 28 * B, drop(90, .22))                    # click
add(sfx, 29 * B, drop(86, .45))                    # D6 — outro
# swells into the reveal and the outro (filtered noise, in key with the pad underneath)
for end, ln in ((6 * B, 1.9), (29 * B, 1.5)):
    n = int(ln * SR); t = np.arange(n) / SR
    sw = lowpass(rng.standard_normal(n), 1800) * (t / ln) ** 2.5 * 0.05
    add(sfx, end - ln, sw)

def reverb(x, secs=2.4, mix=0.28):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 3.2); ir = lowpass(ir, 5000); ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n; F = 1 << (L - 1).bit_length()
    w = np.fft.irfft(np.fft.rfft(x, F) * np.fft.rfft(ir, F), F)[:len(x)]
    return x * (1 - mix) + w * mix * 1.4

mix = reverb(pad * 1.0 + keys * 0.14 + sfx * 0.55, mix=0.32) + bass * 0.8 + perc * 0.65 + reverb(sfx * 0.25, 3.0, 1.0) * 0.4
mix = lowpass(mix, 12000)
# fade the very end
t = np.arange(N) / SR; mix *= np.clip((DUR - t) / 0.9, 0, 1) ** 0.7
mix = np.tanh(mix / np.max(np.abs(mix)) * 1.1); mix *= 0.89 / np.max(np.abs(mix))
# stereo: slight width from a 12ms offset on the reverb-heavy pad
L = mix; R = np.concatenate([mix[:1], mix[:-1]])
st = np.stack([L, R], 1)
with wave.open('music.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype('<i2').tobytes())
print('wrote', DUR, 's')
