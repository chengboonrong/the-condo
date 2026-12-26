#!/usr/bin/env python3
"""Makes every sound in assets/audio/ (stdlib only, deterministic). Run: python3 tools/gen_audio.py

All but seven are synthesised here. They are original and carry the project licence. The seven (the flat's door
opening, the car door opening, the starter, the engine dying, the engine cruising, its rev at the overtake and the slow
car's old engine) are cut from CC0 recordings in art/sounds/vendor/ (SOURCE.md).
"""
import math
import random
import struct
import wave
from pathlib import Path

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "assets" / "audio"
rng = random.Random(1147)


def silence(sec):
    return [0.0] * int(sec * SR)


def noise(sec, r=rng):
    return [r.uniform(-1, 1) for _ in range(int(sec * SR))]


def lowpass(x, cutoff):
    a = 1 - math.exp(-2 * math.pi * cutoff / SR)
    y, out = 0.0, []
    for s in x:
        y += a * (s - y)
        out.append(y)
    return out


def highpass(x, cutoff):
    lp = lowpass(x, cutoff)
    return [s - l for s, l in zip(x, lp)]


def env_exp(n, decay):
    return [math.exp(-i / SR / decay) for i in range(n)]


def mix(*tracks):
    n = max(len(t) for t in tracks)
    return [sum(t[i] for t in tracks if i < len(t)) for i in range(n)]


def at(x, sec, total):
    out = [0.0] * int(total * SR)
    o = int(sec * SR)
    for i, s in enumerate(x):
        if o + i < len(out):
            out[o + i] += s
    return out


def gain(x, g):
    return [s * g for s in x]


def normalize(x, peak=0.9):
    m = max(abs(s) for s in x) or 1.0
    return [s * peak / m for s in x]


def fade(x, fin=0.005, fout=0.02):
    n = len(x)
    a, b = int(fin * SR), int(fout * SR)
    return [s * min(1.0, i / max(a, 1), (n - i) / max(b, 1)) for i, s in enumerate(x)]


def write(name, data, rate=SR):
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in data))


def save(name, x, peak=0.9):
    write(name, normalize(x, peak))


def modes(sec, partials, pitch=1.0):
    """Free vibration after a strike. Each mode has its own frequency, decay time and coupling."""
    return mix(*(tone(f * pitch, sec, decay, weight) for f, decay, weight in partials))


def contact(x, cutoff, drive=1.4):
    """Damp the very top, remove DC and round the crest before setting the 100 ms level."""
    body = highpass(lowpass(x, cutoff), 42)
    return fade([math.tanh(s) for s in normalize(body, drive)], 0.0008, 0.022)


def knock(seed, pitch):
    """Knuckles into plaster over a hollow partition. The wall speaks after the knuckle has left it."""
    r = random.Random(seed)
    wall = modes(0.34, [(111, 0.060, 0.55), (193, 0.042, 0.71), (326, 0.03, 0.39), (574, 0.022, 0.31),
                        (911, 0.012, 0.21)], pitch)
    put(wall, puff(r, 0.18, 620, 0.028), 0, 2.6)
    put(wall, tick(r, 0.03, 790, 3700, 0.004), 0.001, 1.4)
    put(wall, lowpass(wall, 960), 0.023, 0.22)  # first reflection from the far wall
    return contact(wall, 3400, 2.1)


def footstep(seed, surface):
    """One shoe rolling from heel to ball. Grit shifts on the road. In the flat the visitor has a hard,
    dragging heel with a longer reflection, distinct even when the player is walking too."""
    r = random.Random(seed)
    visitor, road = surface == "visitor", surface == "road"
    out = silence(0.31)
    toe = r.uniform(0.082, 0.122) if visitor else r.uniform(0.054, 0.088)
    for t, weight in [(0, 1.0), (toe, r.uniform(0.42, 0.72))]:
        put(out, puff(r, 0.165, r.uniform(190, 310), 0.032), t, weight * 3.2)
        put(out, tone(r.uniform(82, 120), 0.15, 0.027), t, weight * 0.24)
        put(out, tick(r, 0.06, 580, 2600, 0.014), t, weight * 0.41)
    if visitor:
        heel = modes(0.24, [(241, 0.033, 0.36), (552, 0.027, 0.25), (1263, 0.012, 0.24)], r.uniform(0.96, 1.04))
        put(out, heel, 0.003)
        put(out, tick(r, 0.02, 900, 4900, 0.004), 0.002, 1.2)
    # A scuff is many short contacts, scattered pebbles or a continuous brush across tile.
    for _ in range(14 if road else 32):
        t = r.uniform(0.012, toe + (0.11 if visitor else 0.068))
        grain = tick(r, 0.026, 1300, r.uniform(2600, 5400), 0.003 if road else 0.009)
        put(out, grain, t, r.uniform(0.22, 0.67) if road else r.uniform(0.045, 0.14))
    if not road:
        put(out, lowpass(out, 2100), 0.041 if visitor else 0.016, 0.34 if visitor else 0.19)
    return contact(out, 4800 if road else 3300)


def latch(seed, pitch=1.0):
    """A small spring snaps back against a plastic housing."""
    r = random.Random(seed)
    out = silence(0.105)
    for t, g in [(0, 1.0), (0.014, 0.63)]:
        put(out, tick(r, 0.036, 950, 4900, 0.004), t, g)
        put(out, modes(0.08, [(441, 0.010, 0.22), (1181, 0.008, 0.24), (2790, 0.005, 0.13)], pitch), t, g)
    return out


def car_lock():
    """Roof switch, a short actuator run and the lock pins bottoming out a few ms apart."""
    r = random.Random(1340)
    out = silence(0.32)
    put(out, latch(1341), 0, 0.88)
    motor = mix(tone(228, 0.16), tone(498, 0.16, amp=.43), gain(puff(r, 0.16, 1600, 0.12), 3))
    motor = varispeed(motor, lambda t: 0.89 + 0.23 * math.sin(t * 21))
    put(out, fade(motor, 0.025, 0.021), 0.014, 0.090)
    for t, g in [(0.141, 1.0), (0.179, 0.67)]:
        put(out, latch(1342, 0.65), t, g)
        put(out, puff(r, 0.145, 510, 0.024), t, g * 2)
        put(out, modes(0.18, [(127, 0.030, 0.48), (281, 0.024, 0.33), (739, 0.013, 0.25)]), t, g)
    return contact(out, 4100, 1.9)


def intercom_ring():
    """A cheap entry buzzer chattering in its case. Two short pulses clear the trailer's line at 0.9 s."""
    r = random.Random(1343)
    out = silence(0.89)
    for start, length, level in [(0, 0.32, 1), (0.424, 0.36, 0.86)]:
        put(out, latch(1344, 0.79), start, 0.45)
        t = 0.0
        while t < length:
            # A moving armature hits a plate every half-cycle on 50 Hz mains.
            plate = modes(0.07, [(398, 0.010, 0.24), (894, 0.016, 0.62), (1135, 0.011, 0.29), (1852, 0.008, 0.15)])
            put(plate, tick(r, 0.012, 1200, 3000, 0.003), 0, 0.46)
            put(out, plate, start + t, level * min(1, t / 0.026, (length - t) / 0.049) * r.uniform(0.57, 1))
            t += r.uniform(0.0097, 0.0103)
        for j in range(4):
            reed = tone(1070, 0.055, 0.030)
            put(out, fade(reed, 0.006, 0.01), start + 0.023 + 0.075 * j, level * 0.51)
    return contact(out, 2900)


def tone(freq, sec, decay=None, amp=1.0):
    n = int(sec * SR)
    e = env_exp(n, decay) if decay else [1.0] * n
    return [amp * math.sin(2 * math.pi * freq * i / SR) * e[i] for i in range(n)]


def loudest_100ms_db(x, rate=SR):
    """The highest RMS over any 100 ms of x, in dBFS: how docs/architecture.md's audio table measures files."""
    k = rate // 10
    acc = [0.0]
    for s in x:
        acc.append(acc[-1] + s * s)
    return 10 * math.log10(max(acc[i + k] - acc[i] for i in range(len(x) - k + 1)) / k)


def loopable(x, xfade=0.5):
    """Crossfades the tail into the head so the clip loops without a click."""
    k = int(xfade * SR)
    head, body, tail = x[:k], x[k:-k], x[-k:]
    blended = [tail[i] * (1 - i / k) + head[i] * (i / k) for i in range(k)]
    return body + blended


# ---- The road down (docs/superpowers/specs/2026-11-06-the-road-down-design.md) -------------------------------------
# Each sound has its own Random (never the module's rng), so the files above never
# change. They are saved with save_db(): the loudest 100 ms is set on purpose, the same figure docs/architecture.md's
# audio table lists, and nothing is louder than the flat's knock.

KNOCK_DB = -14.6  # knock1; no road sound's loudest 100 ms is above it
HALF_TAPS = 25
FC = 9500 / SR  # cutoff, in cycles per sample
HALF_FIR = [  # a Hann-windowed sinc low-pass, normalised: what halves the sample rate cleanly
    2 * FC * (math.sin(2 * math.pi * FC * m) / (2 * math.pi * FC * m) if m else 1.0) * (0.5 + 0.5 * math.cos(2 * math.pi * m / HALF_TAPS))
    for m in range(-(HALF_TAPS // 2), HALF_TAPS // 2 + 1)
]
HALF_FIR = [h / sum(HALF_FIR) for h in HALF_FIR]


def halve(x, loop=False):
    """Low-pass and decimate for compact QOA imports. Filter loops around the join to keep them seamless."""
    n, half = len(x), HALF_TAPS // 2
    if loop:
        return [sum(h * x[(i + m - half) % n] for m, h in enumerate(HALF_FIR)) for i in range(0, n, 2)]
    return [sum(h * x[i + m - half] for m, h in enumerate(HALF_FIR) if 0 <= i + m - half < n) for i in range(0, n, 2)]


def save_db(name, x, db, loop=False, half=False):
    """Scales x so its loudest 100 ms is db dBFS, refuses to clip or to click at a loop's join, and saves it
    (at half the sample rate if half)."""
    rate = SR // 2 if half else SR
    if half:
        x = halve(x, loop)
    y = gain(x, 10 ** ((db - loudest_100ms_db(x, rate)) / 20))
    peak = max(abs(s) for s in y)
    if db > KNOCK_DB or peak > 0.95:
        raise SystemExit(f"{name}: {db} dB is louder than the knock ({KNOCK_DB}), or peaks at {peak:.2f}")
    seam = abs(y[-1] - y[0])
    p99 = sorted(abs(b - a) for a, b in zip(y, y[1:]))[int(0.99 * (len(y) - 1))]
    if loop and seam > p99:  # the join jumps further than the sound itself does 99% of the time: a click
        raise SystemExit(f"{name}: its loop seam clicks")
    write(name, y, rate)
    print(f"{name}: {len(y) / rate:.2f} s at {rate} Hz, loudest 100 ms {loudest_100ms_db(y, rate):.1f} dBFS, peak {peak:.2f}"
          + (f", loop seam {seam:.4f} (p99 step {p99:.4f})" if loop else ""))


def put(out, x, sec, g=1.0, wrap=False):
    """Adds x into out (in place) at sec. With wrap, what runs past the end carries on at the start: a loop."""
    n, o = len(out), int(round(sec * SR))
    for i, s in enumerate(x):
        j = o + i
        if wrap:
            j %= n
        elif not 0 <= j < n:
            continue
        out[j] += s * g


def circ(f, x):
    """Runs the filter f round a loop three times and keeps the middle pass: its end flows into its start."""
    n = len(x)
    return f(x * 3)[n:2 * n]


def puff(r, sec, cutoff, decay):
    """A burst of low-passed noise that dies away: a thud, a puff of intake, a slap."""
    x = lowpass(noise(sec, r), cutoff)
    return [s * e for s, e in zip(x, env_exp(len(x), decay))]


def tick(r, sec, lo, hi, decay):
    """A short band-passed click."""
    x = highpass(lowpass(noise(sec, r), hi), lo)
    return [s * e for s, e in zip(x, env_exp(len(x), decay))]


def cabin(x):
    """What the car's body does to an engine: a 12 dB/octave roll-off from 900 Hz, and no drift below 30 Hz (a train
    of damped sines has a net area, so it would otherwise carry a DC offset)."""
    return highpass(lowpass(lowpass(x, 900), 900), 30)


def firing(r, body, size=1.0):
    """One cylinder firing, heard through a car's body: its boom, two overtones and a puff of intake."""
    return gain(mix(tone(body, 0.09, 0.014), tone(body * 2.1, 0.09, 0.009, 0.55), tone(body * 3.6, 0.09, 0.006, 0.25),
                    gain(puff(r, 0.02, 700, 0.006), 4.0)), size)


def firings(rate, n, shapes, amp, r, spread=0.07):
    """Places a firing wherever the integral of rate(t) (Hz) crosses a whole number, so it can speed up and slow down."""
    out, ph, k = [0.0] * n, 0.0, 0
    for i in range(n):
        ph += rate(i / SR) / SR
        if ph >= k + 1:
            k += 1
            put(out, shapes[k % len(shapes)], i / SR, amp(i / SR) * r.uniform(1 - spread, 1 + spread))
    return out


def indicator():
    """A dashboard indicator as a loop of one flash: the relay's tick at 0 and tock at 0.333 s, 0.667 s long (29400
    samples), so it flashes 90 times a minute. Both clicks have died away by the end, so the join is silence into a tick."""
    r = random.Random(1304)
    out = [0.0] * int(round(2 / 3 * SR))
    for t, f, g in ((0.0, 1.0, 1.0), (1 / 3, 0.78, 0.8)):
        click = mix(tick(r, 0.012, 1800, 5000, 0.0025), tone(950 * f, 0.03, 0.008, 0.6), tone(2300 * f, 0.02, 0.004, 0.3))
        put(out, fade(click, 0.0005, 0.0), t, g, wrap=True)  # 0.5 ms attack: the tick at the join starts from silence
    return out


def car_door_close():
    """A car door shut from outside, near: the panel's thud, a latch clack and a second small click, a puff of air
    past the seal."""
    r = random.Random(1305)
    out = [0.0] * int(0.5 * SR)
    put(out, puff(r, 0.25, 260, 0.045), 0.0, 2.2)
    put(out, tone(130, 0.2, 0.05, 0.5), 0.0)
    put(out, tick(r, 0.03, 1500, 4500, 0.006), 0.006, 0.9)
    put(out, tick(r, 0.02, 2200, 5500, 0.004), 0.038, 0.45)
    put(out, puff(r, 0.12, 1200, 0.05), 0.01, 0.2)
    return fade(out, 0.002, 0.05)


def lorry_pass():
    """A loaded lorry passing in the other lane, from inside our car, in 3.2 s. Closest at 1.5 s. It closes at
    26 m/s from 4 m off, so its diesel drops about 14 % in pitch as it passes (Doppler) and everything swells and
    fades with 1/distance: tyre roar, hiss, and one soft pressure wave as it goes by."""
    r = random.Random(1311)
    L, t0, v, y = 3.2, 1.5, 26.0, 4.0
    n = int(L * SR)

    def dist(t):
        return math.hypot(v * (t - t0), y)

    def g(t):
        return y / dist(t)

    def rate(t):
        return 52 * 343 / (343 + v * v * (t - t0) / dist(t))

    diesel = mix(firing(r, 78, 1.3), gain(tick(r, 0.02, 700, 2500, 0.004), 0.6))
    engine = firings(rate, n, [diesel], g, r)
    low = lowpass(noise(L, r), 420)
    hiss = highpass(lowpass(noise(L, r), 3200), 700)
    roar = [low[i] * g(i / SR) * 2.2 + hiss[i] * g(i / SR) ** 1.6 * 0.5 for i in range(n)]
    whomp = lowpass(noise(L, r), 110)
    whomp = [w * 3.0 * math.exp(-((i / SR - t0) / 0.16) ** 2) for i, w in enumerate(whomp)]
    return fade(highpass(mix(engine, roar, whomp), 30), 0.2, 0.25)


def insects_loop():
    """A night jungle: three cicada bands droning, swelling and fading, with four crickets chirping at their own
    rates on top. 6 s. The cicadas' buzz and swell rates are whole cycles per loop. The crickets' chirp periods do not
    divide the loop, so each chirp sits at a jittered time and wraps round the end."""
    r = random.Random(1312)
    L = 6.0
    n = int(L * SR)

    def band(lo, hi):
        return circ(lambda x: highpass(highpass(lowpass(lowpass(x, hi), hi), lo), lo), noise(L, r))

    out = [0.0] * n
    for lo, hi, buzz, swell, phase, g in ((3800, 6200, 90, 1, 0.0, 2.0), (5200, 7800, 120, 2, 1.3, 1.2),
                                           (1400, 3000, 60, 3, 2.4, 1.5)):
        b = band(lo, hi)
        for i in range(n):
            t = i / SR
            out[i] += g * b[i] * (0.6 + 0.4 * math.cos(2 * math.pi * buzz * t)) \
                * (0.55 + 0.45 * math.sin(2 * math.pi * swell * t / L + phase))
    for fc, period, pulses, gap, g in ((4300, 0.78, 3, 0.030, 1.0), (4800, 0.52, 4, 0.024, 0.8),
                                       (5500, 1.15, 2, 0.040, 0.7), (3900, 0.66, 3, 0.028, 0.45)):
        pulse = [math.sin(2 * math.pi * fc * i / SR) * math.sin(math.pi * i / (0.018 * SR)) ** 2 for i in range(int(0.018 * SR))]
        for k in range(int(L / period)):
            if r.random() < 0.15:  # a chirp missed
                continue
            a, t = r.uniform(0.5, 1.0), k * period + r.uniform(-0.06, 0.06)
            for j in range(pulses):
                put(out, pulse, t + j * gap, g * a * 0.7, wrap=True)
    floor = circ(lambda x: lowpass(x, 3000), noise(L, r))
    return mix(out, gain(floor, 0.1))


def thump_roof(seed=1309):
    """A dent flexes back above the listener. The roof lining muffles the strike, then the trim chatters."""
    r = random.Random(seed)
    out = silence(0.90)
    put(out, puff(r, 0.28, 310, 0.056), 0, 3.5)
    put(out, tick(r, 0.09, 610, 2300, 0.014), 0.003, 1.2)
    skin = modes(0.55, [(79, 0.092, 0.76), (137, 0.068, 0.54), (221, 0.051, 0.4),
                       (373, 0.037, 0.35), (522, 0.025, 0.16)], r.uniform(0.97, 1.03))
    put(out, varispeed(skin, lambda t: 0.91 + 0.32 * math.exp(-t / 0.042)), 0.002)
    put(out, lowpass(skin, 340), r.uniform(0.11, 0.16), -.29)
    for t in (0.038, 0.063, 0.153, 0.177, 0.241):
        put(out, tick(r, 0.039, 550, 3100, 0.008), t, r.uniform(0.18, 0.48))
    return contact(out, 2100, 2.3)


def knock_glass():
    """A fingertip against the side window. Broad pane modes and a dull kick through the rubber channel."""
    r = random.Random(1310)
    pane = modes(0.40, [(217, 0.033, 0.24), (398, 0.027, 0.38), (713, 0.036, 0.65), (1133, 0.025, 0.41),
                       (1915, 0.012, 0.32), (2963, 0.008, 0.27)])
    put(pane, tick(r, 0.04, 820, 5600, 0.005), 0, 1.9)
    put(pane, puff(r, 0.18, 590, 0.025), 0.008, 1.92)
    put(pane, lowpass(pane, 2600), 0.009, 0.23)
    put(pane, tick(r, 0.038, 550, 3000, 0.007), 0.048, 0.39)
    return contact(pane, 5200, 1.35)


def wet_flap():
    """A wet slap of flesh and a squelch as it peels away. Close, but quiet: it is not meant to startle."""
    r = random.Random(1313)
    out = [0.0] * int(0.6 * SR)
    put(out, puff(r, 0.3, 800, 0.03), 0.0, 1.4)
    put(out, tick(r, 0.03, 500, 2600, 0.007), 0.0, 0.5)
    y, sq = 0.0, []
    for i in range(int(0.35 * SR)):  # noise through a lowpass that closes from 1400 Hz to 180 Hz
        t = i / SR
        y += (1 - math.exp(-2 * math.pi * (180 + 1220 * math.exp(-t / 0.08)) / SR)) * (r.uniform(-1, 1) - y)
        sq.append(y * math.exp(-t / 0.12) * (0.6 + 0.4 * math.sin(2 * math.pi * 31 * t)) * 3.0)
    put(out, sq, 0.02)
    return fade(out, 0.002, 0.1)


def drip():
    """One heavy drop into something wet, in a small hollow space: a rising plink and two dull echoes."""
    d = []
    ph = 0.0
    for i in range(int(0.25 * SR)):
        t = i / SR
        ph += 2 * math.pi * (560 + 1000 * (1 - math.exp(-t / 0.02))) / SR
        d.append(math.sin(ph) * min(1.0, t / 0.002) * math.exp(-t / 0.04))
    dull = lowpass(d, 2200)
    out = [0.0] * int(0.8 * SR)
    put(out, d, 0.0)
    put(out, dull, 0.09, 0.3)
    put(out, dull, 0.17, 0.12)
    return fade(out, 0.001, 0.15)


def resonance(x, freq, decay):
    """Let noisy air excite a short, damped cavity. The poles are a conjugate pair below unit radius."""
    radius = math.exp(-1 / (decay * SR))
    a, b = 2 * radius * math.cos(math.tau * freq / SR), radius * radius
    y, prev, out = 0, 0, []
    for s in x:
        prev, y = y, s + a * y - b * prev
        out.append(y)
    return normalize(out)


def rattle():
    """Two constricted air currents, in then out. The wet obstruction flutters irregularly on the outflow."""
    r = random.Random(1314)
    out = silence(2.2)
    for start, length, level, rough in [(0.06, 0.94, 0.68, 0.22), (1.12, 1.04, 1.0, 0.61)]:
        air = highpass(lowpass(noise(length, r), 1380), 310)
        throat = resonance(air, 514 if start < 1 else 318, 0.006)
        hiss = resonance(air, 1250 if start < 1 else 880, 0.002)
        rasp = resonance(air, 209, 0.009)
        i, phase = 0, 0.0
        while i < len(air):
            period = int(SR / r.uniform(21, 46))
            # Small breaks in the air column. Short, damped pulses keep the source locatable.
            put(throat, puff(r, 0.028, 460, 0.006), i / SR, rough * r.uniform(0.6, 3.6))
            for j in range(i, min(len(air), i + period)):
                phase += math.tau / period
                env = math.sin(math.pi * j / len(air)) ** 1.9
                env *= 0.82 + 0.13 * math.sin(j / SR * 32) + 0.1 * math.sin(j / SR * 79)
                flow = 0.52 * air[j] + 0.32 * hiss[j] + 0.52 * throat[j] + rough * rasp[j]
                out[int(start * SR) + j] = level * env * flow * (1 + rough * math.sin(phase))
            i += period
    return contact(out, 1600, 1.35)


def phone_ring_mobile():
    """An ordinary mobile ringing, on a table, as a loop of one ring: two runs of four soft digital beeps and a buzz
    from the vibration motor under them, then a pause. 2.1 s; it ends in silence, so the join is silence into a beep.
    No real phone's tune."""
    out = [0.0] * int(2.1 * SR)
    beep = [(math.sin(2 * math.pi * 1480 * i / SR) + math.sin(2 * math.pi * 4440 * i / SR) / 3
             + math.sin(2 * math.pi * 7400 * i / SR) / 5) * math.sin(math.pi * i / (0.085 * SR)) ** 0.5
            for i in range(int(0.085 * SR))]
    buzz = [(1 if math.sin(2 * math.pi * 170 * i / SR) > 0 else -1) * math.sin(math.pi * i / (0.55 * SR))
            for i in range(int(0.55 * SR))]
    buzz = lowpass(buzz, 700)
    for start in (0.0, 0.67):
        for j in range(4):
            put(out, beep, start + j * 0.145)
        put(out, buzz, max(start - 0.01, 0.0), 0.4)
    return circ(lambda x: lowpass(x, 5000), out)


def lorry_idle():
    """A loaded lorry's diesel idling, from a few metres off outside: a six-cylinder at 600 rpm (30 firings a
    second, each a low boom with its injector's clatter) over a rumble. 60 firings in 2 s, so it is seamless."""
    r = random.Random(1315)
    n, fire = 2 * SR, 30
    cyl = [mix(firing(r, b, 1.2), gain(tick(r, 0.015, 900, 3000, 0.003), 0.5)) for b in (58, 66, 61, 70, 63, 68)]
    out = [0.0] * n
    for k in range(60):
        put(out, cyl[k % 6], k / fire, r.uniform(0.85, 1.1), wrap=True)
    rumble = circ(lambda x: lowpass(x, 120), noise(2.0, r))
    return circ(lambda x: highpass(lowpass(x, 2500), 30), mix(out, gain(rumble, 1.2)))


def lorry_brake():
    """A lorry's air brakes as it stops: the valve's chuff, then a long hiss of air that dies away, 1.3 s."""
    r = random.Random(1316)
    n = int(1.3 * SR)
    hiss = highpass(lowpass(noise(1.3, r), 6500), 1600)
    hiss = [s * min(1.0, i / (0.03 * SR)) * math.exp(-i / SR / 0.45) for i, s in enumerate(hiss)]
    out = [0.0] * n
    put(out, puff(r, 0.08, 500, 0.02), 0.0, 1.5)
    put(out, hiss, 0.02)
    return fade(out, 0.002, 0.2)


def wind_loop():
    """The wind on the mountain at night, under everything on the road and still there when the insects stop: a low
    rush in the trees that swells and eases in slow gusts, breathier at the top of the strong ones. 12 s. The gusts are
    whole cycles of the loop and every filter runs round it (circ), so it is seamless."""
    r = random.Random(1318)
    L = 12.0
    low = circ(lambda x: highpass(lowpass(lowpass(x, 380), 380), 40), noise(L, r))
    rush = circ(lambda x: highpass(highpass(lowpass(lowpass(x, 1700), 1700), 450), 450), noise(L, r))
    out = []
    for i, (a, b) in enumerate(zip(low, rush)):
        t = i / SR
        gust = 0.75 + 0.17 * math.sin(2 * math.pi * 2 * t / L + 0.7) + 0.08 * math.sin(2 * math.pi * 5 * t / L + 2.1)
        out.append(a * gust + b * 0.35 * gust ** 3)
    return out


# ---- Recorded sounds (art/sounds/vendor/SOURCE.md) -------------------------------------------------------------------
# Seven sounds that read as a synthesiser, a drum, a helicopter and a bouncing ball when they were synthesised, cut
# from recordings.

VENDOR = Path(__file__).resolve().parent.parent / "art" / "sounds" / "vendor"
ROLL = 14.0 / 2.25  # s: StallMission's car rolls to a stop from CRUISE_SPEED at ROLL_DECEL
ROAD_DB = -45.4  # the synthesised engine_loop's road rumble as heard in the car (its file at -16.0, played at -13.5)


def recording(name, start, end):
    """Seconds start to end of one of the recordings in VENDOR, as floats: they are mono, 16-bit, 44.1 kHz."""
    with wave.open(str(VENDOR / f"{name}.wav")) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, SR)
        w.setpos(int(start * SR))
        raw = w.readframes(int((end - start) * SR))
    return [v / 32768 for (v,) in struct.iter_unpack("<h", raw)]


def splice(*parts, xfade=0.02):
    """Joins pieces end to end, each crossfading into the next over xfade seconds."""
    out, k = list(parts[0]), int(xfade * SR)
    for p in parts[1:]:
        for i in range(k):
            out[len(out) - k + i] += (p[i] - out[len(out) - k + i]) * i / k
        out += p[k:]
    return out


def curve(keys, t):
    """Piecewise-linear through (seconds, value) keys, held flat past both ends."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return keys[-1][1]


def varispeed(x, rate):
    """Plays x at rate(t) times its speed (t in seconds of output), as a tape would: pitch and pace together."""
    out, pos = [], 0.0
    while pos < len(x) - 1:
        i = int(pos)
        out.append(x[i] + (x[i + 1] - x[i]) * (pos - i))
        pos += rate(len(out) / SR)
    return out


def seamless(x, xfade=0.5):
    """A loop from x: its last xfade seconds crossfade (equal power) into its first, so its end flows into its start."""
    k = int(xfade * SR)
    out = x[k:]
    for i in range(k):
        a = 0.5 * math.pi * i / k
        out[len(out) - k + i] = x[len(x) - k + i] * math.cos(a) + x[i] * math.sin(a)
    return out


def engine_loop():
    """The couple's hatchback cruising, from the back seat: a car at a steady speed with its windows up and crickets
    outside, a seamless 6 s loop. RoadMain plays it at its own speed at the 9 m/s cruise, 0.78x standing and 1.12x at
    14 m/s."""
    return seamless(recording("fs-383476-car-interior-driving", 0.0, 6.5))


def rev():
    """The hatchback opened up for the overtake, from inside (by engine_loop's recordist): 4.25 s of a car pulling hard,
    its revs climbing, then easing off. Played in his head, so it rides with the car as it pulls out (RoadMain,
    overtake)."""
    return fade(recording("fs-383470-car-interior-driving-01", 0.5, 4.75), 0.15, 0.6)


def old_engine_loop():
    """The slow car ahead: an old engine at a crawl (an old Toyota idling in a car park), heard from outside and dull at
    the top, a seamless 4.5 s loop."""
    return circ(lambda y: highpass(lowpass(y, 1500), 30), seamless(recording("fs-772236-old-toyota-idle", 0.0, 5.0)))


def door_open():
    """The flat's door opening: the handle and latch, then the hinge grinding as it swings (a Paris apartment door,
    with the wait between them cut). Close to the microphone the handle was 20 dB over its loudness; it is brought
    down to 2 dB over the hinge's peaks, as the file is peak-normalised like the flat's others."""
    src = "bsb-1702-apartment-door-opening"
    latch, hinge = recording(src, 0.0, 0.42), recording(src, 1.25, 2.25)
    latch = gain(latch, max(abs(s) for s in hinge) * 10 ** (2 / 20) / max(abs(s) for s in latch))
    return fade(splice(latch, hinge, xfade=0.03), 0.002, 0.15)


def car_door_open():
    """A car door opened from outside, near: the handle, then the latch letting go and the door swinging out (a
    Peugeot 107's, with the wait between them cut)."""
    src = "bsb-1526-car-door"
    return fade(splice(recording(src, 0.0, 0.3), recording(src, 0.66, 1.2)), 0.002, 0.08)


def starter_crank():
    """A starter turning an engine that will not catch, through the car's body: 1.7 s of the first try of a hard
    start, then the key let go."""
    src = "bsb-0872-car-difficult-start"
    x = splice(recording(src, 0.1, 1.8), recording(src, 2.75, 3.25), xfade=0.05)
    return fade(lowpass(lowpass(x, 2500), 2500), 0.002, 0.08)


def engine_sputter():
    """The hatchback dying as it rolls, from inside: its revs fall from the cruise to a rough idle that stumbles twice,
    then it coughs and stops (an engine with a damaged muffler), through the car's body. Under it the tyres roll on,
    at the loop's road level and fading as the car slows, until it stands ROLL seconds on. Played in his head, so it
    rides with the car (RoadMain, lights_dying)."""
    src = "bsb-1571-damaged-muffler"
    revs = [(0.0, 1.6), (0.3, 1.0), (0.55, 0.92), (0.7, 0.98), (0.95, 0.85), (1.1, 0.93), (1.3, 0.8)]
    run = varispeed(recording(src, 0.0, 2.2), lambda t: curve(revs, t))[:int(1.35 * SR)]
    dips = [(0.5, 1.0), (0.53, 0.3), (0.62, 0.3), (0.66, 1.0), (0.92, 1.0), (0.95, 0.2), (1.08, 0.25), (1.12, 1.0)]
    run = [s * curve(dips, i / SR) for i, s in enumerate(run)]
    engine = splice(run, recording(src, 2.3, 3.25), xfade=0.04)  # the last cough, and it stops
    engine = highpass(lowpass(lowpass(engine, 1500), 1500), 30)
    engine = gain(engine, 10 ** ((-17.0 - loudest_100ms_db(engine)) / 20))
    road = lowpass(noise(ROLL + 0.3, random.Random(1307)), 246)  # engine_loop's road, at its pitch at 14 m/s (1.54x)
    road = cabin([s * max(0.0, 1 - i / SR / ROLL) ** 1.2 for i, s in enumerate(road)])
    road = gain(road, 10 ** ((ROAD_DB - loudest_100ms_db(road[int(0.1 * SR):int(0.6 * SR)])) / 20))
    return fade(mix(engine, road), 0.0, 0.2)


def road_sounds():
    """Every sound the road's tasks name. Seven are loops, imported with edit/loop_mode=2 and only ever started with
    RoadAudio.set_loop: the four _loop files, the indicator (one flash), the phone (one ring) and the lorry's idle.
    The rest play once."""
    save_db("engine_loop", engine_loop(), -16.0, loop=True, half=True)
    save_db("old_engine_loop", old_engine_loop(), -20.0, loop=True, half=True)
    save_db("insects_loop", insects_loop(), -27.0, loop=True)  # full rate: 13% of its power is above 11 kHz
    save_db("wind_loop", wind_loop(), -24.0, loop=True, half=True)
    save_db("rev", rev(), KNOCK_DB, half=True)  # as loud as a road sound may be, played in his head at 0 dB
    save_db("indicator", indicator(), -24.0, loop=True)
    for i in range(4):
        save_db(f"road_step_{i + 1}", footstep(i + 20, "road"), -19.5, half=True)
    save_db("car_lock", car_lock(), -19.0)
    save_db("car_door_close", car_door_close(), -17.0)
    save_db("car_door_open", car_door_open(), -23.0)
    save_db("lorry_pass", lorry_pass(), -17.0, half=True)
    # Played in his head at 0 dB, as loud as the pool player at max_db had it (docs/architecture.md, Audio levels).
    save_db("engine_sputter", engine_sputter(), -17.0, half=True)
    save_db("starter_crank", starter_crank(), -19.0, half=True)
    save_db("thump_roof", thump_roof(), -18.5)  # heard at the +3 dB max_db cap near his head: -15.5
    save_db("knock_glass", knock_glass(), -19.0)
    save_db("wet_flap", wet_flap(), -27.0)
    save_db("drip", drip(), -28.0)
    save_db("rattle", rattle(), -27.0, half=True)
    save_db("phone_ring_mobile", phone_ring_mobile(), -19.0, loop=True, half=True)
    save_db("lorry_idle", lorry_idle(), -20.0, loop=True, half=True)
    save_db("lorry_brake", lorry_brake(), -21.0, half=True)


def thump3():
    """The flat's bedroom wall knocking after the road, with the roof's body (thump_roof) and knock3's timing: three
    thumps at 0, 0.38 and 0.74 s in 1.3 s, the second a little softer."""
    return mix(at(thump_roof(), 0.0, 1.3), at(gain(thump_roof(1360), 0.87), 0.38, 1.3),
               at(thump_roof(1361), 0.74, 1.3))


def intercom_road():
    """What the intercom's last call sounds like after the road: wind that swells and the road's idling engine, for 3 s,
    heard through a door speaker (300 to 3400 Hz)."""
    r = random.Random(1331)
    n = 3 * SR
    wind = lowpass(noise(3.0, r), 1200)
    wind = [s * 1.5 * (0.3 + 0.7 * math.sin(math.pi * i / n)) for i, s in enumerate(wind)]
    engine = engine_loop()[:n]
    engine = gain(engine, 10 ** ((loudest_100ms_db(wind) - loudest_100ms_db(engine)) / 20))  # as loud as the wind
    return fade(highpass(lowpass(mix(wind, engine), 3400), 300), 0.05, 0.4)


def bridge_sounds():
    """The flat after the road (docs/superpowers/specs/2026-11-06-road-flat-bridge-design.md): the wall knocks with the
    roof's body, and the intercom's last call has the road in it."""
    save_db("thump3", thump3(), KNOCK_DB)
    save_db("thump1", thump_roof(), KNOCK_DB)
    save_db("intercom_road", intercom_road(), -22.0, half=True)


def door_shut(slam):
    """The tongue skips over the strike plate as the panel meets the frame. A slam shakes the handle."""
    r = random.Random(1346 if slam else 1345)
    out = silence(0.79 if slam else 0.39)
    put(out, latch(1350, 0.71), 0.0, 0.62)
    put(out, puff(r, 0.34, 390, 0.067 if slam else 0.032), 0.018, 3.9)
    put(out, modes(0.35, [(89, 0.079, 0.55), (145, 0.049, 0.54), (293, 0.034, 0.25), (578, 0.019, 0.17)]), 0.018)
    put(out, latch(1351, 0.92), 0.083, 0.86 if slam else 1.15)
    put(out, latch(1352, 0.52), 0.134, 0.33)
    if slam:
        put(out, lowpass(out, 1400), 0.052, 0.48)
        for t in [0.079, 0.101, 0.14, 0.19]:
            put(out, tick(r, 0.052, 700, 3900, 0.014), t, 0.34)
        put(out, puff(r, 0.6, 500, 0.114), 0.081, 1.6)
    return contact(out, 3400, 2.6 if slam else 1.65)


def flat_sounds():
    for i in range(4):
        save_db(f"footstep_{i + 1}", footstep(10 + i, "tile"), -19.0, half=True)
        save_db(f"visitor_step_{i + 1}", footstep(14 + i, "visitor"), -18.0, half=True)
    knocks = silence(1.3)
    for i, (t, pitch, weight) in enumerate([(0, 1, 1), (0.38, 0.97, 0.89), (0.74, 1.03, 1)]):
        put(knocks, knock(1355 + i, pitch), t, weight)
    save_db("knock3", knocks, KNOCK_DB)
    save_db("knock1", knock(1358, 1.0), KNOCK_DB)
    save_db("door_close", door_shut(False), -21)
    save_db("door_slam", door_shut(True), -15)
    save_db("switch", contact(latch(1347), 4300), -26)
    save_db("phone_button", contact(latch(1348, 1.46), 3200), -27)
    save_db("intercom_ring", intercom_ring(), -17)


def main():
    flat_sounds()
    # Preserve the original seeded noise in the unchanged buzzer, drone and tap. Previous generator
    # consumed four knuckles, four steps, three door movements and the light switch before the buzzer.
    for seconds in [0.02] * 4 + [0.16, 0.12] * 4 + [0.9, 0.05, 0.35, 0.04, 0.8, 0.5, 0.03, 0.03]:
        for _ in range(int(seconds * SR)):
            rng.random()
    save("door_open", door_open())
    buzz = [
        (math.sin(2 * math.pi * 100 * i / SR) + 0.5 * math.sin(2 * math.pi * 200 * i / SR)) * (0.5 + 0.5 * (rng.random() > 0.15))
        for i in range(int(1.5 * SR))
    ]
    save("buzz", fade(buzz, 0.02, 0.1), 0.5)
    drone_len = 12.5
    n = int(drone_len * SR)
    dr = [
        0.5 * math.sin(2 * math.pi * 55 * i / SR) * (0.7 + 0.3 * math.sin(2 * math.pi * 0.08 * i / SR))
        + 0.3 * math.sin(2 * math.pi * 82.6 * i / SR) * (0.6 + 0.4 * math.sin(2 * math.pi * 0.13 * i / SR + 1))
        for i in range(n)
    ]
    dr = mix(dr, gain(lowpass(noise(drone_len), 180), 1.5))
    save("drone", loopable(dr), 0.5)
    hum = [
        0.6 * math.sin(2 * math.pi * 100 * i / SR) + 0.25 * math.sin(2 * math.pi * 200 * i / SR) + 0.1 * math.sin(2 * math.pi * 300 * i / SR)
        for i in range(int(2.0 * SR))
    ]
    save("hum", hum, 0.3)
    n = int(2.6 * SR)
    swell = [
        (math.sin(2 * math.pi * 49 * i / SR) + 0.35 * math.sin(2 * math.pi * 740 * i / SR) + 0.3 * math.sin(2 * math.pi * 777 * i / SR))
        * min(1.0, i / (0.25 * SR)) * math.exp(-i / SR / 1.0)
        for i in range(n)
    ]
    save("stinger", fade(swell, 0.01, 0.3), 0.8)
    ding = mix(tone(1318.5, 1.6, 0.5, 0.6), at(tone(1046.5, 1.6, 0.6, 0.6), 0.35, 2.0))
    save("lift_ding", fade(ding, 0.002, 0.2), 0.6)
    water = highpass(lowpass(noise(3.0), 2500), 300)
    save("tap_running", loopable(water, 0.4), 0.35)
    # The home beds (act 1, then they stop one at a time). Each has its own Random, so the files above never
    # change. Every one is 0.5 s longer than its loop and made seamless by loopable().
    beds = {}
    r = random.Random(1201)
    air = lowpass(noise(6.5, r), 900)
    beds["fan"] = [  # air with a blade-pass swell, 7 per 6 s loop, and a faint motor
        a * (1 + 0.25 * math.sin(2 * math.pi * 7 / 6 * i / SR)) + 0.025 * math.sin(2 * math.pi * 100 * i / SR)
        for i, a in enumerate(air)
    ]
    r = random.Random(1202)
    rumble = lowpass(noise(4.5, r), 300)
    beds["fridge"] = [  # compressor hum, wobbling once per 4 s loop
        (math.sin(2 * math.pi * 50 * i / SR) + 0.5 * math.sin(2 * math.pi * 100 * i / SR) + 0.25 * math.sin(2 * math.pi * 150 * i / SR))
        * (0.85 + 0.15 * math.sin(2 * math.pi * 0.25 * i / SR)) + rumble[i]
        for i in range(len(rumble))
    ]
    r = random.Random(1203)
    n = int(12.5 * SR)
    envs, who, t = ([0.0] * n, [0.0] * n), 0, 0.0
    while t < 12.5:  # two voices taking turns: a phrase of syllables, softer towards its end, then a pause
        start, phrase = t, r.uniform(1.0, 3.0)
        while t < start + phrase:
            d, a = 1 / r.uniform(3.0, 5.0), r.uniform(0.5, 1.0) * (1 - 0.3 * (t - start) / phrase)
            for i in range(int(t * SR), min(int((t + d) * SR), n)):
                envs[who][i] = a * max(0.0, math.sin(math.pi * (i / SR - t) / d))
            t += d
        t += r.uniform(0.3, 0.8)
        who = 1 - who if r.random() < 0.7 else who
    deep, light = lowpass(highpass(noise(12.5, r), 200), 500), lowpass(highpass(noise(12.5, r), 300), 700)
    talk = [deep[i] * envs[0][i] + light[i] * envs[1][i] for i in range(n)]
    beds["tv_murmur"] = lowpass(talk, 450)  # through the wall
    for name, x in beds.items():
        x = normalize(loopable(x, 0.5), 0.5)
        seam = abs(x[-1] - x[0])
        p99 = sorted(abs(b - a) for a, b in zip(x, x[1:]))[int(0.99 * (len(x) - 1))]
        print(f"{name}: loudest 100 ms {loudest_100ms_db(x):.1f} dBFS, loop seam {seam:.4f} (p99 step {p99:.4f})")
        if seam > p99:  # the join jumps further than the sound itself does 99% of the time: a click
            raise SystemExit(f"{name}: its loop seam clicks")
        save(name, x, 0.5)
    road_sounds()
    bridge_sounds()


if __name__ == "__main__":
    main()
