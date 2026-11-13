"""Register Windows Scheduled Tasks with WakeToRun and StartWhenAvailable.

Schedules exact snapshot runs for all UEFA Nations League match days:
- 13 Nov (Friday): 19:45 (T-3h), 22:15 (Closing T-30m)
- 14 Nov (Saturday): 17:00 (T-3h Norway), 19:30 (Closing Norway), 19:45 (T-3h Portugal), 22:15 (Closing Portugal)
- 15 Nov (Sunday): 14:00 (T-3h early), 16:30 (Closing early), 19:45 (T-3h France/Belgium), 22:15 (Closing France/Belgium)
- 16 Nov (Monday): 19:45 (T-3h Germany), 22:15 (Closing Germany)
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "track_national_snapshots.py"

TASKS = [
    # Cuma 13 Kasım
    ("NationalOdds_2026-11-13_19h45", "13/11/2026", "19:45", "2026-11-13_19h45"),
    ("NationalOdds_2026-11-13_22h15", "13/11/2026", "22:15", "2026-11-13_22h15"),
    ("NationalOdds_2026-11-13_22h40", "13/11/2026", "22:40", "2026-11-13_22h40"),

    # Cumartesi 14 Kasım (Norveç-Galler 20:00, Portekiz-Danimarka 22:45)
    ("NationalOdds_2026-11-14_17h00", "14/11/2026", "17:00", "2026-11-14_17h00"),
    ("NationalOdds_2026-11-14_19h30", "14/11/2026", "19:30", "2026-11-14_19h30"),
    ("NationalOdds_2026-11-14_19h45", "14/11/2026", "19:45", "2026-11-14_19h45"),
    ("NationalOdds_2026-11-14_22h15", "14/11/2026", "22:15", "2026-11-14_22h15"),
    ("NationalOdds_2026-11-14_22h40", "14/11/2026", "22:40", "2026-11-14_22h40"),

    # Pazar 15 Kasım (Erken maçlar 17:00, Akşam maçları 22:45 Fransa-Türkiye, Belçika-İtalya)
    ("NationalOdds_2026-11-15_14h00", "15/11/2026", "14:00", "2026-11-15_14h00"),
    ("NationalOdds_2026-11-15_16h30", "15/11/2026", "16:30", "2026-11-15_16h30"),
    ("NationalOdds_2026-11-15_19h45", "15/11/2026", "19:45", "2026-11-15_19h45"),
    ("NationalOdds_2026-11-15_22h15", "15/11/2026", "22:15", "2026-11-15_22h15"),
    ("NationalOdds_2026-11-15_22h40", "15/11/2026", "22:40", "2026-11-15_22h40"),

    # Pazartesi 16 Kasım (Almanya-Hollanda vb 22:45)
    ("NationalOdds_2026-11-16_19h45", "16/11/2026", "19:45", "2026-11-16_19h45"),
    ("NationalOdds_2026-11-16_22h15", "16/11/2026", "22:15", "2026-11-16_22h15"),
    ("NationalOdds_2026-11-16_22h40", "16/11/2026", "22:40", "2026-11-16_22h40"),
]

# Delete old obsolete task names
for old in ["NationalOdds_T3h_Tonight", "NationalOdds_Closing_Tonight", "NationalOdds_T24h_Sunday", "NationalOdds_T3h_Sunday", "NationalOdds_Closing_Sunday"]:
    subprocess.run(["schtasks", "/delete", "/tn", old, "/f"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

registered_count = 0
for name, date_str, time_str, bucket in TASKS:
    # Build PowerShell command to set WakeToRun and StartWhenAvailable
    ps_cmd = f"""
    $action = New-ScheduledTaskAction -Execute '{sys.executable}' -Argument '\"{str(SCRIPT_PATH)}\" \"{bucket}\"' -WorkingDirectory '{str(ROOT)}'
    $dt = [datetime]::ParseExact('{date_str} {time_str}', 'dd/MM/yyyy HH:mm', $null)
    $trigger = New-ScheduledTaskTrigger -Once -At $dt
    $settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName '{name}' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    """
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
    if res.returncode == 0:
        registered_count += 1
    else:
        print(f"Error registering {name}: {res.stderr.strip()}")

print(f"Başarıyla kaydedilen Scheduled Task sayısı: {registered_count} / {len(TASKS)}")

