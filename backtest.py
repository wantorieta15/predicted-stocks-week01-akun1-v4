"""Monte Carlo varian v4 terhadap skor asli MPPM gamma=10.

Lima split harian: dua sesi pertama (23-24 Des 2026) flat untuk
agent walta-steady-basket, tiga sesi race (28-30 Des) disimulasikan
dengan jalur intraday Brown 78 langkah dan lock intraday persis
parameter bot.py (stop -3,5%, trailing arm +3,0% gap 1,5 poin,
guard drawdown -9%).

Parameter drift/vol dari adjclose Yahoo 1.255 hari (27 Des 2021-
24 Des 2026), decay ETF berleverage terkandung di harga historis:
keranjang lama 8 ETF gross 95% mean +0,037%/hari vol 0,91%/hari;
ladder 6 nama notional 190% mean +0,263%/hari vol 8,30%/hari.
Pengukuran penuh bootstrap hari historis (korelasi antar-simbol
utuh, 40.000 trial) memberi ladder median MPPM +0,016, p75 +1,854,
p90 +4,598, P(MPPM>3,56) 15,34% lawan keranjang lama median
-0,073, p90 +0,841, P(MPPM>3,56) 0,03%. Garis bayar peringkat 25
per 27 Des malam: MPPM 3,56. Angka Monte Carlo Brown di sini
pendekatan kasar untuk cek arah, bukan pengganti bootstrap itu.
"""

import math
import random
import statistics

GAMMA = 10.0
RF_DAILY = 0.00017
STEPS = 78
PAYLINE = 3.56


def mppm(daily: list[float]) -> float:
    """MPPM gamma=10 persis rumus kit kompetisi."""
    terms = [((1.0 + r) / (1.0 + RF_DAILY)) ** (1.0 - GAMMA)
             for r in daily]
    return (252.0 / (1.0 - GAMMA)) * math.log(sum(terms) / len(terms))


def sim_day(rng: random.Random, drift: float, vol: float,
            stop: float, arm: float | None, gap: float | None) -> float:
    """Satu hari: jalan Brown, stop/trailing diperiksa tiap langkah."""
    step_mu = drift / STEPS
    step_sd = vol / math.sqrt(STEPS)
    cum = peak = 0.0
    for _ in range(STEPS):
        cum += rng.gauss(step_mu, step_sd)
        peak = max(peak, cum)
        if cum <= stop:
            return stop
        if arm is not None and peak >= arm and cum <= peak - gap:
            return peak - gap
    return cum


def run(name: str, drift: float, vol: float, stop: float,
        arm: float | None, gap: float | None, dd_guard: float,
        trials: int = 20000, seed: int = 20261227) -> None:
    rng = random.Random(seed)
    scores = []
    for _ in range(trials):
        days = [0.0, 0.0]  # dua sesi pertama flat
        eq = peak_eq = 1.0
        halted = False
        for _ in range(3):  # sesi race 28-30 Des
            if halted:
                days.append(0.0)
                continue
            r = sim_day(rng, drift, vol, stop, arm, gap)
            days.append(r)
            eq *= 1.0 + r
            peak_eq = max(peak_eq, eq)
            if 1.0 - eq / peak_eq >= dd_guard:
                halted = True
        scores.append(mppm(days))
    scores.sort()
    print(f"{name:38s} P>0 {sum(1 for s in scores if s > 0) / trials:.1%} "
          f"median {statistics.median(scores):+.3f} "
          f"p75 {scores[int(trials * 0.75)]:+.3f} "
          f"p90 {scores[int(trials * 0.90)]:+.3f} "
          f"p97 {scores[int(trials * 0.97)]:+.3f} "
          f"P(MPPM>{PAYLINE}) "
          f"{sum(1 for s in scores if s > PAYLINE) / trials:.2%}")


if __name__ == "__main__":
    run("keranjang lama gross95 stop-0,8%",
        0.00037, 0.0091, -0.008, None, None, 0.014)
    run("ladder v4 lev190 trail+3/1,5 stop-3,5%",
        0.00263, 0.0830, -0.035, 0.03, 0.015, 0.09)
    run("ladder lev190 tanpa trailing stop-3,5%",
        0.00263, 0.0830, -0.035, None, None, 0.09)
    run("ladder lev190 bank+3 stop-3 (arm=gap~0)",
        0.00263, 0.0830, -0.03, 0.03, 0.0001, 0.08)
