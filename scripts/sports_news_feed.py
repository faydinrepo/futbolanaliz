"""Automated Real-Time Sports News Ingest & Critical Intel Pipeline.

Pulls curated, free, highly reliable RSS feeds from verified sports journalism sources:
- Domestic (Turkey): TRT Haber Spor, Anadolu Ajansı (AA) Spor, Habertürk Spor
- International (Europe & Global): BBC Sport Football, The Guardian Football, Sky Sports

Extracts, tags, and classifies breaking news for:
- Manager changes (Teknik direktör ayrılıkları / yeni anlaşmalar)
- Key injuries & suspensions (Kadro dışı, sakatlık haberleri)
- Confirmed transfers & contract renewals (Transferler ve resmi sözleşmeler)
- Matchday news & tactical developments

Outputs structured data to:
- data/news/sports_news_latest.json
- reports/spor-haberleri-ozeti_{YYYY-MM-DD}.md
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ISTANBUL = ZoneInfo("Europe/Istanbul")

# Reliable, verified free RSS feeds
TRUSTED_SPORTS_FEEDS = {
    # Türkiye (Official / Reliable)
    "TRT Haber Spor": {
        "url": "https://www.trthaber.com/spor_articles.rss",
        "lang": "tr",
        "region": "turkey",
        "reliability": "official_broadcast"
    },
    "AA Spor": {
        "url": "https://www.aa.com.tr/tr/rss/default?cat=spor",
        "lang": "tr",
        "region": "turkey",
        "reliability": "state_news_agency"
    },
    "Habertürk Spor": {
        "url": "https://www.haberturk.com/rss/spor.xml",
        "lang": "tr",
        "region": "turkey",
        "reliability": "mainstream_sports"
    },
    # Uluslararası (Elite Global Football)
    "BBC Sport Football": {
        "url": "https://feeds.bbci.co.uk/sport/football/rss.xml",
        "lang": "en",
        "region": "international",
        "reliability": "gold_standard"
    },
    "The Guardian Football": {
        "url": "https://www.theguardian.com/football/rss",
        "lang": "en",
        "region": "international",
        "reliability": "quality_broadsheet"
    },
    "Sky Sports Football": {
        "url": "https://www.skysports.com/rss/12040",
        "lang": "en",
        "region": "international",
        "reliability": "breaking_sports"
    }
}

# Monitored clubs for intelligent tagging
TRACKED_CLUBS = {
    # Süper Lig
    "Galatasaray": ["galatasaray", "cimbom", "okan buruk", "muslera", "osimhen", "icardi", "uğurcan"],
    "Fenerbahçe": ["fenerbahçe", "fenerbahce", "fener", "emre belözoğlu", "mourinho", "talisca", "greenwood"],
    "Beşiktaş": ["beşiktaş", "besiktas", "kartal", "vincenzo italiano", "rafa silva", "immobile"],
    "Trabzonspor": ["trabzonspor", "trabzon", "thomas reis"],
    # European Elite
    "Real Madrid": ["real madrid", "madrid", "mourinho", "mbappé", "mbappe", "vinicius", "bellingham", "arda güler", "arda guler"],
    "Liverpool": ["liverpool", "iraola", "arne slot", "wirtz", "isak", "van dijk", "salah"],
    "Manchester City": ["manchester city", "man city", "city", "maresca", "guardiola", "haaland", "foden"],
    "Arsenal": ["arsenal", "arteta", "saka", "odegaard"],
    "Bayern München": ["bayern münchen", "bayern munchen", "bayern", "kompany", "kane", "musiala"],
    "Barcelona": ["barcelona", "barca", "flick", "yamal", "lewandowski", "raphinha"],
    "Paris Saint-Germain": ["paris saint-germain", "psg", "luis enrique", "dembele"],
    "Borussia Dortmund": ["borussia dortmund", "dortmund", "niko kovac", "kovac", "nuri şahin"],
    "Leipzig": ["leipzig", "rb leipzig", "demichelis", "nkunku"],
    "Napoli": ["napoli", "conte", "kvaratskhelia"],
    "Porto": ["porto", "vitor bruno"],
    "Como 1907": ["como", "como 1907", "fabregas", "fàbregas"],
    "RC Lens": ["lens", "rc lens", "will still"],
    "Slavia Prag": ["slavia prag", "slavia praha"],
    "Real Betis": ["real betis", "betis", "pellegrini"]
}

# Keywords for topic classification
EVENT_PATTERNS = {
    "manager_change": [
        "teknik direktör", "yollar ayrıldı", "istifa", "göreve geldi", "anlaştı", "imza attı", "kovuldu",
        "manager", "head coach", "sacked", "appointed", "hired", "departed", "contract extended"
    ],
    "injury_absence": [
        "sakat", "sakatlık", "ameliyat", "kadrodan çıkarıldı", "kadroda yok", "oynayamayacak", "tedavi",
        "injury", "injured", "ruled out", "sidelined", "surgery", "hamstring", "knee", "fitness", "knock"
    ],
    "transfer": [
        "transfer", "anlaşmaya vardı", "bonservis", "kiralık", "sözleşme yeniledi", "imzayı attı",
        "signed", "deal agreed", "fee", "transfer target", "contract extension"
    ]
}


def clean_html_text(raw_html: str) -> str:
    """Strip HTML tags and unescape entities."""
    if not raw_html:
        return ""
    clean = re.sub(r"<[^>]+>", " ", raw_html)
    clean = html.unescape(clean)
    return " ".join(clean.split())


def classify_news_item(title: str, description: str) -> tuple[list[str], list[str]]:
    """Detect mentioned clubs and classified event types."""
    full_text = f"{title.lower()} {description.lower()}"
    
    # Tag clubs
    tagged_clubs = []
    for club_name, keywords in TRACKED_CLUBS.items():
        if any(kw in full_text for kw in keywords):
            tagged_clubs.append(club_name)

    # Tag event types
    tagged_events = []
    for event_type, keywords in EVENT_PATTERNS.items():
        if any(kw in full_text for kw in keywords):
            tagged_events.append(event_type)

    return tagged_clubs, tagged_events


def fetch_single_feed(source_name: str, config: dict, timeout: int = 8) -> list[dict]:
    """Fetch and parse RSS XML feed into structured articles."""
    articles = []
    req = urllib.request.Request(
        config["url"],
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        
        root = ET.fromstring(data)
        items = root.findall(".//item")
        
        for item in items:
            title = clean_html_text(item.findtext("title", ""))
            link = (item.findtext("link", "") or "").strip()
            desc = clean_html_text(item.findtext("description", ""))
            pub_date_raw = (item.findtext("pubDate", "") or "").strip()
            
            # Parse publication timestamp
            pub_iso = None
            if pub_date_raw:
                try:
                    dt = parsedate_to_datetime(pub_date_raw)
                    pub_iso = dt.astimezone(ISTANBUL).strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    pub_iso = pub_date_raw

            clubs, events = classify_news_item(title, desc)

            articles.append({
                "source": source_name,
                "region": config["region"],
                "language": config["lang"],
                "title": title,
                "link": link,
                "description": desc,
                "published_at": pub_iso,
                "tagged_clubs": clubs,
                "event_categories": events,
                "is_critical": len(events) > 0 and len(clubs) > 0
            })
    except Exception as e:
        print(f"[UYARI] {source_name} feed çekilemedi: {e}", file=sys.stderr)
        
    return articles


def pull_all_sports_news(filter_critical: bool = False) -> list[dict]:
    """Pull news across all configured reliable domestic and international feeds."""
    all_news = []
    print(f"[{datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')}] SPOR HABERLERİ ÇEKİLİYOR ({len(TRUSTED_SPORTS_FEEDS)} Kaynak)...")

    for name, config in TRUSTED_SPORTS_FEEDS.items():
        feed_articles = fetch_single_feed(name, config)
        print(f"  -> {name}: {len(feed_articles)} haber başarıyla alındı.")
        all_news.extend(feed_articles)

    # Sort news: Critical / Breaking items first, then by published date
    all_news.sort(key=lambda x: (x["is_critical"], x.get("published_at") or ""), reverse=True)

    if filter_critical:
        all_news = [item for item in all_news if item["is_critical"]]

    return all_news


def save_news_digest(news_list: list[dict], target_date: str | None = None) -> tuple[Path, Path]:
    """Save structured JSON and a readable Markdown digest report."""
    today_str = target_date or datetime.now(ISTANBUL).strftime("%Y-%m-%d")
    
    # 1. Save JSON
    news_dir = ROOT / "data/news"
    news_dir.mkdir(parents=True, exist_ok=True)
    json_path = news_dir / "sports_news_latest.json"
    json_path.write_text(json.dumps({
        "updated_at": datetime.now(ISTANBUL).isoformat(),
        "total_news_count": len(news_list),
        "critical_news_count": sum(1 for n in news_list if n["is_critical"]),
        "sources": list(TRUSTED_SPORTS_FEEDS.keys()),
        "articles": news_list
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Save Markdown Digest Report
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / f"spor-haberleri-ozeti_{today_str}.md"
    
    critical_items = [n for n in news_list if n["is_critical"]]
    domestic_items = [n for n in news_list if n["region"] == "turkey" and not n["is_critical"]][:15]
    international_items = [n for n in news_list if n["region"] == "international" and not n["is_critical"]][:15]

    lines = [
        f"# Günlük Doğrulanmış Spor Haberleri Özeti ({today_str})",
        f"*Güncelleme Zamanı: {datetime.now(ISTANBUL).strftime('%Y-%m-%d %H:%M:%S')} (Europe/Istanbul)*  ",
        f"*Taranan Kaynaklar: TRT Haber, Anadolu Ajansı (AA), BBC Sport, The Guardian, Sky Sports, Habertürk*",
        "",
        "---",
        "",
        "## 🚨 1. Kritik Gelişmeler (Teknik Direktör, Sakatlık & Transfer Alarmları)",
        ""
    ]

    if critical_items:
        for item in critical_items[:20]:
            clubs_str = ", ".join(item["tagged_clubs"])
            events_str = ", ".join(item["event_categories"]).replace("manager_change", "Hoca Değişimi").replace("injury_absence", "Sakatlık").replace("transfer", "Transfer")
            lines.append(f"### ⚡ [{clubs_str}] {item['title']}")
            lines.append(f"- **Kategori:** `{events_str}` | **Kaynak:** {item['source']} | **Saat:** {item.get('published_at', '-')}")
            if item["description"]:
                lines.append(f"- **Özet:** {item['description']}")
            if item["link"]:
                lines.append(f"- [Habere Git]({item['link']})")
            lines.append("")
    else:
        lines.append("*Şu an için acil kırmızı bayraklı teknik direktör veya sakatlık alarmı bulunmuyor.*\n")

    lines.extend([
        "---",
        "",
        "## 🇹🇷 2. Türkiye Süper Lig & Yerel Spor Haberleri (TRT / AA / Habertürk)",
        ""
    ])
    for item in domestic_items:
        lines.append(f"- **[{item['source']}]** {item['title']} - [Detay]({item['link']})")

    lines.extend([
        "",
        "---",
        "",
        "## 🌍 3. Dünya & Avrupa Futbolu Gündemi (BBC / The Guardian / Sky Sports)",
        ""
    ])
    for item in international_items:
        lines.append(f"- **[{item['source']}]** {item['title']} - [Detay]({item['link']})")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[BAŞARILI] Güncel haber arşivi kaydedildi:\n  JSON: {json_path}\n  Rapor: {report_path}")
    return json_path, report_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--critical-only", action="store_true", help="Yalnızca teknik direktör, sakatlık ve transfer alarmlarını filtrele")
    parser.add_argument("--print-top", type=int, default=10, help="Ekrana yazdırılacak kritik haber sayısı")
    args = parser.parse_args()

    news = pull_all_sports_news(filter_critical=args.critical_only)
    json_path, report_path = save_news_digest(news)

    criticals = [n for n in news if n["is_critical"]]
    print("\n" + "=" * 90)
    print(f"ÖNE ÇIKAN EN KRİTİK {min(args.print_top, len(criticals))} FUTBOL GELİŞMESİ (HOCA / SAKATLIK / TRANSFER):")
    print("=" * 90)
    for i, c in enumerate(criticals[:args.print_top], 1):
        clubs = ", ".join(c["tagged_clubs"])
        events = ", ".join(c["event_categories"])
        print(f"{i}. [{clubs}] ({events}) - {c['source']}: {c['title']}")

    print("=" * 90)


if __name__ == "__main__":
    main()
