#pragma once

#include "Audio.h"
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <algorithm>

// ============================================================================
// NAZARENE: WAY OF THE CROSS ULTRA — CPS-2 QSOUND STEREO SYNTHESIZER
// Multi-channel FM / Subtractive / Karplus-Strong Plucked String / PCM Drum
// Sequencer & Stereo Action SFX Engine (44.1 kHz / 32 kHz 16-Bit True Stereo)
// ============================================================================

namespace UltraAudioSynth {

constexpr float kPi  = 3.14159265358979323846f;
constexpr float kPi2 = 6.28318530717958647692f;

inline float MidiToFreq(int midi) {
    return 440.0f * std::pow(2.0f, (midi - 69) / 12.0f);
}

inline uint32_t NextRng(uint32_t& s) {
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
}

inline float RngFloat(uint32_t& s) {
    return (static_cast<float>(NextRng(s) & 0x00FFFFFFu) / 8388608.0f) - 1.0f;
}

inline float FastTanh(float x) {
    if (x > 3.2f) return 0.996f;
    if (x < -3.2f) return -0.996f;
    float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}

// ----------------------------------------------------------------------------
// 1. Pre-Rendered CPS-2 QSound PCM Drum Kit (Kick, Gated Snare, Metallic Hats,
//    Crash Cymbal, Tuned Toms / Darbuka)
// ----------------------------------------------------------------------------
struct DrumKitPCM {
    unsigned int sr = 32000;
    std::vector<float> kick;
    std::vector<float> snareL, snareR;
    std::vector<float> hatClosed;
    std::vector<float> hatOpen;
    std::vector<float> crashL, crashR;
    std::vector<float> tomHi, tomMid, tomLo;
    bool ready = false;

    void Init(unsigned int sampleRate = 32000) {
        if (ready && sr == sampleRate) return;
        sr = sampleRate;
        uint32_t rng = 0x9E3779B9u;

        // 1. Punchy 90s Capcom Rock/Arcade Kick (0.28s)
        size_t nKick = static_cast<size_t>(sr * 0.28f);
        kick.assign(nKick, 0.0f);
        float kPh = 0.0f;
        for (size_t i = 0; i < nKick; ++i) {
            float t = static_cast<float>(i) / sr;
            float freq = 50.0f + 165.0f * std::exp(-t * 46.0f) + 42.0f * std::exp(-t * 14.0f);
            kPh += kPi2 * freq / sr;
            float body = std::sin(kPh) * std::exp(-t * 9.5f);
            float click = (std::sin(kPi2 * 2400.0f * t) * 0.5f + RngFloat(rng) * 0.5f) * std::exp(-t * 130.0f);
            kick[i] = FastTanh((body * 1.45f + click * 0.65f));
        }

        // 2. Fat CPS-2 Gated-Reverb Stereo Snare (0.24s)
        size_t nSnare = static_cast<size_t>(sr * 0.24f);
        snareL.assign(nSnare, 0.0f);
        snareR.assign(nSnare, 0.0f);
        float sPh1 = 0.0f, sPh2 = 0.0f, bpL = 0.0f, bpR = 0.0f, lpL = 0.0f, lpR = 0.0f;
        for (size_t i = 0; i < nSnare; ++i) {
            float t = static_cast<float>(i) / sr;
            float f1 = 186.0f + 75.0f * std::exp(-t * 55.0f);
            float f2 = 322.0f + 90.0f * std::exp(-t * 60.0f);
            sPh1 += kPi2 * f1 / sr;
            sPh2 += kPi2 * f2 / sr;
            float shell = (std::sin(sPh1) * 0.72f + std::sin(sPh2) * 0.42f) * std::exp(-t * 21.0f);

            float nL = RngFloat(rng);
            float nR = RngFloat(rng);
            // Crisp snare wire band
            lpL += 0.46f * (nL - lpL);
            bpL += 0.14f * (lpL - bpL);
            lpR += 0.46f * (nR - lpR);
            bpR += 0.14f * (lpR - bpR);
            float wireL = (lpL - bpL);
            float wireR = (lpR - bpR);

            // Gated reverb envelope (holds warm until 0.13s then gates smoothly)
            float gate = (t < 0.13f) ? std::exp(-t * 8.5f) : std::exp(-0.13f * 8.5f) * std::exp(-(t - 0.13f) * 32.0f);
            float snap = std::exp(-t * 85.0f) * 0.55f;
            snareL[i] = FastTanh((shell + wireL * (gate * 1.15f + snap)) * 1.28f);
            snareR[i] = FastTanh((shell + wireR * (gate * 1.15f + snap)) * 1.28f);
        }

        // 3. True 6-Oscillator Metallic Cymbal Generator (Closed Hat, Open Hat, Stereo Crash)
        auto makeMetallic = [&](size_t len, float decay, float hpAlpha, uint32_t seedOff) {
            std::vector<float> out(len, 0.0f);
            const float freqs[6] = { 318.5f, 469.2f, 591.8f, 756.4f, 983.1f, 1342.7f };
            uint32_t r = rng ^ seedOff;
            float hp = 0.0f, prev = 0.0f;
            for (size_t i = 0; i < len; ++i) {
                float t = static_cast<float>(i) / sr;
                float m = 0.0f;
                for (int k = 0; k < 6; ++k) {
                    float s = std::sin(kPi2 * freqs[k] * t + std::sin(kPi2 * freqs[(k + 2) % 6] * t) * 1.35f);
                    m += (s > 0.0f ? 0.16f : -0.16f);
                }
                float raw = m * 0.58f + RngFloat(r) * 0.42f;
                hp = hpAlpha * (hp + raw - prev);
                prev = raw;
                float env = std::exp(-t * decay);
                out[i] = FastTanh(hp * env * 1.45f);
            }
            return out;
        };

        hatClosed = makeMetallic(static_cast<size_t>(sr * 0.065f), 58.0f, 0.72f, 0x1111u);
        hatOpen   = makeMetallic(static_cast<size_t>(sr * 0.24f),  13.5f, 0.74f, 0x2222u);
        crashL    = makeMetallic(static_cast<size_t>(sr * 1.15f),   3.2f, 0.76f, 0x3333u);
        crashR    = makeMetallic(static_cast<size_t>(sr * 1.15f),   3.0f, 0.76f, 0x7777u);

        // 4. Tuned Arcade Toms / Darbuka
        auto makeTom = [&](float fStart, float fEnd, float dur) {
            size_t len = static_cast<size_t>(sr * dur);
            std::vector<float> out(len, 0.0f);
            float ph = 0.0f;
            for (size_t i = 0; i < len; ++i) {
                float t = static_cast<float>(i) / sr;
                float f = fEnd + (fStart - fEnd) * std::exp(-t * 22.0f);
                ph += kPi2 * f / sr;
                float env = std::exp(-t * 13.0f);
                float rim = std::sin(kPi2 * fStart * 2.7f * t) * std::exp(-t * 65.0f) * 0.35f;
                out[i] = FastTanh((std::sin(ph) + 0.25f * std::sin(ph * 2.0f) + rim) * env * 1.25f);
            }
            return out;
        };

        tomHi  = makeTom(295.0f, 155.0f, 0.20f);
        tomMid = makeTom(220.0f, 112.0f, 0.22f);
        tomLo  = makeTom(158.0f,  76.0f, 0.25f);

        ready = true;
    }
};

inline DrumKitPCM& GetDrumKit() {
    static DrumKitPCM kit;
    kit.Init(32000);
    return kit;
}

// ----------------------------------------------------------------------------
// 2. Melodic & Harmonic CPS-2 Voice Renderers into Stereo Mix Buffer
// ----------------------------------------------------------------------------
enum class InstType {
    FM_SLAP_BASS,
    CPS2_BRASS,
    OVERDRIVE_LEAD,
    KARPLUS_PLUCK,
    PIPE_ORGAN,
    CHOIR_PAD,
    CRYSTAL_BELL
};

inline void MixMonoSample(std::vector<float>& mixL, std::vector<float>& mixR,
                          const std::vector<float>& smp, size_t startIdx,
                          float gain, float pan = 0.0f) {
    float gL = gain * std::cos((pan + 1.0f) * 0.25f * kPi);
    float gR = gain * std::sin((pan + 1.0f) * 0.25f * kPi);
    size_t total = mixL.size();
    size_t n = smp.size();
    for (size_t i = 0; i < n; ++i) {
        size_t idx = (startIdx + i) % total; // Wrap seamlessly around loop boundary!
        mixL[idx] += smp[i] * gL;
        mixR[idx] += smp[i] * gR;
    }
}

inline void MixStereoSample(std::vector<float>& mixL, std::vector<float>& mixR,
                            const std::vector<float>& smpL, const std::vector<float>& smpR,
                            size_t startIdx, float gain) {
    size_t total = mixL.size();
    size_t n = smpL.size();
    for (size_t i = 0; i < n; ++i) {
        size_t idx = (startIdx + i) % total;
        mixL[idx] += smpL[i] * gain;
        mixR[idx] += smpR[i] * gain;
    }
}

inline void RenderNote(std::vector<float>& mixL, std::vector<float>& mixR,
                       unsigned int sr, size_t startIdx, size_t durSamples,
                       int midiNote, InstType inst, float gain, float pan = 0.0f) {
    if (midiNote <= 0 || durSamples == 0) return;
    float freq = MidiToFreq(midiNote);
    size_t total = mixL.size();
    float gL = gain * std::cos((pan + 1.0f) * 0.25f * kPi);
    float gR = gain * std::sin((pan + 1.0f) * 0.25f * kPi);

    if (inst == InstType::KARPLUS_PLUCK) {
        // Real Karplus-Strong physical plucked string (Oud / Harp / Harpsichord)
        size_t releaseExtra = static_cast<size_t>(sr * 0.18f);
        size_t renderLen = durSamples + releaseExtra;
        int delayLen = std::max(4, static_cast<int>(std::round(sr / freq)));
        std::vector<float> ring(delayLen);
        uint32_t rng = static_cast<uint32_t>(midiNote * 7919 + startIdx * 13 + 53);
        float lp = 0.0f;
        for (int i = 0; i < delayLen; ++i) {
            float w = RngFloat(rng) * 0.7f + std::sin(kPi2 * i / delayLen) * 0.5f;
            lp = 0.55f * w + 0.45f * lp;
            ring[i] = lp;
        }
        int pos = 0;
        for (size_t i = 0; i < renderLen; ++i) {
            int nextPos = (pos + 1) % delayLen;
            float val = ring[pos];
            ring[pos] = 0.4965f * (ring[pos] + ring[nextPos]);
            pos = nextPos;
            float rel = (i < durSamples) ? 1.0f : std::exp(-static_cast<float>(i - durSamples) / (sr * 0.045f));
            size_t idx = (startIdx + i) % total;
            mixL[idx] += val * gL * rel;
            mixR[idx] += val * gR * rel;
        }
        return;
    }

    size_t relSamples = static_cast<size_t>(sr * (inst == InstType::CHOIR_PAD ? 0.12f : 0.045f));
    size_t renderLen = durSamples + relSamples;
    float ph1 = 0.0f, ph2 = 0.0f, ph3 = 0.0f;
    float lpStateL = 0.0f, lpStateR = 0.0f;

    for (size_t i = 0; i < renderLen; ++i) {
        float t = static_cast<float>(i) / sr;
        float atk = std::min(1.0f, t / (inst == InstType::CHOIR_PAD ? 0.035f : 0.004f));
        float rel = (i < durSamples) ? 1.0f : std::exp(-static_cast<float>(i - durSamples) / std::max(1.0f, static_cast<float>(relSamples) * 0.35f));
        float env = atk * rel;

        float outL = 0.0f, outR = 0.0f;

        switch (inst) {
            case InstType::FM_SLAP_BASS: {
                // Capcom QSound 2-op FM funky slap bass + warm sub fundamental
                ph1 += kPi2 * freq / sr;
                float slapEnv = std::exp(-t * 26.0f);
                float bodyEnv = std::exp(-t * 4.2f);
                float mod = std::sin(ph1 * 2.0f) * (2.6f * slapEnv + 0.55f * bodyEnv)
                          + std::sin(ph1 * 3.0f) * (1.35f * std::exp(-t * 48.0f));
                float sig = std::sin(ph1 + mod) * 0.72f + std::sin(ph1) * 0.48f;
                sig = FastTanh(sig * 1.45f) * env * (0.45f + 0.55f * bodyEnv);
                outL = sig;
                outR = sig;
                break;
            }
            case InstType::CPS2_BRASS: {
                // Wide stereo 3-horn section with brassy swell envelope
                ph1 += kPi2 * (freq * 0.9965f) / sr;
                ph2 += kPi2 * freq / sr;
                ph3 += kPi2 * (freq * 1.0035f) / sr;
                float swell = std::min(1.0f, t / 0.024f) * (0.62f + 0.38f * std::exp(-t * 5.0f));
                auto hornWave = [&](float p) {
                    return std::sin(p) * 0.52f
                         + std::sin(p * 2.0f) * 0.36f * swell
                         + std::sin(p * 3.0f) * 0.25f * swell
                         + std::sin(p * 4.0f) * 0.16f * swell
                         + std::sin(p * 5.0f) * 0.10f * swell;
                };
                float w1 = hornWave(ph1);
                float w2 = hornWave(ph2);
                float w3 = hornWave(ph3);
                outL = FastTanh((w1 * 0.7f + w2 * 0.5f) * 1.2f) * env;
                outR = FastTanh((w3 * 0.7f + w2 * 0.5f) * 1.2f) * env;
                break;
            }
            case InstType::OVERDRIVE_LEAD: {
                // Soaring arcade guitar / FM lead with delayed vibrato & warm overdrive
                float vibDepth = (t > 0.065f) ? std::min(0.0085f, (t - 0.065f) * 0.04f) : 0.0f;
                float fMod = freq * (1.0f + vibDepth * std::sin(kPi2 * 5.8f * t));
                ph1 += kPi2 * (fMod * 0.998f) / sr;
                ph2 += kPi2 * (fMod * 1.002f) / sr;
                auto richSaw = [](float p) {
                    float u = std::fmod(p / kPi2, 1.0f);
                    if (u < 0.0f) u += 1.0f;
                    float sq = (u < 0.38f) ? 0.65f : -0.45f; // Asymmetric pulse-saw hybrid
                    return sq + 0.35f * std::sin(p) + 0.22f * std::sin(p * 2.0f);
                };
                float rawL = richSaw(ph1);
                float rawR = richSaw(ph2);
                // Warm resonant tone cabinet filter (2.8 kHz)
                lpStateL += 0.36f * (FastTanh(rawL * 2.3f) - lpStateL);
                lpStateR += 0.36f * (FastTanh(rawR * 2.3f) - lpStateR);
                float sustainShape = 0.68f + 0.32f * std::exp(-t * 4.5f);
                outL = lpStateL * env * sustainShape;
                outR = lpStateR * env * sustainShape;
                break;
            }
            case InstType::PIPE_ORGAN: {
                // Baroque Cathedral Pipe Organ with stereo Leslie shimmer
                float leslie = 0.0028f * std::sin(kPi2 * 6.2f * t);
                ph1 += kPi2 * (freq * (1.0f + leslie)) / sr;
                ph2 += kPi2 * (freq * (1.0f - leslie)) / sr;
                auto drawbars = [](float p) {
                    return 0.30f * std::sin(p * 0.5f)
                         + 0.45f * std::sin(p)
                         + 0.22f * std::sin(p * 1.5f)
                         + 0.32f * std::sin(p * 2.0f)
                         + 0.18f * std::sin(p * 3.0f)
                         + 0.20f * std::sin(p * 4.0f)
                         + 0.10f * std::sin(p * 6.0f);
                };
                outL = FastTanh(drawbars(ph1) * 1.1f) * env;
                outR = FastTanh(drawbars(ph2) * 1.1f) * env;
                break;
            }
            case InstType::CHOIR_PAD: {
                // Lush stereo choir & string ensemble pad
                ph1 += kPi2 * (freq * 0.995f) / sr;
                ph2 += kPi2 * (freq * 1.005f) / sr;
                ph3 += kPi2 * (freq * 2.002f) / sr;
                auto padVoice = [](float p) {
                    return 0.52f * std::sin(p) + 0.28f * std::sin(p * 2.0f) + 0.15f * std::sin(p * 3.0f) + 0.08f * std::sin(p * 4.0f);
                };
                outL = (padVoice(ph1) + 0.25f * std::sin(ph3)) * env;
                outR = (padVoice(ph2) + 0.25f * std::cos(ph3)) * env;
                break;
            }
            case InstType::CRYSTAL_BELL: {
                // Sparkling FM Celesta / Arcade Bell
                ph1 += kPi2 * freq / sr;
                float bellEnv = std::exp(-t * 7.5f);
                float sig = std::sin(ph1 + 1.8f * bellEnv * std::sin(ph1 * 3.5f)) * bellEnv;
                outL = sig * env;
                outR = sig * env;
                break;
            }
            default:
                break;
        }

        size_t idx = (startIdx + i) % total;
        mixL[idx] += outL * gL;
        mixR[idx] += outR * gR;
    }
}

// ----------------------------------------------------------------------------
// 3. Master CPS-2 QSound Sequencer Helper (64 16th-Note Steps = 8 Full 4/4 Bars)
// ----------------------------------------------------------------------------
struct TrackSpec {
    float bpm;
    // Drum pattern strings (length 16, repeated over 4 bars with automatic bar-4 & bar-8 tom/crash fills!):
    // 'K'=kick, 'S'=snare, 'B'=kick+snare, 'h'=closed hat, 'H'=open hat, '.'=rest
    const char* kickSnare16;
    const char* hats16;
    // 8-bar chord progression (each bar has 3 chord MIDI notes + bass root MIDI)
    int chords[8][3];
    int bassRoots[8];
    // 16-step rhythmic bass offset pattern (in semitones relative to bar root, -99 = rest, 0 = root, 12 = octave, 7 = fifth)
    int bassRhythm16[16];
    // 64-step Lead Melody (MIDI notes; 0 = rest, -1 = sustain previous note!)
    int lead64[64];
    // 16-step Counter-Arpeggio chord tone index (0, 1, 2, 3=+12oct, -1=rest)
    int arpPattern16[16];
    InstType bassInst;
    InstType padInst;
    InstType leadInst;
    InstType arpInst;
    float leadGain = 0.30f;
    float arpGain  = 0.17f;
    float padGain  = 0.19f;
    float bassGain = 0.34f;
    float drumGain = 0.85f;
};

inline Sound RenderCPS2Track(const TrackSpec& spec, int numBars = 8) {
    constexpr unsigned int sr = 32000;
    DrumKitPCM& kit = GetDrumKit();

    int totalSteps = numBars * 16;
    double stepSec = (60.0 / static_cast<double>(spec.bpm)) / 4.0;
    size_t totalSamples = static_cast<size_t>(std::round(totalSteps * stepSec * sr));
    std::vector<float> mixL(totalSamples, 0.0f);
    std::vector<float> mixR(totalSamples, 0.0f);

    auto stepStart = [&](int step) -> size_t {
        return static_cast<size_t>(std::round(step * stepSec * sr)) % totalSamples;
    };
    size_t oneStepSamples = static_cast<size_t>(std::round(stepSec * sr));

    // 1. Drums + Dynamic Bar-4 & Bar-8 Arcade Tom Fills + Crash Cymbals!
    for (int bar = 0; bar < numBars; ++bar) {
        if (bar == 0 || bar == 4) {
            MixStereoSample(mixL, mixR, kit.crashL, kit.crashR, stepStart(bar * 16), 0.30f * spec.drumGain);
        }
        bool isFillBar = (bar == 3 || bar == numBars - 1);
        for (int s = 0; s < 16; ++s) {
            int gStep = bar * 16 + s;
            size_t pos = stepStart(gStep);

            if (isFillBar && s >= 12) {
                // Blazing 16th-note stereo tom/snare turnaround fill!
                if (s == 12) {
                    MixStereoSample(mixL, mixR, kit.snareL, kit.snareR, pos, 0.44f * spec.drumGain);
                    MixMonoSample(mixL, mixR, kit.tomHi, pos, 0.42f * spec.drumGain, -0.45f);
                } else if (s == 13) {
                    MixMonoSample(mixL, mixR, kit.tomHi, pos, 0.40f * spec.drumGain, -0.25f);
                } else if (s == 14) {
                    MixMonoSample(mixL, mixR, kit.tomMid, pos, 0.45f * spec.drumGain, 0.20f);
                } else {
                    MixMonoSample(mixL, mixR, kit.kick, pos, 0.48f * spec.drumGain, 0.0f);
                    MixMonoSample(mixL, mixR, kit.tomLo, pos, 0.48f * spec.drumGain, 0.50f);
                }
                continue;
            }

            char ks = spec.kickSnare16[s];
            if (ks == 'K' || ks == 'B') {
                MixMonoSample(mixL, mixR, kit.kick, pos, 0.54f * spec.drumGain, 0.0f);
            }
            if (ks == 'S' || ks == 'B') {
                MixStereoSample(mixL, mixR, kit.snareL, kit.snareR, pos, 0.45f * spec.drumGain);
            } else if (ks == 'g') {
                // Ghost snare note
                MixStereoSample(mixL, mixR, kit.snareL, kit.snareR, pos, 0.20f * spec.drumGain);
            }

            char hc = spec.hats16[s];
            if (hc == 'h') {
                float vel = (s % 2 == 0) ? 0.22f : 0.14f;
                MixMonoSample(mixL, mixR, kit.hatClosed, pos, vel * spec.drumGain, 0.28f);
            } else if (hc == 'H') {
                MixMonoSample(mixL, mixR, kit.hatOpen, pos, 0.24f * spec.drumGain, 0.32f);
            }
        }
    }

    // 2. Chord Pads / Brass Stabs + Driving Syncopated Bass + Counter-Arpeggios
    for (int bar = 0; bar < numBars; ++bar) {
        int bIdx = bar % 8;
        size_t barPos = stepStart(bar * 16);
        size_t barDur = oneStepSamples * 16;

        // Lush background harmony pad/organ/brass across bar
        if (spec.padInst == InstType::CPS2_BRASS) {
            // Rhythmic Capcom brass section stabs on beats 0, 3/16, 6/16, 12/16!
            const int stabSteps[4] = { 0, 6, 10, 14 };
            const int stabDurs[4]  = { 3, 2,  3,  2 };
            for (int st = 0; st < 4; ++st) {
                size_t sp = stepStart(bar * 16 + stabSteps[st]);
                size_t sd = oneStepSamples * stabDurs[st];
                for (int c = 0; c < 3; ++c) {
                    RenderNote(mixL, mixR, sr, sp, sd, spec.chords[bIdx][c], InstType::CPS2_BRASS,
                               spec.padGain * 0.72f, (c - 1) * 0.38f);
                }
            }
        } else {
            for (int c = 0; c < 3; ++c) {
                RenderNote(mixL, mixR, sr, barPos, barDur, spec.chords[bIdx][c], spec.padInst,
                           spec.padGain * 0.65f, (c - 1) * 0.42f);
            }
        }

        // Syncopated 16th-note Bassline
        int root = spec.bassRoots[bIdx];
        for (int s = 0; s < 16; ++s) {
            int off = spec.bassRhythm16[s];
            if (off <= -90) continue;
            // Calculate sustain until next non-sustain step
            int lenSteps = 1;
            while (s + lenSteps < 16 && spec.bassRhythm16[s + lenSteps] == -90) {
                lenSteps++;
            }
            if (off == -90) continue;
            RenderNote(mixL, mixR, sr, stepStart(bar * 16 + s),
                       static_cast<size_t>(oneStepSamples * lenSteps * 0.88f),
                       root + off, spec.bassInst, spec.bassGain, 0.0f);
        }

        // Sparkling Stereo Counter-Arpeggio (Oud / Harp / Organ / Bell)
        for (int s = 0; s < 16; ++s) {
            int aIdx = spec.arpPattern16[s];
            if (aIdx < 0) continue;
            int arpMidi = (aIdx < 3) ? spec.chords[bIdx][aIdx] : (spec.chords[bIdx][0] + 12);
            float arpPan = (s % 2 == 0) ? -0.48f : 0.48f;
            RenderNote(mixL, mixR, sr, stepStart(bar * 16 + s), oneStepSamples * 2,
                       arpMidi + 12, spec.arpInst, spec.arpGain, arpPan);
        }
    }

    // 3. Soaring 64-Step Lead Melody + Dotted-Eighth Stereo Ping-Pong Echo + Octave/5th Climax in Bars 5..8!
    size_t echoDelay = oneStepSamples * 3; // Rhythmic 3/16th ping-pong delay!
    for (int step = 0; step < totalSteps; ++step) {
        int mStep = step % 64;
        int note = spec.lead64[mStep];
        if (note <= 0) continue; // 0 = rest, -1 = sustain handled by previous note

        int hold = 1;
        while (step + hold < totalSteps && spec.lead64[(step + hold) % 64] == -1) {
            hold++;
        }
        size_t pos = stepStart(step);
        size_t dur = static_cast<size_t>(oneStepSamples * hold * 0.94f);

        // Primary lead voice
        RenderNote(mixL, mixR, sr, pos, dur, note, spec.leadInst, spec.leadGain, -0.14f);

        // On B-Section (bars 4..7), layer a soaring CPS-2 brass/harmony double!
        if ((step / 16) >= 4) {
            InstType layerInst = (spec.leadInst == InstType::OVERDRIVE_LEAD) ? InstType::CPS2_BRASS : InstType::OVERDRIVE_LEAD;
            RenderNote(mixL, mixR, sr, pos, dur, note + 12, layerInst, spec.leadGain * 0.42f, 0.28f);
        }

        // Stereo Ping-Pong Delay Tap
        RenderNote(mixL, mixR, sr, (pos + echoDelay) % totalSamples, dur / 2,
                   note, spec.leadInst, spec.leadGain * 0.24f, 0.58f);
    }

    // 4. Master QSound Stereo Exciter & Soft Analog Bus Limiter -> 16-bit Stereo Wave
    short* pcm = static_cast<short*>(malloc(totalSamples * 2 * sizeof(short)));
    for (size_t i = 0; i < totalSamples; ++i) {
        float l = mixL[i];
        float r = mixR[i];
        // Subtle QSound stereo width expansion (mid/side)
        float mid  = 0.5f * (l + r);
        float side = 0.5f * (l - r) * 1.24f;
        float outL = FastTanh((mid + side) * 1.18f);
        float outR = FastTanh((mid - side) * 1.18f);
        pcm[i * 2 + 0] = static_cast<short>(std::clamp(outL, -0.98f, 0.98f) * 32000.0f);
        pcm[i * 2 + 1] = static_cast<short>(std::clamp(outR, -0.98f, 0.98f) * 32000.0f);
    }

    Wave w = {};
    w.frameCount = static_cast<unsigned int>(totalSamples);
    w.sampleRate = sr;
    w.sampleSize = 16;
    w.channels = 2;
    w.data = pcm;

    Sound snd = LoadSoundFromWave(w);
    UnloadWave(w);
    return snd;
}

// ============================================================================
// 4. ALL 13 SPICED-UP CPS-2 SOUNDTRACK COMPOSITIONS
// ============================================================================

inline Sound BuildTitleOvertureMusic() {
    // Heroic Capcom Arcade Attract/Splash Overture (134 BPM, D Major / Mixolydian Brass & Choir Anthem)
    TrackSpec t{};
    t.bpm = 134.0f;
    t.kickSnare16 = "K..K S..K K.K. S..g"; // Wait: no spaces! Must be exact 16 chars!
    t.kickSnare16 = "K..KS..KK.K.S..g";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {62,66,69}, {60,64,67}, {55,59,62}, {57,61,64},
        {62,66,69}, {65,69,72}, {60,64,67}, {57,61,64}
    };
    int br[8] = { 38, 36, 43, 45, 38, 41, 36, 45 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,-90,12,0, -99,0,12,-99, 0,-90,7,12, 0,12,7,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,0,2, 0,1,2,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        74,-1,-1,69, 74,-1,78,-1, 79,78,76,74, 76,-1,-1,0,
        71,-1,74,-1, 79,-1,78,74, 76,-1,-1,-1, 73,-1,69,0,
        74,-1,78,-1, 81,-1,-1,78, 77,-1,81,-1, 84,81,77,74,
        76,-1,79,-1, 76,74,72,74, 76,-1,73,-1, 74,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::CPS2_BRASS;
    t.arpInst  = InstType::KARPLUS_PLUCK;
    t.leadGain = 0.31f; t.arpGain = 0.18f; t.padGain = 0.22f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildStage1Music() {
    // Mission 1: Jerusalem Sunset Crusade (138 BPM, D Phrygian Dominant — Oud + Overdrive Lead + Funky Slap Bass!)
    TrackSpec t{};
    t.bpm = 138.0f;
    t.kickSnare16 = "K.gKS.KKK..KS.gK";
    t.hats16      = "hhhhhhHhhhhhhhHh";
    int ch[8][3] = {
        {62,66,69}, {63,67,70}, {60,63,67}, {62,66,69},
        {67,70,74}, {63,67,70}, {61,64,69}, {62,66,69}
    };
    int br[8] = { 38, 39, 36, 38, 43, 39, 37, 38 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,0,0, -99,12,0,7, 0,12,0,-99, 12,7,1,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,2,3, 0,2,1,3, 2,1,0,-1 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        74,-1,74,75, 78,-1,79,78, 75,74,72,74, 75,-1,74,0,
        74,75,78,79, 81,-1,82,81, 79,78,75,78, 74,-1,-1,0,
        86,-1,82,81, 79,-1,81,79, 78,-1,79,78, 75,-1,72,75,
        73,-1,76,79, 81,79,78,75, 74,-1,78,75, 74,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::KARPLUS_PLUCK;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildStage2Music() {
    // Mission 2: Moonlit Kidron & Gethsemane (134 BPM, C Harmonic Minor — Shinobi/Castlevania Nocturnal Groove!)
    TrackSpec t{};
    t.bpm = 134.0f;
    t.kickSnare16 = "K..KS..KK.K.S.g.";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {60,63,67}, {56,60,63}, {53,56,60}, {55,59,62},
        {60,63,67}, {58,62,65}, {56,60,63}, {55,59,62}
    };
    int br[8] = { 36, 44, 41, 43, 36, 46, 44, 43 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,0,12,0, -99,0,12,7, 0,0,12,0, 7,12,7,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 0,1,2,3, 0,2,1,3, 2,1,0,1 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        72,-1,-1,75, 79,-1,77,75, 75,-1,72,-1, 68,-1,0,0,
        65,-1,68,72, 74,-1,75,74, 71,-1,-1,72, 74,-1,-1,0,
        84,-1,83,84, 79,-1,75,-1, 82,-1,79,77, 75,-1,74,0,
        75,77,79,80, 79,77,75,72, 71,-1,74,71, 72,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::KARPLUS_PLUCK;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildStage3Music() {
    // Mission 3: Siloam Bazaar & Caiaphas Palace (144 BPM, E Phrygian Dominant — Rapid Oud & Brass Funk!)
    TrackSpec t{};
    t.bpm = 144.0f;
    t.kickSnare16 = "K.K.S.gKK.KKS.K.";
    t.hats16      = "hhhhhhHhhhhhhhHh";
    int ch[8][3] = {
        {64,68,71}, {65,69,72}, {62,65,69}, {64,68,71},
        {57,60,64}, {65,69,72}, {62,65,71}, {64,68,71}
    };
    int br[8] = { 40, 41, 38, 40, 45, 41, 38, 40 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,0,1, 0,12,7,0, 0,12,0,1, 12,7,3,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,2,1,3, 2,3,1,2, 0,2,1,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        76,77,80,81, 80,77,76,74, 77,-1,81,80, 77,76,74,76,
        74,76,77,80, 77,76,74,72, 76,-1,80,77, 76,-1,-1,0,
        81,-1,84,83, 81,80,77,80, 81,-1,86,84, 83,81,80,77,
        74,77,80,83, 81,80,77,74, 76,-1,80,77, 76,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::KARPLUS_PLUCK;
    t.arpInst  = InstType::PIPE_ORGAN;
    t.leadGain = 0.36f; t.arpGain = 0.14f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildStage4Music() {
    // Mission 4: Via Dolorosa & Praetorium (146 BPM, G Minor Symphonic Arcade Rock!)
    TrackSpec t{};
    t.bpm = 146.0f;
    t.kickSnare16 = "KK.KS.KKK.KKS.gK";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {55,58,62}, {63,67,70}, {53,57,60}, {62,66,69},
        {55,58,62}, {60,63,67}, {62,66,69}, {55,58,62}
    };
    int br[8] = { 43, 39, 41, 38, 43, 36, 38, 43 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,0,12,0, 0,12,0,7, 0,0,12,0, 12,10,7,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,0,2, 0,1,2,3, 2,1,0,-1 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        79,-1,74,-1, 79,81,82,81, 79,-1,75,-1, 74,-1,-1,0,
        77,-1,72,-1, 77,79,81,79, 78,-1,-1,74, 78,-1,81,0,
        82,-1,86,-1, 84,82,81,79, 75,-1,79,-1, 84,82,79,75,
        78,-1,81,-1, 86,84,81,78, 79,-1,74,78, 79,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::PIPE_ORGAN;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildStage5Music() {
    // Mission 5: Golgotha Summit — Final Conflict (154 BPM, D Minor Baroque Organ + Shred Lead + Choir!)
    TrackSpec t{};
    t.bpm = 154.0f;
    t.kickSnare16 = "KKKKS.KKKKKKS.KK";
    t.hats16      = "hHhHhHhHhHhHhHhH";
    int ch[8][3] = {
        {62,65,69}, {58,62,65}, {55,58,62}, {57,61,64},
        {62,65,69}, {60,64,67}, {58,62,65}, {57,61,64}
    };
    int br[8] = { 38, 46, 43, 45, 38, 36, 46, 45 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,0,12, 0,12,0,12, 0,12,0,12, 0,12,7,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,2,3, 0,1,2,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        86,85,86,74, 81,77,81,74, 82,-1,81,79, 77,76,74,77,
        79,77,79,67, 74,70,74,67, 76,-1,73,-1, 76,79,81,85,
        86,-1,89,88, 86,84,82,81, 84,-1,88,86, 84,82,81,79,
        82,81,79,77, 76,77,79,82, 81,-1,85,-1, 86,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::PIPE_ORGAN;
    t.arpGain  = 0.19f; t.padGain = 0.22f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildBossMusic() {
    // Roman Commander Boss Showdown (152 BPM, E Minor / Phrygian — Aggressive Capcom Boss Banger!)
    TrackSpec t{};
    t.bpm = 152.0f;
    t.kickSnare16 = "K.KKS.K.KK.KS.KK";
    t.hats16      = "hhhhhhHhhhhhhhHH";
    int ch[8][3] = {
        {64,67,71}, {65,69,72}, {64,67,71}, {63,66,71},
        {60,64,67}, {57,60,64}, {65,69,72}, {63,66,71}
    };
    int br[8] = { 40, 41, 40, 39, 36, 45, 41, 39 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,0,12,0, 1,0,12,0, 0,0,12,0, 6,5,3,1 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,2,1,3, -1,2,1,3, 0,2,1,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        76,76,79,76, 82,81,79,76, 77,-1,81,77, 76,-1,-1,0,
        76,79,83,84, 83,79,78,75, 76,-1,83,-1, 82,-1,-1,0,
        84,-1,83,79, 81,-1,79,76, 77,-1,81,84, 83,-1,-1,0,
        78,79,81,83, 84,83,81,78, 76,-1,83,78, 76,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::KARPLUS_PLUCK;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildEvilCloneBossMusic() {
    // Christus Tenebris — Dark Mirror Boss (156 BPM, F# Harmonic Minor — Gothic Organ & Synth Duel!)
    TrackSpec t{};
    t.bpm = 156.0f;
    t.kickSnare16 = "KK.KS.KKKK.KS.gK";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {66,69,73}, {62,66,69}, {59,62,66}, {61,65,68},
        {66,69,73}, {64,68,71}, {62,66,69}, {61,65,68}
    };
    int br[8] = { 42, 38, 35, 37, 42, 40, 38, 37 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,0,12, 0,12,7,12, 0,12,0,12, 11,9,7,5 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 0,1,2,3, 3,2,1,0, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        78,-1,81,85, 84,85,81,78, 74,-1,78,81, 77,-1,-1,0,
        71,74,78,81, 80,-1,77,-1, 78,-1,-1,73, 78,-1,-1,0,
        85,-1,88,85, 84,-1,80,84, 82,-1,86,82, 81,-1,77,81,
        78,81,85,88, 86,85,81,78, 77,-1,80,77, 78,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::PIPE_ORGAN;
    t.arpInst  = InstType::CRYSTAL_BELL;
    t.leadGain = 0.32f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildJudasBossMusic() {
    // Judas Iscariot — Thirty Pieces of Silver (160 BPM, C# Minor — Cascading Silver Bells & Tragic Lead!)
    TrackSpec t{};
    t.bpm = 160.0f;
    t.kickSnare16 = "K.KKS.K.K.KKS.KK";
    t.hats16      = "hhhhhhHhhhhhhhHH";
    int ch[8][3] = {
        {61,64,68}, {57,61,64}, {54,57,61}, {56,60,63},
        {61,64,68}, {59,63,66}, {57,61,64}, {56,60,63}
    };
    int br[8] = { 37, 45, 42, 44, 37, 47, 45, 44 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,0,12,0, -99,12,7,0, 0,0,12,0, 12,11,7,3 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 3,2,1,0, 3,2,1,0, 0,1,2,3, 2,1,0,2 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        73,76,80,85, 84,80,76,73, 73,-1,81,80, 78,-1,76,0,
        78,80,81,78, 76,-1,73,-1, 75,-1,78,75, 80,-1,-1,0,
        85,-1,84,80, 81,-1,76,-1, 83,-1,80,78, 76,-1,73,0,
        74,76,78,81, 80,78,76,75, 73,-1,75,80, 73,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::OVERDRIVE_LEAD;
    t.arpInst  = InstType::CRYSTAL_BELL;
    t.arpGain  = 0.21f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildPilateBossMusic() {
    // Pontius Pilate — Imperial Judgment Symphony (148 BPM, A Minor Grand Brass, Organ & Choir!)
    TrackSpec t{};
    t.bpm = 148.0f;
    t.kickSnare16 = "KK.KS..KKK.KS.KK";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {57,60,64}, {53,57,60}, {62,65,69}, {64,68,71},
        {57,60,64}, {60,64,67}, {53,57,60}, {64,68,71}
    };
    int br[8] = { 45, 41, 38, 40, 45, 36, 41, 40 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,0,0, 12,0,7,0, 0,12,0,0, 12,10,7,4 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,0,2, 0,1,2,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        81,-1,76,-1, 81,83,84,81, 86,-1,84,83, 81,-1,77,0,
        74,-1,77,81, 80,-1,76,-1, 80,81,83,80, 81,-1,-1,0,
        88,-1,84,-1, 86,84,83,81, 84,-1,79,-1, 83,81,79,76,
        77,-1,81,84, 86,84,83,81, 80,-1,83,80, 81,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::CPS2_BRASS;
    t.arpInst  = InstType::PIPE_ORGAN;
    t.leadGain = 0.32f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildBonusMusic() {
    // Feeding the 5,000 — Beatitudes Festival (146 BPM, G Major Bouncy Mediterranean Arcade Party!)
    TrackSpec t{};
    t.bpm = 146.0f;
    t.kickSnare16 = "K..KS.K.K.K.S.g.";
    t.hats16      = "hhhhhhHhhhhhhhHh";
    int ch[8][3] = {
        {55,59,62}, {60,64,67}, {62,66,69}, {55,59,62},
        {64,67,71}, {60,64,67}, {57,60,64}, {62,66,69}
    };
    int br[8] = { 43, 36, 38, 43, 40, 36, 45, 38 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,-99,12,-99, 7,-99,12,0, 0,-99,12,-99, 7,9,11,12 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,2,1,3, 0,2,1,3, 0,1,2,3, 2,1,0,-1 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        79,79,83,79, 86,-1,83,0, 84,83,81,79, 81,-1,-1,0,
        78,79,81,83, 86,83,79,76, 79,-1,81,78, 79,-1,-1,0,
        83,83,86,88, 86,83,79,0,  84,84,86,88, 84,-1,-1,0,
        81,83,84,81, 79,81,83,86, 86,-1,84,81, 79,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CPS2_BRASS;
    t.leadInst = InstType::KARPLUS_PLUCK;
    t.arpInst  = InstType::CRYSTAL_BELL;
    t.leadGain = 0.36f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildSkeeBallMusic() {
    // Heavenly Skee-Ball Carnival! (142 BPM, C Major Gospel/Boardwalk Funk Celebration!)
    TrackSpec t{};
    t.bpm = 142.0f;
    t.kickSnare16 = "K..KS.gKK.K.S.K.";
    t.hats16      = "hhhHhhhHhhhHhhhH";
    int ch[8][3] = {
        {60,64,67}, {65,69,72}, {67,71,74}, {60,64,67},
        {57,60,64}, {62,65,69}, {67,71,74}, {60,64,67}
    };
    int br[8] = { 36, 41, 43, 36, 45, 38, 43, 36 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,12,-99,0, 7,12,0,10, 0,12,-99,0, 7,9,10,11 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 3,2,1,0, 0,1,2,3, 3,2,1,0 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        84,-1,79,81, 84,-1,88,-1, 89,88,86,84, 86,-1,79,0,
        86,88,89,86, 84,-1,79,-1, 81,84,86,83, 84,-1,-1,0,
        88,-1,84,81, 79,-1,84,-1, 86,-1,81,77, 79,-1,-1,0,
        83,84,86,88, 89,88,86,83, 84,-1,88,86, 84,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::PIPE_ORGAN;
    t.leadInst = InstType::CPS2_BRASS;
    t.arpInst  = InstType::CRYSTAL_BELL;
    t.leadGain = 0.30f; t.arpGain = 0.20f;
    return RenderCPS2Track(t, 8);
}

inline Sound BuildContinueMusic() {
    // Rise Again? Continue Screen (112 BPM, D Minor Soulful Organ & Choir Suspense)
    TrackSpec t{};
    t.bpm = 112.0f;
    t.kickSnare16 = "K...S..KK...S...";
    t.hats16      = "h.h.h.hHh.h.h.hH";
    int ch[8][3] = {
        {62,65,69}, {58,62,65}, {60,64,67}, {57,61,64},
        {62,65,69}, {55,58,62}, {57,62,64}, {57,61,64}
    };
    int br[8] = { 38, 46, 36, 45, 38, 43, 45, 45 };
    std::memcpy(t.chords, ch, sizeof(ch));
    std::memcpy(t.bassRoots, br, sizeof(br));
    int bassR[16] = { 0,-90,-90,0, -99,12,0,-99, 0,-90,-90,7, 12,-90,7,0 };
    std::memcpy(t.bassRhythm16, bassR, sizeof(bassR));
    int arp[16] = { 0,1,2,3, 2,1,0,-1, 0,1,2,3, 2,1,0,-1 };
    std::memcpy(t.arpPattern16, arp, sizeof(arp));
    int lead[64] = {
        74,-1,-1,77, 76,-1,74,-1, 70,-1,-1,74, 72,-1,-1,0,
        72,-1,-1,76, 74,-1,72,-1, 73,-1,-1,-1, -1,-1,0,0,
        74,-1,77,81, 82,-1,77,-1, 79,-1,74,-1, 76,-1,-1,0,
        77,76,74,72, 70,72,74,77, 76,-1,73,-1, 74,-1,-1,0
    };
    std::memcpy(t.lead64, lead, sizeof(lead));
    t.bassInst = InstType::FM_SLAP_BASS;
    t.padInst  = InstType::CHOIR_PAD;
    t.leadInst = InstType::PIPE_ORGAN;
    t.arpInst  = InstType::KARPLUS_PLUCK;
    t.drumGain = 0.72f;
    return RenderCPS2Track(t, 8);
}

// ============================================================================
// 5. SPRUCED-UP CPS-2 QSOUND TRUE-STEREO ACTION SFX GENERATOR (ALL 39 SFX!)
// ============================================================================
inline Sound BuildUltraActionSfx(SoundEffect sfx) {
    constexpr unsigned int sr = 44100;
    float dur = 0.25f;
    switch (sfx) {
        case SFX_NAIL_THROW:       dur = 0.16f; break;
        case SFX_JUMP:             dur = 0.19f; break;
        case SFX_HIGH_JUMP:        dur = 0.34f; break;
        case SFX_MELEE_STRIKE:     dur = 0.24f; break;
        case SFX_SHIELD_DEFLECT:   dur = 0.32f; break;
        case SFX_WHIP_CRACK:       dur = 0.24f; break;
        case SFX_WHIP_SLAM:        dur = 0.44f; break;
        case SFX_ENEMY_DEFEAT:     dur = 0.38f; break;
        case SFX_BASKET_PICKUP:    dur = 0.52f; break;
        case SFX_PLAYER_HURT:      dur = 0.30f; break;
        case SFX_HOLY_BEAM:        dur = 0.95f; break;
        case SFX_LION_ROAR:        dur = 1.05f; break;
        case SFX_BOSS_HURT:        dur = 0.32f; break;
        case SFX_VICTORY:          dur = 1.60f; break;
        case SFX_COIN_INSERT:      dur = 0.42f; break;
        case SFX_DING_DING:        dur = 0.62f; break;
        case SFX_FINISH_HIM:       dur = 1.85f; break;
        case SFX_ANGEL_CHOIR:      dur = 4.60f; break;
        case SFX_THUNDER:          dur = 1.50f; break;
        case SFX_BREAD_TOSS:       dur = 0.18f; break;
        case SFX_FISH_TOSS:        dur = 0.20f; break;
        case SFX_CROWD_CHEER:      dur = 0.95f; break;
        case SFX_BONUS_WIN:        dur = 2.40f; break;
        case SFX_DARK_SPIKE:       dur = 0.28f; break;
        case SFX_DARK_WRATH:       dur = 1.60f; break;
        case SFX_CLONE_TELEPORT:   dur = 0.36f; break;
        case SFX_TORCH_SWING:      dur = 0.28f; break;
        case SFX_SILVER_SCATTER:   dur = 0.52f; break;
        case SFX_COIN_RICOCHET:    dur = 0.26f; break;
        case SFX_TRAITOR_DASH:     dur = 0.30f; break;
        case SFX_ROMAN_HORN:       dur = 0.80f; break;
        case SFX_WATER_SPLASH:     dur = 0.42f; break;
        case SFX_FASCES_STRIKE:    dur = 0.34f; break;
        case SFX_PILATE_JUDGMENT:  dur = 0.95f; break;
        case SFX_DEVIL_LAUGH:      dur = 1.40f; break;
        case SFX_SKEE_BALL_ROLL:   dur = 0.52f; break;
        case SFX_SKEE_BALL_SCORE:  dur = 0.52f; break;
        case SFX_RAINBOW_CHIME:    dur = 1.25f; break;
        case SFX_FINISHER_SLAM:    dur = 1.45f; break;
        default:                   dur = 0.20f; break;
    }

    size_t n = static_cast<size_t>(sr * dur);
    std::vector<float> bufL(n, 0.0f), bufR(n, 0.0f);
    uint32_t rng = 0xA5C3F129u ^ (static_cast<uint32_t>(sfx) * 2654435761u);

    float ph1 = 0.0f, ph2 = 0.0f;
    float lpL = 0.0f, lpR = 0.0f, bpL = 0.0f, bpR = 0.0f;

    for (size_t i = 0; i < n; ++i) {
        float t = static_cast<float>(i) / sr;
        float p = static_cast<float>(i) / std::max<size_t>(1, n - 1);
        float nL = RngFloat(rng);
        float nR = RngFloat(rng);
        float outL = 0.0f, outR = 0.0f;

        switch (sfx) {
            case SFX_NAIL_THROW: {
                // Crisp forged-spike metallic whistle + stereo air-slice whoosh!
                float cut = 0.55f - 0.38f * p;
                lpL += cut * (nL - lpL); bpL += 0.12f * (lpL - bpL);
                lpR += cut * (nR - lpR); bpR += 0.12f * (lpR - bpR);
                float whooshEnv = std::sin(std::min(1.0f, p * 1.2f) * kPi) * std::exp(-p * 2.2f);
                float f = 2650.0f - 1250.0f * p;
                ph1 += kPi2 * f / sr;
                float blade = (std::sin(ph1) + 0.45f * std::sin(ph1 * 2.41f)) * std::exp(-t * 28.0f);
                outL = (lpL - bpL) * whooshEnv * 0.95f + blade * 0.48f;
                outR = (lpR - bpR) * whooshEnv * 1.15f + blade * 0.58f;
                break;
            }
            case SFX_JUMP: {
                // Athletic sandal/ground push thump + natural cloth/air leap whoosh (no 8-bit beep!)
                float fThump = 65.0f + 115.0f * std::exp(-t * 42.0f);
                ph1 += kPi2 * fThump / sr;
                float push = std::sin(ph1) * std::exp(-t * 22.0f) * 0.72f;
                float cut = 0.12f + 0.38f * std::sin(p * kPi);
                lpL += cut * (nL - lpL); bpL += 0.06f * (lpL - bpL);
                lpR += cut * (nR - lpR); bpR += 0.06f * (lpR - bpR);
                float airEnv = std::sin(p * kPi) * 0.85f;
                float breeze = std::sin(kPi2 * (260.0f + 340.0f * p) * t) * airEnv * 0.18f;
                outL = push + (lpL - bpL) * airEnv + breeze;
                outR = push + (lpR - bpR) * airEnv + breeze;
                break;
            }
            case SFX_HIGH_JUMP: {
                // Somersault launch thump + rushing wind + shimmering celestial harp harmonic!
                float fThump = 60.0f + 140.0f * std::exp(-t * 38.0f);
                ph1 += kPi2 * fThump / sr;
                float push = std::sin(ph1) * std::exp(-t * 18.0f) * 0.75f;
                float spinMod = 0.25f + 0.20f * std::sin(kPi2 * 11.0f * t);
                lpL += spinMod * (nL - lpL); bpL += 0.05f * (lpL - bpL);
                lpR += spinMod * (nR - lpR); bpR += 0.05f * (lpR - bpR);
                float windEnv = std::sin(p * kPi);
                // 3-note rapid rising triad (D5, F#5, A5)
                const float triad[3] = { 587.33f, 739.99f, 880.00f };
                int ni = std::min(2, static_cast<int>(p * 3.0f));
                float chime = std::sin(kPi2 * triad[ni] * t) * std::exp(-std::fmod(p * 3.0f, 1.0f) * 3.5f) * 0.28f;
                outL = push + (lpL - bpL) * windEnv * 0.9f + chime * 0.85f;
                outR = push + (lpR - bpR) * windEnv * 0.9f + chime * 1.05f;
                break;
            }
            case SFX_MELEE_STRIKE: {
                // Heavy Capcom Final-Fight / SFA bone-crunching staff & palm impact!
                float fSub = 54.0f + 175.0f * std::exp(-t * 48.0f);
                ph1 += kPi2 * fSub / sr;
                float subPunch = std::sin(ph1) * std::exp(-t * 15.0f) * 1.15f;
                float fMid = 320.0f + 420.0f * std::exp(-t * 65.0f);
                ph2 += kPi2 * fMid / sr;
                float woodSnap = std::sin(ph2 + 1.8f * std::sin(ph2 * 1.7f)) * std::exp(-t * 34.0f) * 0.65f;
                lpL += 0.45f * (nL - lpL);
                lpR += 0.45f * (nR - lpR);
                float smack = std::exp(-t * 42.0f) * 0.85f;
                outL = FastTanh((subPunch + woodSnap + lpL * smack) * 1.35f);
                outR = FastTanh((subPunch + woodSnap + lpR * smack) * 1.35f);
                break;
            }
            case SFX_SHIELD_DEFLECT: {
                // Forged Roman Scutum steel-on-bronze clang + stereo ricochet!
                const float modes[5] = { 1215.0f, 1872.0f, 2794.0f, 3960.0f, 5310.0f };
                float zing = 1.0f + 0.04f * std::exp(-t * 50.0f);
                float ring = 0.0f;
                for (int m = 0; m < 5; ++m) {
                    ring += std::sin(kPi2 * modes[m] * zing * t) * std::exp(-t * (11.0f + m * 4.5f)) * (0.34f - m * 0.045f);
                }
                float spark = nL * std::exp(-t * 90.0f) * 0.55f;
                float panL = 1.0f - 0.5f * p;
                float panR = 0.5f + 0.5f * p;
                outL = FastTanh((ring + spark) * 1.3f) * panL;
                outR = FastTanh((ring + spark) * 1.3f) * panR;
                break;
            }
            case SFX_WHIP_CRACK: {
                // Leather whip swish -> supersonic crack at t=0.035s + courtyard slap!
                if (t < 0.035f) {
                    float sw = t / 0.035f;
                    lpL += (0.15f + 0.45f * sw) * (nL - lpL);
                    outL = outR = lpL * sw * 0.65f;
                } else {
                    float tc = t - 0.035f;
                    float crack = std::exp(-tc * 55.0f) * 1.25f + std::exp(-std::fabs(tc - 0.045f) * 65.0f) * 0.32f;
                    float snapTone = std::sin(kPi2 * (1600.0f * std::exp(-tc * 30.0f)) * tc) * std::exp(-tc * 45.0f) * 0.5f;
                    outL = FastTanh((nL * crack + snapTone) * 1.35f);
                    outR = FastTanh((nR * crack + snapTone) * 1.35f);
                }
                break;
            }
            case SFX_WHIP_SLAM: {
                // Earth-shaking stone slam + whip crack!
                float fSub = 38.0f + 120.0f * std::exp(-t * 28.0f);
                ph1 += kPi2 * fSub / sr;
                float slam = std::sin(ph1) * std::exp(-t * 7.5f) * 1.10f;
                lpL += 0.35f * (nL - lpL);
                lpR += 0.35f * (nR - lpR);
                float debris = std::exp(-t * 14.0f) * 0.72f;
                outL = FastTanh((slam + lpL * debris) * 1.35f);
                outR = FastTanh((slam + lpR * debris) * 1.35f);
                break;
            }
            case SFX_ENEMY_DEFEAT: {
                // Punchy CPS-2 Enemy KO Double-Impact Crunch + Armor Clatter!
                float hit1 = std::exp(-t * 22.0f);
                float hit2 = (t > 0.055f) ? std::exp(-(t - 0.055f) * 14.0f) * 0.85f : 0.0f;
                float fDrop = 62.0f + 195.0f * std::exp(-t * 18.0f);
                ph1 += kPi2 * fDrop / sr;
                float body = std::sin(ph1 + 1.2f * std::sin(ph1 * 2.0f)) * (hit1 + hit2);
                lpL += 0.38f * (nL - lpL);
                lpR += 0.38f * (nR - lpR);
                float armor = (std::sin(kPi2 * 1420.0f * t) + std::sin(kPi2 * 2130.0f * t)) * std::exp(-t * 26.0f) * 0.18f;
                outL = FastTanh((body * 0.85f + lpL * (hit1 + hit2) * 0.65f + armor) * 1.35f);
                outR = FastTanh((body * 0.85f + lpR * (hit1 + hit2) * 0.65f + armor) * 1.35f);
                break;
            }
            case SFX_BOSS_HURT:
            case SFX_PLAYER_HURT: {
                // Heavy visceral combat impact + grit
                bool isBoss = (sfx == SFX_BOSS_HURT);
                float fImp = (isBoss ? 52.0f : 72.0f) + 160.0f * std::exp(-t * 35.0f);
                ph1 += kPi2 * fImp / sr;
                float thud = std::sin(ph1 + 1.5f * std::sin(ph1 * 1.5f)) * std::exp(-t * 13.0f);
                lpL += 0.32f * (nL - lpL);
                lpR += 0.32f * (nR - lpR);
                float metallic = isBoss ? (std::sin(kPi2 * 980.0f * t) * std::exp(-t * 28.0f) * 0.32f) : 0.0f;
                outL = FastTanh((thud * 0.95f + lpL * std::exp(-t * 24.0f) * 0.65f + metallic) * 1.35f);
                outR = FastTanh((thud * 0.95f + lpR * std::exp(-t * 24.0f) * 0.65f + metallic) * 1.35f);
                break;
            }
            case SFX_BASKET_PICKUP: {
                // Sparkling CPS-2 Sacred Relic Golden Harp & Celesta Glissando!
                const float notes[5] = { 587.33f, 739.99f, 880.00f, 1174.66f, 1479.98f };
                for (int k = 0; k < 5; ++k) {
                    float onset = k * 0.055f;
                    if (t >= onset) {
                        float tk = t - onset;
                        float env = std::exp(-tk * 7.5f);
                        float sig = (std::sin(kPi2 * notes[k] * tk) + 0.45f * std::sin(kPi2 * notes[k] * 2.0f * tk)
                                   + 0.25f * std::sin(kPi2 * notes[k] * 3.0f * tk)) * env * 0.32f;
                        outL += sig * (0.8f - 0.1f * k);
                        outR += sig * (0.4f + 0.15f * k);
                    }
                }
                break;
            }
            case SFX_COIN_INSERT: {
                // Authentic Arcade Coin Chute Clink + Iconic Capcom QSound Stereo Crystal Bell!
                if (t < 0.055f) {
                    float clink = (std::sin(kPi2 * 3120.0f * t) + std::sin(kPi2 * 4680.0f * t)) * std::exp(-t * 65.0f) * 0.55f;
                    outL = outR = clink;
                } else {
                    float tc = t - 0.055f;
                    float b1 = std::sin(kPi2 * 987.77f * tc + 1.4f * std::exp(-tc * 14.0f) * std::sin(kPi2 * 2963.3f * tc)) * std::exp(-tc * 9.0f);
                    float b2 = (tc > 0.065f)
                        ? std::sin(kPi2 * 1318.51f * (tc - 0.065f) + 1.2f * std::exp(-(tc - 0.065f) * 12.0f) * std::sin(kPi2 * 3955.5f * (tc - 0.065f))) * std::exp(-(tc - 0.065f) * 6.5f)
                        : 0.0f;
                    outL = (b1 * 0.65f + b2 * 0.55f);
                    outR = (b1 * 0.45f + b2 * 0.75f);
                }
                break;
            }
            case SFX_HOLY_BEAM:
            case SFX_RAINBOW_CHIME: {
                // Radiant D-Major9 Celestial Choir + Shimmering Bell Cascade!
                const float ch[5] = { 293.66f, 440.00f, 587.33f, 739.99f, 1174.66f };
                float swell = std::sin(p * kPi);
                for (int k = 0; k < 5; ++k) {
                    float sL = std::sin(kPi2 * ch[k] * 0.998f * t) + 0.35f * std::sin(kPi2 * ch[k] * 2.0f * t);
                    float sR = std::sin(kPi2 * ch[k] * 1.002f * t) + 0.35f * std::cos(kPi2 * ch[k] * 2.0f * t);
                    outL += sL * 0.16f * swell;
                    outR += sR * 0.16f * swell;
                }
                float sparkle = std::sin(kPi2 * (1174.66f + 293.66f * std::floor(p * 8.0f)) * t) * std::exp(-std::fmod(p * 8.0f, 1.0f) * 4.5f) * 0.22f;
                outL += sparkle; outR += sparkle;
                break;
            }
            case SFX_LION_ROAR: {
                // Explosive Sub-Bass Shockwave Detonation + Earth-Shaking Lion of Judah Roar!
                float fBlast = 36.0f + 150.0f * std::exp(-t * 24.0f);
                ph2 += kPi2 * fBlast / sr;
                float boom = std::sin(ph2) * std::exp(-t * 5.2f) * 0.95f;
                float crack = nL * std::exp(-t * 36.0f) * 0.85f;
                float env = std::min(1.0f, t / 0.03f) * std::exp(-t * 1.7f);
                float fGrowl = 84.0f - 26.0f * p + 15.0f * std::sin(kPi2 * 32.0f * t);
                ph1 += kPi2 * fGrowl / sr;
                float vocal = FastTanh((std::sin(ph1) + 0.75f * std::sin(ph1 * 2.0f) + 0.50f * std::sin(ph1 * 3.0f)) * 2.4f);
                lpL += 0.22f * (nL - lpL);
                lpR += 0.22f * (nR - lpR);
                outL = FastTanh((boom + crack + (vocal * 0.80f + lpL * 0.70f) * env) * 1.45f);
                outR = FastTanh((boom + crack + (vocal * 0.80f + lpR * 0.70f) * env) * 1.45f);
                break;
            }
            case SFX_THUNDER: {
                // Crackling lightning snap + rolling stereo storm thunder!
                float crack = std::exp(-t * 38.0f) * 0.95f;
                float swell = (0.55f + 0.45f * std::sin(kPi2 * 4.5f * t)) * std::exp(-t * 2.1f);
                lpL += 0.045f * (nL - lpL);
                lpR += 0.045f * (nR - lpR);
                float sub = std::sin(kPi2 * (52.0f - 18.0f * p) * t) * std::exp(-t * 2.4f) * 0.65f;
                outL = FastTanh((nL * crack * 0.55f + lpL * swell * 2.2f + sub) * 1.3f);
                outR = FastTanh((nR * crack * 0.55f + lpR * swell * 2.2f + sub) * 1.3f);
                break;
            }
            case SFX_FINISHER_SLAM:
            case SFX_FINISH_HIM:
            case SFX_PILATE_JUDGMENT: {
                // Hyper-Combo Divine Judgment Brass + Sub-Drop + Gong Crash!
                float fSub = 42.0f + 95.0f * std::exp(-t * 16.0f);
                ph1 += kPi2 * fSub / sr;
                float sub = std::sin(ph1) * std::exp(-t * 3.2f) * 0.85f;
                const float br[4] = { 146.83f, 220.00f, 293.66f, 369.99f };
                float brassL = 0.0f, brassR = 0.0f;
                for (int k = 0; k < 4; ++k) {
                    brassL += (std::sin(kPi2 * br[k] * 0.998f * t) + 0.5f * std::sin(kPi2 * br[k] * 2.0f * t)) * 0.18f;
                    brassR += (std::sin(kPi2 * br[k] * 1.002f * t) + 0.5f * std::sin(kPi2 * br[k] * 2.0f * t)) * 0.18f;
                }
                float bEnv = std::min(1.0f, t / 0.02f) * std::exp(-t * 2.1f);
                lpL += 0.55f * (nL - lpL);
                lpR += 0.55f * (nR - lpR);
                float gong = std::exp(-t * 5.5f) * 0.38f;
                outL = FastTanh((sub + brassL * bEnv + lpL * gong) * 1.35f);
                outR = FastTanh((sub + brassR * bEnv + lpR * gong) * 1.35f);
                break;
            }
            case SFX_ANGEL_CHOIR: {
                // Glorious Stereo Cathedral Choir ("Ahhhh" D-Major Celestial Harmony)
                const float notes[5] = { 293.66f, 369.99f, 440.00f, 587.33f, 880.00f };
                float env = std::min(1.0f, t / 0.55f) * std::min(1.0f, (dur - t) / 0.75f);
                for (int k = 0; k < 5; ++k) {
                    float vib = 1.0f + 0.004f * std::sin(kPi2 * (5.0f + 0.3f * k) * t);
                    float f = notes[k] * vib;
                    outL += (0.55f * std::sin(kPi2 * f * 0.998f * t) + 0.28f * std::sin(kPi2 * f * 2.0f * t) + 0.14f * std::sin(kPi2 * f * 3.0f * t)) * 0.15f * env;
                    outR += (0.55f * std::sin(kPi2 * f * 1.002f * t) + 0.28f * std::cos(kPi2 * f * 2.0f * t) + 0.14f * std::sin(kPi2 * f * 3.0f * t)) * 0.15f * env;
                }
                break;
            }
            case SFX_VICTORY:
            case SFX_BONUS_WIN: {
                // Triumphant CPS-2 Arcade Stage-Clear Brass Fanfare!
                const float fanfare[6] = { 587.33f, 587.33f, 587.33f, 739.99f, 659.25f, 880.00f };
                const float onsets[6]  = { 0.00f,   0.13f,   0.26f,   0.40f,   0.62f,   0.82f };
                for (int k = 0; k < 6; ++k) {
                    if (t >= onsets[k]) {
                        float tk = t - onsets[k];
                        float dec = (k == 5) ? 2.2f : 8.5f;
                        float env = std::min(1.0f, tk / 0.012f) * std::exp(-tk * dec);
                        float f = fanfare[k];
                        float hL = std::sin(kPi2 * f * 0.998f * tk) + 0.5f * std::sin(kPi2 * f * 2.0f * tk) + 0.3f * std::sin(kPi2 * f * 3.0f * tk);
                        float hR = std::sin(kPi2 * f * 1.002f * tk) + 0.5f * std::sin(kPi2 * f * 2.0f * tk) + 0.3f * std::sin(kPi2 * f * 3.0f * tk);
                        outL += hL * env * 0.36f;
                        outR += hR * env * 0.36f;
                    }
                }
                break;
            }
            case SFX_DING_DING:
            case SFX_SKEE_BALL_SCORE: {
                // Twin Arcade Boxing / Score Bell!
                for (int k = 0; k < 2; ++k) {
                    float on = k * 0.16f;
                    if (t >= on) {
                        float tk = t - on;
                        float f = (sfx == SFX_SKEE_BALL_SCORE && k == 1) ? 1567.98f : 1318.51f;
                        float bell = (std::sin(kPi2 * f * tk) + 0.55f * std::sin(kPi2 * f * 2.76f * tk)) * std::exp(-tk * 8.0f) * 0.52f;
                        outL += bell; outR += bell;
                    }
                }
                break;
            }
            case SFX_ROMAN_HORN: {
                // Imperial Roman Cornu Brass Blast (D3 + A3 + D4)
                float env = std::min(1.0f, t / 0.05f) * std::exp(-t * 2.2f);
                const float h[3] = { 146.83f, 220.00f, 293.66f };
                for (int k = 0; k < 3; ++k) {
                    outL += (std::sin(kPi2 * h[k] * 0.997f * t) + 0.55f * std::sin(kPi2 * h[k] * 2.0f * t) + 0.35f * std::sin(kPi2 * h[k] * 3.0f * t)) * 0.28f * env;
                    outR += (std::sin(kPi2 * h[k] * 1.003f * t) + 0.55f * std::sin(kPi2 * h[k] * 2.0f * t) + 0.35f * std::sin(kPi2 * h[k] * 3.0f * t)) * 0.28f * env;
                }
                break;
            }
            case SFX_SILVER_SCATTER:
            case SFX_COIN_RICOCHET: {
                // Clinking 30 Pieces of Silver!
                int count = (sfx == SFX_SILVER_SCATTER) ? 6 : 2;
                for (int k = 0; k < count; ++k) {
                    float on = k * 0.055f;
                    if (t >= on) {
                        float tk = t - on;
                        float f = 2600.0f + (k % 3) * 620.0f;
                        float c = (std::sin(kPi2 * f * tk) + 0.6f * std::sin(kPi2 * f * 1.62f * tk)) * std::exp(-tk * 24.0f) * 0.38f;
                        outL += c * ((k % 2 == 0) ? 0.9f : 0.4f);
                        outR += c * ((k % 2 == 1) ? 0.9f : 0.4f);
                    }
                }
                break;
            }
            case SFX_WATER_SPLASH: {
                // Crisp Basin Water Splash!
                float cut = 0.42f * std::exp(-p * 1.8f) + 0.08f;
                lpL += cut * (nL - lpL); bpL += 0.04f * (lpL - bpL);
                lpR += cut * (nR - lpR); bpR += 0.04f * (lpR - bpR);
                float env = std::min(1.0f, t / 0.015f) * std::exp(-t * 7.5f);
                float drop = std::sin(kPi2 * (420.0f + 580.0f * p) * t) * std::exp(-t * 18.0f) * 0.28f;
                outL = (lpL - bpL) * env * 1.15f + drop;
                outR = (lpR - bpR) * env * 1.15f + drop;
                break;
            }
            case SFX_DEVIL_LAUGH: {
                // Deep Demonic 5-Ha Pitch-Descending Formant Laugh!
                int ha = std::min(4, static_cast<int>(p * 5.0f));
                float subP = std::fmod(p * 5.0f, 1.0f);
                float env = std::sin(subP * kPi) * (1.0f - p * 0.25f);
                float f = (128.0f - ha * 11.0f) * (1.0f - 0.18f * subP);
                ph1 += kPi2 * f / sr;
                float vox = FastTanh((std::sin(ph1) + 0.8f * std::sin(ph1 * 2.0f) + 0.55f * std::sin(ph1 * 3.0f) + 0.35f * std::sin(ph1 * 5.0f)) * 2.1f);
                outL = vox * env * 0.72f;
                outR = vox * env * 0.72f;
                break;
            }
            case SFX_CROWD_CHEER: {
                // Warm Stereo Multitude Applause & Roar!
                float env = std::min(1.0f, t / 0.12f) * std::exp(-t * 2.2f);
                lpL += 0.24f * (nL - lpL); bpL += 0.05f * (lpL - bpL);
                lpR += 0.24f * (nR - lpR); bpR += 0.05f * (lpR - bpR);
                outL = (lpL - bpL) * env * 1.15f;
                outR = (lpR - bpR) * env * 1.15f;
                break;
            }
            default: {
                // Bread/Fish Toss, Torch Swing, Traitor Dash, Clone Teleport, Dark Spike/Wrath, Fasces, Skee-Ball Roll
                float fStart = (sfx == SFX_CLONE_TELEPORT) ? 980.0f : ((sfx == SFX_DARK_WRATH || sfx == SFX_DARK_SPIKE) ? 240.0f : 480.0f);
                float fEnd   = (sfx == SFX_CLONE_TELEPORT) ? 260.0f : ((sfx == SFX_BREAD_TOSS || sfx == SFX_FISH_TOSS) ? 720.0f : 110.0f);
                float f = fStart + (fEnd - fStart) * p;
                ph1 += kPi2 * f / sr;
                lpL += 0.28f * (nL - lpL);
                lpR += 0.28f * (nR - lpR);
                float env = std::min(1.0f, t / 0.01f) * std::exp(-p * 3.8f);
                float tone = std::sin(ph1 + 1.1f * std::sin(ph1 * 2.0f)) * 0.62f;
                outL = FastTanh((tone + lpL * 0.55f) * env * 1.25f) * (1.0f - 0.35f * p);
                outR = FastTanh((tone + lpR * 0.55f) * env * 1.25f) * (0.65f + 0.35f * p);
                break;
            }
        }

        // Micro anti-click edge fade
        float edge = 1.0f;
        if (i < 88) edge = static_cast<float>(i) / 88.0f;
        else if (i > n - 88) edge = static_cast<float>(n - i) / 88.0f;

        bufL[i] = outL * edge;
        bufR[i] = outR * edge;
    }

    // Short QSound Stereo Room Early Reflections on SFX!
    size_t tapL = static_cast<size_t>(sr * 0.014f);
    size_t tapR = static_cast<size_t>(sr * 0.021f);
    short* pcm = static_cast<short*>(malloc(n * 2 * sizeof(short)));
    for (size_t i = 0; i < n; ++i) {
        float l = bufL[i] + ((i >= tapL) ? bufR[i - tapL] * 0.16f : 0.0f);
        float r = bufR[i] + ((i >= tapR) ? bufL[i - tapR] * 0.16f : 0.0f);
        pcm[i * 2 + 0] = static_cast<short>(std::clamp(FastTanh(l * 1.15f), -0.98f, 0.98f) * 32000.0f);
        pcm[i * 2 + 1] = static_cast<short>(std::clamp(FastTanh(r * 1.15f), -0.98f, 0.98f) * 32000.0f);
    }

    Wave w = {};
    w.frameCount = static_cast<unsigned int>(n);
    w.sampleRate = sr;
    w.sampleSize = 16;
    w.channels = 2;
    w.data = pcm;

    Sound snd = LoadSoundFromWave(w);
    UnloadWave(w);
    return snd;
}

} // namespace UltraAudioSynth
