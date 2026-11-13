"""Test Football-Data.co.uk accessibility and check PSCH/PSCD/PSCA column coverage across seasons."""

import csv
import io
import urllib.request

SEASONS = ["2122", "2223", "2324", "2425", "2526"]
LEAGUES = ["E0", "SP1", "D1", "I1", "F1"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

print("="*75)
print("FOOTBALL-DATA.CO.UK PINNACLE CLOSING (PSCH/PSCD/PSCA) KAPSAM KONTROLÜ")
print("="*75)

for league in LEAGUES:
    print(f"\n--- Lig: {league} ---")
    for season in SEASONS:
        url = f"https://www.football-data.co.uk/mmz4281/{season}/{league}.csv"
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                content = resp.read().decode("utf-8", errors="ignore")
                reader = csv.reader(io.StringIO(content))
                rows = [r for r in reader if r and any(cell.strip() for cell in r)]
                if not rows:
                    print(f"  {season}: Boş dosya")
                    continue
                    
                header = [c.strip().upper() for c in rows[0]]
                total_matches = len(rows) - 1
                
                # Check for Pinnacle Closing
                has_psch = "PSCH" in header
                has_pscd = "PSCD" in header
                has_psca = "PSCA" in header
                
                filled_count = 0
                if has_psch and has_pscd and has_psca:
                    idx_h = header.index("PSCH")
                    idx_d = header.index("PSCD")
                    idx_a = header.index("PSCA")
                    for r in rows[1:]:
                        if len(r) > max(idx_h, idx_d, idx_a):
                            if r[idx_h].strip() and r[idx_d].strip() and r[idx_a].strip():
                                try:
                                    if float(r[idx_h]) > 1.0 and float(r[idx_d]) > 1.0 and float(r[idx_a]) > 1.0:
                                        filled_count += 1
                                except ValueError:
                                    pass
                                    
                pct = (filled_count / total_matches * 100) if total_matches > 0 else 0.0
                print(f"  {season}: Toplam Maç: {total_matches:3d} | PSCH Dolu: {filled_count:3d} (%{pct:5.1f}) | Header Var: {has_psch}")
                
        except Exception as e:
            print(f"  {season}: İndirme Hatası ({e})")

