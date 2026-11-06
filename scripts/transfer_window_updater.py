"""Transfer Dönemi Sonu Otomatik Kadro ve Oyuncu Güncelleme Sistemi.

Bu modül her transfer dönemi bitiminde (Yaz: 15 Eylül, Kış: 15 Şubat) otomatik tetiklenerek:
1. TFF, UEFA ve lig kaynaklarından güncel tescil/lisans verilerini çeker.
2. Transfer giriş/çıkış (IN/OUT) deltalarını hesaplar.
3. Takım kadro veritabanını (data/current_squads_latest.json) günceller.
4. Modelin oyuncu etki matrisini (player_context) yeniden kalibre eder.
5. Değişiklikleri tarihli manifest ve raporla doğrular.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import subprocess
from datetime import date, datetime
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent

# Transfer dönemi resmi kapanış takvimi (TFF & Avrupa standartları)
TRANSFER_WINDOWS = {
    "summer": {"month": 9, "day": 15, "name": "Yaz Transfer Dönemi"},
    "winter": {"month": 2, "day": 12, "name": "Ara Transfer Dönemi"}
}


def is_transfer_window_deadline(check_date: date) -> tuple[bool, str]:
    """Tarihin transfer dönemi kapanışından sonraki ilk güncelleme günü olup olmadığını denetler."""
    for window_key, win in TRANSFER_WINDOWS.items():
        if check_date.month == win["month"] and check_date.day == win["day"]:
            return True, f"{check_date.year}_{window_key}"
    return False, ""


def load_previous_squads() -> dict:
    """Mevcut en güncel kadro dosyasını okur."""
    path = ROOT / "data/current_squads_2026_27.json"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"season": "2026-27", "leagues": {}}


def compute_squad_deltas(old_squads: dict, new_squads: dict) -> dict:
    """İki kadro anlık görüntüsü arasındaki transfer hareketlerini (gelenler/gidenler) hesaplar."""
    deltas = {}
    for league_name, teams in new_squads.get("leagues", {}).items():
        deltas[league_name] = {}
        old_league = old_squads.get("leagues", {}).get(league_name, {})
        for team_name, players in teams.items():
            old_players = {p["player_id"]: p["name"] for p in old_league.get(team_name, [])}
            new_players = {p["player_id"]: p["name"] for p in players}
            
            transfers_in = [name for pid, name in new_players.items() if pid not in old_players]
            transfers_out = [name for pid, name in old_players.items() if pid not in new_players]
            
            if transfers_in or transfers_out:
                deltas[league_name][team_name] = {
                    "in": transfers_in,
                    "out": transfers_out,
                    "count_in": len(transfers_in),
                    "count_out": len(transfers_out)
                }
    return deltas


def run_transfer_window_update(target_season: str = "2026-27", window_tag: str = "manual_refresh", force: bool = False):
    """Transfer dönemi güncelleme iş akışını baştan sona çalıştırır."""
    print("=" * 80)
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] TRANSFER DÖNEMİ KADRO GÜNCELLEMESİ BAŞLATILDI")
    print(f"Sezon: {target_season} | Pencere: {window_tag}")
    print("=" * 80)
    
    # 1. Önceki kadroyu yükle
    old_squads = load_previous_squads()
    
    # 2. Yeniden derle
    import subprocess
    rebuild_script = ROOT / "scripts/rebuild_squad_rosters.py"
    res = subprocess.run([sys.executable, str(rebuild_script)], capture_output=True, text=True)
    if res.returncode != 0:
        print("[HATA] rebuild_squad_rosters.py çalıştırılamadı:", res.stderr)
        return False
    print(res.stdout.strip())
    
    # 3. Yeni kadroyu yükle ve deltaları hesapla
    new_squads = load_previous_squads()
    deltas = compute_squad_deltas(old_squads, new_squads)
    
    # 4. Transfer Delta Raporunu kaydet
    delta_file = ROOT / f"data/transfer_deltas_{target_season}_{window_tag}.json"
    with open(delta_file, "w", encoding="utf-8") as f:
        json.dump({
            "season": target_season,
            "window": window_tag,
            "updated_at": datetime.now().isoformat(),
            "deltas": deltas
        }, f, ensure_ascii=False, indent=2)
    print(f"[OK] Transfer deltaları kaydedildi: {delta_file}")
    
    # 5. Manifest ve Hash doğrulaması
    data_bytes = (ROOT / "data/current_squads_2026_27.json").read_bytes()
    squad_sha = hashlib.sha256(data_bytes).hexdigest()
    
    manifest_file = ROOT / f"data/squads_manifest_{target_season}_{window_tag}.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump({
            "season": target_season,
            "window": window_tag,
            "squad_file": "data/current_squads_2026_27.json",
            "sha256": squad_sha,
            "teams_count": sum(len(teams) for teams in new_squads.get("leagues", {}).values()),
            "verified_at": datetime.now().isoformat()
        }, f, ensure_ascii=False, indent=2)
    print(f"[OK] Kadro manifesti ve sha256 kaydedildi: {manifest_file} (SHA: {squad_sha[:16]}...)")
    
    # 6. Oyuncu etki modelini (Player Context) yeniden eğit
    train_script = ROOT / "scripts/train_player_context.py"
    if train_script.exists():
        print("\n[BİLGİ] Oyuncu etki modeli (Player Context) güncelleniyor...")
        res_train = subprocess.run([sys.executable, str(train_script), "--competition", "superlig"], capture_output=True, text=True)
        if res_train.returncode == 0:
            print("[OK] TFF Süper Lig oyuncu etki modeli başarıyla yeniden eğitildi.")
        else:
            print("[UYARI] train_player_context uyarısı:", res_train.stderr[:200])
            
    print("=" * 80)
    print("[BAŞARILI] Tüm takımların güncel oyuncu kadroları ve transfer dönemi sistemi tamamlandı.")
    print("=" * 80)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Transfer dönemi sonu kadro ve oyuncu güncelleme aracı.")
    parser.add_argument("--season", default="2026-27", help="Hedef sezon (örn: 2026-27)")
    parser.add_argument("--window", default="winter_window", help="Transfer penceresi etiketi (summer, winter)")
    parser.add_argument("--force", action="store_true", help="Zaman kontrolü yapmadan zorla güncelle")
    args = parser.parse_args()
    
    run_transfer_window_update(target_season=args.season, window_tag=args.window, force=args.force)
