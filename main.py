"""Entrypoint sandbox make.fun v4: salin PREDICTED.json ke /output.

Grader menjalankan file ini offline dua kali dan membandingkan byte
/output/PREDICTED.json, jadi keluarannya harus deterministik persis
isi PREDICTED.json di repo. Bot live ada di bot.py dan berjalan di
mesin sendiri melawan api.predicted.gg; file ini tidak trading,
tidak jaringan, tidak memuat secret.

Tulis LANGSUNG ke target lalu chmod 644 eksplisit — pola
tempfile+os.replace menghasilkan mode 0600 yang tidak bisa dibaca
grader (uid lain) dan membuat submission ditolak.
"""

import os
import sys
from pathlib import Path


def main() -> int:
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    source = bot_dir / "PREDICTED.json"
    if not source.is_file():
        source = Path(__file__).resolve().parent / "PREDICTED.json"
    if not source.is_file():
        print(f"PREDICTED.json tidak ditemukan di {bot_dir}",
              file=sys.stderr)
        return 1
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "PREDICTED.json"
    with open(target, "wb") as fh:
        fh.write(source.read_bytes())
    os.chmod(target, 0o644)
    print(f"PREDICTED.json tersalin ({target.stat().st_size} byte, "
          f"mode {oct(target.stat().st_mode & 0o777)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
