#!/usr/bin/env python3
"""
Generates booming, godlike QSound stereo + cathedral-reverb + sub-octave harmonic
arcade announcer voice WAVs for Nazarene: Way of the Cross ULTRA!
Uses Windows SAPI TTS + custom CPS-2/Cathedral DSP pipeline (44.1 kHz 16-bit Stereo).
"""
import os
import subprocess
import wave
import struct
import math
import tempfile

ROOT = r"c:\Users\adam\code\Nazarene"
OUT_DIR = os.path.join(ROOT, "assets", "ultra", "voices")
os.makedirs(OUT_DIR, exist_ok=True)

# (filename, spoken_text, sapi_rate, pitch_ratio, mode)
# mode: "god" = booming thunderous Almighty cathedral voice; "devil" = sinister infernal pitch-shifted growl; "arcade" = hype CPS-2 announcer
LINES = [
    ("voice_title_ultra.wav",     "Nazarene! Way of the Cross... Ultra!",         -2, 0.80, "god"),
    ("voice_go_forth.wav",        "Go forth... and conquer!",                     -2, 0.81, "god"),
    ("voice_wrath_almighty.wav",  "Wrath of the Almighty!",                       -2, 0.78, "god"),
    ("voice_lion_judah.wav",      "Behold! The Lion of Judah!",                   -2, 0.79, "god"),
    ("voice_smite_him.wav",       "Smite Him!",                                   -3, 0.76, "god"),
    ("voice_sins_forgiven.wav",   "Sins forgiven... permanently!",                -2, 0.80, "god"),
    ("voice_divine_judgment.wav", "Divine Judgment!",                             -2, 0.78, "god"),
    ("voice_tables_turned.wav",   "Tables turned!",                               -1, 0.83, "arcade"),
    ("voice_miracle_combo.wav",   "Miracle Combo!",                                0, 0.86, "arcade"),
    ("voice_feed_multitude.wav",  "Feed the Multitude!",                          -1, 0.82, "god"),
    ("voice_resurrect.wav",       "Shalt thou rise again?!",                      -2, 0.78, "god"),
    ("voice_risen.wav",           "He is Risen!",                                 -2, 0.80, "god"),
    ("voice_holy_roller.wav",     "Holy Roller... Jackpot!",                      -1, 0.84, "arcade"),
    ("voice_hosanna.wav",         "Hosanna in the Highest!",                      -2, 0.82, "god"),
    ("voice_devil_taunt.wav",     "Feel the sting of the pit! Ha ha ha!",         -2, 0.70, "devil"),
    ("voice_false_mercy.wav",     "Kneel, my son... and accept my mercy.",        -3, 0.76, "god"),
    # Mission Overview & Per-Board Stage-Start Callouts!
    ("voice_mission_1.wav",       "Mission One!",                                 -2, 0.79, "god"),
    ("voice_mission_2.wav",       "Mission Two!",                                 -2, 0.79, "god"),
    ("voice_mission_3.wav",       "Mission Three!",                               -2, 0.79, "god"),
    ("voice_mission_4.wav",       "Mission Four!",                                -2, 0.79, "god"),
    ("voice_mission_5.wav",       "Mission Five! Final Conflict!",                -2, 0.78, "god"),
    ("voice_board_01.wav",        "Mission One! Stage One! Fight!",               -1, 0.81, "god"),
    ("voice_board_02.wav",        "Mission One! Stage Two! Fight!",               -1, 0.81, "god"),
    ("voice_board_03.wav",        "Mission One! Stage Three! Fight!",             -1, 0.81, "god"),
    ("voice_board_04.wav",        "Mission Two! Stage One! Fight!",               -1, 0.81, "god"),
    ("voice_board_05.wav",        "Mission Two! Stage Two! Fight!",               -1, 0.81, "god"),
    ("voice_board_06.wav",        "Mission Two! Stage Three! Fight!",             -1, 0.81, "god"),
    ("voice_board_07.wav",        "Mission Three! Stage One! Fight!",             -1, 0.81, "god"),
    ("voice_board_08.wav",        "Mission Three! Stage Two! Fight!",             -1, 0.81, "god"),
    ("voice_board_09.wav",        "Mission Three! Stage Three! Fight!",           -1, 0.81, "god"),
    ("voice_board_10.wav",        "Mission Four! Stage One! Fight!",              -1, 0.81, "god"),
    ("voice_board_11.wav",        "Mission Four! Stage Two! Fight!",              -1, 0.81, "god"),
    ("voice_board_12.wav",        "Mission Four! Stage Three! Fight!",            -1, 0.81, "god"),
    ("voice_board_13.wav",        "Mission Five! Golgotha Summit! Fight!",        -2, 0.79, "god"),
]


def read_wav_mono(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        nch = w.getnchannels()
        sw = w.getsampwidth()
        nframes = w.getnframes()
        raw = w.readframes(nframes)
    samples = []
    if sw == 2:
        vals = struct.unpack("<" + "h" * (len(raw) // 2), raw)
        for i in range(0, len(vals), nch):
            samples.append(vals[i] / 32768.0)
    elif sw == 1:
        for i in range(0, len(raw), nch):
            samples.append((raw[i] - 128) / 128.0)
    return sr, samples


def resample_linear(samples, src_rate, dst_rate, pitch_ratio):
    step = (src_rate / float(dst_rate)) * pitch_ratio
    out_len = max(1, int(len(samples) / step))
    out = [0.0] * out_len
    n = len(samples)
    for i in range(out_len):
        pos = i * step
        idx = int(pos)
        frac = pos - idx
        s0 = samples[idx] if idx < n else 0.0
        s1 = samples[idx + 1] if (idx + 1) < n else s0
        out[i] = s0 + (s1 - s0) * frac
    return out


def trim_silence(samples, thresh=0.010, pad=500):
    n = len(samples)
    start = 0
    while start < n and abs(samples[start]) < thresh:
        start += 1
    end = n - 1
    while end > start and abs(samples[end]) < thresh:
        end -= 1
    start = max(0, start - pad)
    end = min(n, end + pad)
    return samples[start:end] if end > start else samples


def dsp_godlike_voice(mono_44k, mode="god"):
    """
    Applies thunderous sub-octave chest resonance, chorus/celestial doubling,
    warm CPS-2 DAC drive, and huge QSound stereo cathedral hall reverb!
    """
    n = len(mono_44k)
    lp = 0.0
    hp_prev = 0.0
    voiced = [0.0] * n

    # Dual-voice detuned chorus buffer for "Voice of Many Waters" godlike thickness
    chorus_delay_base = int(44100 * 0.014)

    for i, x in enumerate(mono_44k):
        lp += 0.028 * (x - lp)  # Deep ~200 Hz chest authority
        hi = x - hp_prev
        hp_prev = x * 0.80 + hp_prev * 0.20

        # Sub-octave harmonic (octave divider via half-rate sample + lowpass)
        sub_idx = i // 2
        sub = mono_44k[sub_idx] * (0.34 if mode != "arcade" else 0.20) if sub_idx < n else 0.0

        # Subtle chorus voice (modulated 11..17ms delay)
        mod = int(chorus_delay_base + math.sin(i * 0.00045) * 110)
        c_sample = mono_44k[i - mod] if i >= mod else 0.0

        if mode == "devil":
            # Infernal ring-mod growl + heavy sub + distortion
            growl = x * (0.82 + 0.28 * math.sin(2.0 * math.pi * 58.0 * i / 44100.0))
            s = growl * 1.15 + lp * 1.05 + sub * 0.42 + c_sample * 0.35 + hi * 0.45
            s = math.tanh(s * 2.15)
        elif mode == "god":
            # Thunderous Almighty Voice of Many Waters
            s = x * 1.10 + lp * 0.95 + hi * 0.62 + sub * 0.32 + c_sample * 0.42
            s = math.tanh(s * 1.75)
        else:
            # Crisp CPS-2 Hype Announcer
            s = x * 1.12 + lp * 0.82 + hi * 0.68 + sub * 0.22 + c_sample * 0.25
            s = math.tanh(s * 1.68)

        # Subtle 13-bit arcade DAC character
        s = round(s * 4096.0) / 4096.0
        voiced[i] = s

    # Cathedral / Arena Stereo Reverb Tail (0.42s for God, 0.30s for Arcade)
    tail = int(44100 * (0.44 if mode != "arcade" else 0.30))
    total = n + tail
    left = [0.0] * total
    right = [0.0] * total

    if mode == "god" or mode == "devil":
        taps_l = [
            (0, 0.96),
            (int(44100 * 0.013), 0.24),
            (int(44100 * 0.047), 0.30),
            (int(44100 * 0.109), 0.20),
            (int(44100 * 0.189), 0.13),
            (int(44100 * 0.295), 0.08),
            (int(44100 * 0.390), 0.04),
        ]
        taps_r = [
            (int(44100 * 0.005), 0.94),
            (int(44100 * 0.029), 0.26),
            (int(44100 * 0.067), 0.28),
            (int(44100 * 0.137), 0.19),
            (int(44100 * 0.223), 0.12),
            (int(44100 * 0.325), 0.07),
            (int(44100 * 0.415), 0.04),
        ]
    else:
        taps_l = [(0, 0.96), (int(44100 * 0.011), 0.20), (int(44100 * 0.043), 0.26), (int(44100 * 0.097), 0.14), (int(44100 * 0.163), 0.07)]
        taps_r = [(int(44100 * 0.004), 0.94), (int(44100 * 0.029), 0.22), (int(44100 * 0.061), 0.25), (int(44100 * 0.119), 0.13), (int(44100 * 0.187), 0.06)]

    for i in range(n):
        v = voiced[i]
        for d, g in taps_l:
            if i + d < total:
                left[i + d] += v * g
        for d, g in taps_r:
            if i + d < total:
                right[i + d] += v * g

    # Add subtle introductory thunder/celestial transient boom on God lines
    if mode == "god":
        boom_len = min(total, int(44100 * 0.22))
        for i in range(boom_len):
            t = i / 44100.0
            env = math.exp(-t * 16.0) * 0.16
            sub_boom = math.sin(2.0 * math.pi * (68.0 - 24.0 * (t / 0.22)) * t) * env
            left[i] += sub_boom
            right[i] += sub_boom

    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-5)
    gain = 0.92 / peak
    fade_out = int(44100 * 0.08)
    pcm = bytearray(total * 4)
    for i in range(total):
        env = 1.0
        if i > total - fade_out:
            env = (total - i) / float(fade_out)
        li = max(-32760, min(32760, int(left[i] * gain * env * 32767.0)))
        ri = max(-32760, min(32760, int(right[i] * gain * env * 32767.0)))
        struct.pack_into("<hh", pcm, i * 4, li, ri)
    return pcm


def main():
    tmpdir = tempfile.mkdtemp(prefix="naz_ultra_tts_")
    ps_lines = [
        "Add-Type -AssemblyName System.Speech",
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer",
        "foreach ($v in $s.GetInstalledVoices()) {",
        "  if ($v.VoiceInfo.Gender -eq 'Male') { $s.SelectVoice($v.VoiceInfo.Name); break }",
        "}",
        "$s.Volume = 100",
    ]
    for idx, (fname, text, rate, _, _) in enumerate(LINES):
        raw_p = os.path.join(tmpdir, f"raw_{idx}.wav").replace("'", "''")
        safe_txt = text.replace("'", "''")
        ps_lines.append(f"$s.Rate = {rate}")
        ps_lines.append(f"$s.SetOutputToWaveFile('{raw_p}')")
        ps_lines.append(f"$s.Speak('{safe_txt}')")
    ps_lines.append("$s.Dispose()")

    ps_script = os.path.join(tmpdir, "gen.ps1")
    with open(ps_script, "w", encoding="utf-8") as f:
        f.write("\n".join(ps_lines))

    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_script], check=True)

    for idx, (fname, text, rate, pitch_ratio, mode) in enumerate(LINES):
        raw_p = os.path.join(tmpdir, f"raw_{idx}.wav")
        sr, mono = read_wav_mono(raw_p)
        mono = trim_silence(mono)
        pitched = resample_linear(mono, sr, 44100, pitch_ratio)
        pcm_stereo = dsp_godlike_voice(pitched, mode=mode)
        out_p = os.path.join(OUT_DIR, fname)
        with wave.open(out_p, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(pcm_stereo)
        dur = (len(pcm_stereo) / 4) / 44100.0
        print(f"Generated {fname:26s} ({dur:.2f}s, mode={mode:6s}) <- '{text}'")


if __name__ == "__main__":
    main()
