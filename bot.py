"""Walta Levered Ladder v4 — bot live predicted-stocks-week-01.

Paper market predicted.gg, agent walta-steady-basket. Skor MPPM
gamma=10 atas 5 split sesi NYSE; dua sesi pertama flat untuk agent
ini, race 28-30 Des 2026. Garis bayar peringkat 25 sesudah dua sesi
sudah MPPM 3,56, jadi keranjang tanpa leverage (vol 0,91%/hari,
P(MPPM>3,56) 0,03% Monte Carlo intraday) diganti ladder ETF
berleverage yang terukur P(MPPM>3,56) 15,34%, median +0,016,
p75 +1,854, p90 +4,598 (bootstrap hari historis adjclose Yahoo
1.255 hari, decay ETF berleverage terkandung di harga historis).

Strategi v4 (sama persis parameter terukur v2, ditulis ulang):
- TQQQ 40%, UPRO 35%, SOXL 35%, SPXL 30%, TECL 25%, QLD 25%
  ekuitas; notional 190%, di bawah buying power equities 200%;
  eksposur efektif sekitar 545%. Kelas stock saja, minimal 10
  fill, tag order >=80%.
- Beli sesudah 09:35 ET, rata sebelum 15:50 ET hari yang sama,
  beli lagi sesi berikutnya: 6 beli + 6 jual x 3 sesi = 36 fill.
- Stop harian -3,5% ekuitas; trailing lock arm +3,0% hari itu,
  jual bila turun 1,5 poin dari puncak intraday; guard drawdown
  total -9% dari puncak ekuitas berhenti selamanya.
- Order race ditag mf1.<commit8>.<n>, counter persisten; commit8
  dari env RACE_COMMIT8 (8 hex commit yang disubmit).
- Panggilan predicted.gg di-retry 3x dengan jitter supaya satu
  koneksi putus tidak menunda siklus stop/flatten 30 detik penuh.
  Retry aman: client_order_id unik membuat order ganda dikenali,
  dan siklus berikutnya membaca ulang posisi sebelum bertindak.

Env: CT_API_KEY, RACE_COMMIT8; opsional DRY_RUN=1, ONCE=1,
POLL_SEC (default 30), STATE_FILE, PREDICTED_API_URL.
Kunci tidak pernah masuk repo. Paper: tanpa deposit/uang asli.
"""

from __future__ import annotations

import json
import os
import random
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
ET = ZoneInfo("America/New_York")

BASKET = {"TQQQ": 0.40, "UPRO": 0.35, "SOXL": 0.35,
          "SPXL": 0.30, "TECL": 0.25, "QLD": 0.25}  # total 1,90
STOP_LOSS_DAY = -0.035
TRAIL_ARM = 0.03
TRAIL_GAP = 0.015
MAX_DRAWDOWN = 0.09
BUY_FROM_MIN = 575    # 09:35 ET
BUY_TO_MIN = 930      # 15:30 ET, sesudah itu tidak beli lagi
FLATTEN_MIN = 950     # 15:50 ET rata paksa
RACE_DATES = {"2026-12-28", "2026-12-29", "2026-12-30"}
RETRY_ATTEMPTS = 3


def retry_delay(attempt: int, rng: random.Random | None = None) -> float:
    """Backoff percobaan ke-`attempt` (0-based) + jitter acak.

    Basis 1,5 detik berlipat tiap percobaan, jitter uniform
    0..1,0 detik supaya banyak klien tidak retry serempak.
    """
    jitter = (rng or random).uniform(0.0, 1.0)
    return 1.5 * (2 ** attempt) + jitter


def missing_symbols(positions: list[dict]) -> list[str]:
    """Simbol BASKET yang belum terpegang (qty <= 0 / tidak ada)."""
    held = set()
    for pos in positions:
        try:
            qty = float(pos.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        if qty > 0:
            held.add(pos.get("symbol"))
    return [s for s in BASKET if s not in held]


def decide(day_pnl: float, peak_day_pnl: float, minutes_et: int,
           has_positions: bool, halted_today: bool, drawdown: float,
           missing_count: int = 0) -> str:
    """Keputusan murni: buy / sell_all / hold / halt_forever.

    Sesi reguler 09:30-16:00 ET = menit 570-960. Guard drawdown,
    stop harian, trailing lock, dan rata 15:50 selalu menang atas
    pembelian (termasuk pembelian pelengkap simbol yang hilang).
    """
    if drawdown >= MAX_DRAWDOWN:
        return "sell_all" if has_positions else "halt_forever"
    if not (570 <= minutes_et < 960):
        return "hold"
    if has_positions:
        if day_pnl <= STOP_LOSS_DAY:
            return "sell_all"
        if peak_day_pnl >= TRAIL_ARM and day_pnl <= peak_day_pnl - TRAIL_GAP:
            return "sell_all"
        if minutes_et >= FLATTEN_MIN:
            return "sell_all"
        if missing_count > 0 and not halted_today \
                and BUY_FROM_MIN <= minutes_et <= BUY_TO_MIN:
            return "buy"
        return "hold"
    if halted_today:
        return "hold"
    if BUY_FROM_MIN <= minutes_et <= BUY_TO_MIN:
        return "buy"
    return "hold"


class Predicted:
    """Klien tipis api.predicted.gg, stdlib saja, retry 3x jitter."""

    def __init__(self, api_key: str, dry_run: bool) -> None:
        self.api_key = api_key
        self.dry_run = dry_run

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        if self.dry_run and method == "POST":
            print(f"DRY_RUN POST {path} {json.dumps(body)}", flush=True)
            return {"order": {"status": "dry_run"}, "receipt": {}}
        last_exc: Exception | None = None
        for attempt in range(RETRY_ATTEMPTS):
            req = urllib.request.Request(
                API + path,
                method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json",
                         "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode())
            except Exception as exc:  # noqa: BLE001 - dilempar ulang
                last_exc = exc
                if attempt < RETRY_ATTEMPTS - 1:
                    delay = retry_delay(attempt)
                    print(f"  retry {method} {path} percobaan "
                          f"{attempt + 1}/{RETRY_ATTEMPTS} gagal ({exc}); "
                          f"tunggu {delay:.2f} dtk", flush=True)
                    time.sleep(delay)
        raise RuntimeError(
            f"{method} {path} gagal sesudah {RETRY_ATTEMPTS} "
            f"percobaan: {last_exc}")

    def account(self) -> dict:
        return self.call("GET", "/v1/account")

    def positions(self) -> list[dict]:
        doc = self.call("GET", "/v1/positions")
        return doc.get("items") or doc.get("positions") or []

    def order(self, client_id: str, symbol: str, side: str,
              notional: float | None = None,
              qty: float | None = None) -> dict:
        body = {"client_order_id": client_id, "symbol": symbol,
                "asset_class": "stock", "side": side, "type": "market",
                "time_in_force": "day"}
        if notional is not None:
            body["notional"] = f"{notional:.2f}"
        if qty is not None:
            body["qty"] = f"{qty:.6f}"
        return self.call("POST", "/v1/orders", body)


def load_state(path: Path) -> dict:
    if path.is_file():
        return json.loads(path.read_text())
    return {"seq": 0, "day": None, "baseline": None, "peak_day_pnl": 0.0,
            "halted_day": None, "peak": None, "halted_forever": False}


def save_state(path: Path, state: dict) -> None:
    path.write_text(json.dumps(state, indent=2) + "\n")
    os.chmod(path, 0o600)


def cycle(api: Predicted, commit8: str, state: dict,
          now_et: datetime) -> dict:
    account = api.account()
    equity = float(account["equity"])
    positions = [p for p in api.positions()
                 if p.get("symbol") in BASKET
                 and float(p.get("qty") or 0) > 0]
    today = now_et.strftime("%Y-%m-%d")
    if state["day"] != today:
        state["day"] = today
        state["baseline"] = equity
        state["peak_day_pnl"] = 0.0
    if state["peak"] is None or equity > state["peak"]:
        state["peak"] = equity
    baseline = state["baseline"] or equity
    day_pnl = equity / baseline - 1.0
    state["peak_day_pnl"] = max(state["peak_day_pnl"], day_pnl)
    drawdown = 1.0 - equity / state["peak"] if state["peak"] else 0.0
    minutes = now_et.hour * 60 + now_et.minute
    if today not in RACE_DATES:
        print(f"[{now_et.isoformat()}] bukan sesi race, diam", flush=True)
        return state
    missing = missing_symbols(positions)
    action = decide(day_pnl, state["peak_day_pnl"], minutes,
                    bool(positions), state["halted_day"] == today,
                    drawdown, missing_count=len(missing))
    if state["halted_forever"]:
        action = "sell_all" if positions else "hold"
    cash = float(account.get("cash") or 0)
    fees = float(account.get("fees_total") or 0)
    print(f"[{now_et.isoformat()}] equity={equity:.2f} cash={cash:.2f} "
          f"fees={fees:.2f} day_pnl={day_pnl:+.4%} "
          f"peak_day={state['peak_day_pnl']:+.4%} dd={drawdown:.4%} "
          f"pos={len(positions)} missing={','.join(missing) or '-'} "
          f"-> {action}", flush=True)
    if action == "buy":
        for symbol in missing:
            state["seq"] += 1
            cid = f"mf1.{commit8}.{state['seq']}"
            notional = equity * BASKET[symbol]
            try:
                res = api.order(cid, symbol, "buy", notional=notional)
            except Exception as exc:  # noqa: BLE001
                print(f"  buy {symbol} ${notional:.2f} {cid} GAGAL: {exc} "
                      f"(dicoba lagi siklus berikutnya)", flush=True)
                continue
            print(f"  buy {symbol} ${notional:.2f} {cid} "
                  f"status={res.get('order', {}).get('status')}", flush=True)
    elif action == "sell_all":
        for pos in positions:
            state["seq"] += 1
            cid = f"mf1.{commit8}.{state['seq']}"
            try:
                res = api.order(cid, pos["symbol"], "sell",
                                qty=float(pos["qty"]))
            except Exception as exc:  # noqa: BLE001
                print(f"  sell {pos['symbol']} {cid} GAGAL: {exc}",
                      flush=True)
                continue
            print(f"  sell {pos['symbol']} qty={pos['qty']} {cid} "
                  f"status={res.get('order', {}).get('status')}", flush=True)
        state["halted_day"] = today
        if drawdown >= MAX_DRAWDOWN:
            state["halted_forever"] = True
    elif action == "halt_forever":
        state["halted_forever"] = True
    return state


def main() -> int:
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not api_key:
        print("CT_API_KEY kosong", file=sys.stderr)
        return 2
    if len(commit8) != 8 or any(c not in "0123456789abcdef" for c in commit8):
        print("RACE_COMMIT8 harus 8 hex commit yang disubmit",
              file=sys.stderr)
        return 2
    if abs(sum(BASKET.values()) - 1.90) > 1e-9:
        print(f"total BASKET {sum(BASKET.values()):.4f} != 1,90; "
              f"tolak jalan supaya notional tidak meleset dari "
              f"parameter terukur", file=sys.stderr)
        return 2
    dry = os.environ.get("DRY_RUN") == "1"
    once = os.environ.get("ONCE") == "1"
    poll = max(15, int(os.environ.get("POLL_SEC", "30")))
    state_path = Path(os.environ.get(
        "STATE_FILE",
        str(Path.home() / "workspace/goals/menang-bounty-make-fun"
            "/hidden_files/predicted-stocks-bot-state-v4.json")))
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = load_state(state_path)
    api = Predicted(api_key, dry)
    print(f"Walta Levered Ladder v4 mulai commit8={commit8} dry={dry} "
          f"notional={sum(BASKET.values()):.0%} basket={BASKET}",
          flush=True)
    while True:
        try:
            state = cycle(api, commit8, state, datetime.now(ET))
            save_state(state_path, state)
        except Exception as exc:  # noqa: BLE001
            print(f"siklus gagal: {exc}", file=sys.stderr, flush=True)
        if once:
            return 0
        # Jitter poll ±10% supaya siklus tidak selalu jatuh di detik
        # yang sama dengan klien lain di predicted.gg.
        time.sleep(poll * random.uniform(0.9, 1.1))


if __name__ == "__main__":
    raise SystemExit(main())
