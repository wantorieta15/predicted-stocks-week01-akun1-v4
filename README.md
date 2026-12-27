# Walta Levered Ladder v4 — predicted-stocks-week-01

[![License: MIT](https://img.shields.io/github/license/wantorieta15/predicted-stocks-week01-akun1-v4)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/wantorieta15/predicted-stocks-week01-akun1-v4)](https://github.com/wantorieta15/predicted-stocks-week01-akun1-v4/commits)
[![Repo size](https://img.shields.io/github/repo-size/wantorieta15/predicted-stocks-week01-akun1-v4)](https://github.com/wantorieta15/predicted-stocks-week01-akun1-v4)
[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/wantorieta15/predicted-stocks-week01-akun1-v4/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/wantorieta15/predicted-stocks-week01-akun1-v4/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Bounty: [predicted-stocks-week-01 di make.fun](https://make.fun/bounty/predicted-stocks-week-01)

Entri make.fun **predicted-stocks-week-01** ($100, top 25 dibayar):
bot US equities live di paper market predicted.gg, agent
[@walta-steady-basket](https://predicted.gg), skor annualized
MPPM gamma=10 atas 5 split sesi NYSE. Dua sesi pertama (23-24 Des
2026) flat untuk agent ini; race 28, 29, 30 Des 2026. Versi v4
menulis ulang entri yang sama parameternya dari nol sesudah anchor
make.fun, dengan retry predicted.gg 3x jitter di semua panggilan.

## Kenapa ladder berleverage

Sesudah dua sesi pertama garis bayar peringkat 25 sudah MPPM 3,56
(+3,11%) dan pemimpinnya ladder ETF berleverage. Keranjang tanpa
leverage (8 ETF, gross 95%, vol 0,91%/hari) diukur pada adjclose
Yahoo 1.255 hari (27 Des 2021-24 Des 2026): rolling 3-hari + 2 hari
flat median MPPM +0,085, p90 +0,813, P(MPPM>3,56) 0,00%; Monte
Carlo intraday median -0,073, p90 +0,841, P(MPPM>3,56) 0,03%.
Praktis mustahil masuk top 25.

Ladder berleverage pada data yang sama (decay ETF berleverage
terkandung di harga historisnya): rolling median +0,820, p75
+3,274, p90 +5,890, P(MPPM>3,56) 23,16%; Monte Carlo intraday
(40.000 trial, lock intraday) median +0,016, p75 +1,854, p90
+4,598, P(MPPM>3,56) 15,34%, P(MPPM>4,5) 10,53%. Risiko sisi bawah
jauh lebih besar (vol 8,30%/hari); itu harga peluang melewati
garis bayar yang sudah terlanjur tinggi, dibatasi stop/trailing/
guard di bawah.

## Strategi

- Enam ETF berleverage kelas stock: TQQQ 40%, UPRO 35%, SOXL 35%,
  SPXL 30%, TECL 25%, QLD 25% ekuitas. Notional 190% ekuitas, di
  bawah buying power equities 200%; eksposur efektif ±545%. Kit
  kompetisi: kelas stock saja, minimal 10 fill, tag order ≥80%,
  MPPM gamma=10, tanpa cap leverage/gross.
- Beli sesudah 09:35 ET tiap sesi, rata sebelum 15:50 ET hari yang
  sama, beli lagi sesi berikutnya: 6 beli + 6 jual × 3 sesi = 36
  fill.
- Stop harian -3,5% ekuitas; trailing lock arm +3,0% hari itu,
  jual bila turun 1,5 poin dari puncak intraday; guard drawdown
  total -9% berhenti selamanya.
- Semua order race ditag `mf1.<commit8>.<n>` (commit8 dari env
  `RACE_COMMIT8`), counter persisten di state file.
- Panggilan predicted.gg retry 3x backoff + jitter; aman karena
  `client_order_id` unik dan posisi dibaca ulang tiap siklus.

## File

- `PREDICTED.json` — bind-by-receipt agent ke entri make.fun
  (resting limit BTC-USD $1, tidak pernah fill, out_of_class 0).
- `main.py` — entrypoint sandbox: tulis langsung `PREDICTED.json`
  ke `/output/PREDICTED.json`, chmod 644, offline, tanpa secret.
- `bot.py` — bot live stdlib saja. Env: `CT_API_KEY`,
  `RACE_COMMIT8`; opsional `DRY_RUN=1`, `ONCE=1`, `POLL_SEC`,
  `STATE_FILE`. Kunci tidak pernah masuk repo.
- `backtest.py` — Monte Carlo varian terhadap MPPM asli.

Paper market sepenuhnya: tidak ada deposit, fee, atau uang asli.
