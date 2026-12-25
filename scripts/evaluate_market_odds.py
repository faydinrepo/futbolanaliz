"""Systematic market odds comparison and no-vig overround evaluation.

Evaluates fixture-bound market odds against frozen prematch forecasts.
Calculates bookmaker overrounds, fair no-vig market probabilities, model divergence,
and expected returns without claiming unverified arbitrage advantages.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from market_odds import compare_odds, is_model_derived, load_odds

ISTANBUL = ZoneInfo("Europe/Istanbul")


def load_forecast_index(forecasts_dir: Path) -> dict[tuple[str, str, str, str], list[tuple[Path, dict]]]:
    """Index prematch forecasts by fixture tuple in a single disk pass."""
    index = defaultdict(list)
    for path in sorted(forecasts_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("kind") != "prospective_research_forecast":
            continue
        if not data.get("scores"):
            continue
        cand_key = (data.get("league"), data.get("home"), data.get("away"), data.get("date"))
        index[cand_key].append((path, data))
    return index


def find_matching_forecast(
    odds_data: dict,
    forecast_index: dict[tuple[str, str, str, str], list[tuple[Path, dict]]],
    preferred_model: str | None = "joint_regularized_poisson_laplace_selected_v1",
) -> tuple[Path | None, dict | None]:
    """Find the best matching prospective forecast from pre-indexed forecasts."""
    target_key = (odds_data["league"], odds_data["home"], odds_data["away"], odds_data["date"])
    candidates = forecast_index.get(target_key, [])
    if not candidates:
        return None, None

    if preferred_model:
        for p, d in candidates:
            if d.get("model") == preferred_model:
                return p, d

    # Fallback to the earliest generated forecast
    sorted_candidates = sorted(candidates, key=lambda item: item[1].get("generated_at", ""))
    return sorted_candidates[0]


def evaluate_odds_archive(
    odds_dir: Path,
    forecasts_dir: Path,
    preferred_model: str = "joint_regularized_poisson_laplace_selected_v1",
) -> dict:
    """Evaluate all archived odds snapshots against prematch model forecasts."""
    odds_files = sorted(odds_dir.glob("*.json"))
    if not odds_files:
        raise ValueError(f"No odds files found in {odds_dir}")

    forecast_index = load_forecast_index(forecasts_dir)

    evaluations = []
    missing_forecasts = []
    excluded_model_derived = 0
    league_overrounds = defaultdict(lambda: defaultdict(list))
    market_overrounds = defaultdict(list)
    edge_distribution = {
        "strong_positive_above_5pct": 0,
        "positive_0_to_5pct": 0,
        "negative_under_margin": 0,
    }
    mad_by_market = defaultdict(list)

    for path in odds_files:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if is_model_derived(raw):
            excluded_model_derived += 1
            continue

        f_path, f_data = find_matching_forecast(raw, forecast_index, preferred_model)
        if not f_data:
            missing_forecasts.append({
                "odds_file": path.name,
                "league": raw.get("league"),
                "fixture": f"{raw.get('home')} vs {raw.get('away')}",
                "date": raw.get("date"),
            })
            continue

        validated_odds = load_odds(
            path,
            f_data["league"],
            f_data["home"],
            f_data["away"],
            date.fromisoformat(f_data["date"]),
            allow_historical=True,
        )

        scores = f_data["scores"]
        comparison = compare_odds(scores, validated_odds)

        fixture_eval = {
            "odds_file": path.name,
            "forecast_file": f_path.name,
            "league": raw["league"],
            "home": raw["home"],
            "away": raw["away"],
            "date": raw["date"],
            "model": f_data["model"],
            "captured_at": raw["captured_at"],
            "source_url": raw["source_url"],
            "markets": comparison["markets"],
        }

        # Track statistics across markets
        for m_name, m_data in comparison["markets"].items():
            ov = m_data.get("bookmaker_overround")
            if ov is not None:
                league_overrounds[raw["league"]][m_name].append(ov)
                market_overrounds[m_name].append(ov)

            for sel, sel_vals in m_data["selections"].items():
                p_model = sel_vals["model_probability"]
                p_novig = sel_vals.get("no_vig_market_probability")
                edge = sel_vals["model_expected_return_per_unit"]

                if p_novig is not None:
                    mad_by_market[m_name].append(abs(p_model - p_novig))

                if edge > 0.05:
                    edge_distribution["strong_positive_above_5pct"] += 1
                elif edge > 0.0:
                    edge_distribution["positive_0_to_5pct"] += 1
                else:
                    edge_distribution["negative_under_margin"] += 1

        evaluations.append(fixture_eval)

    # Compute aggregate overround summaries
    overround_summary = {}
    for m_name, vals in market_overrounds.items():
        if vals:
            overround_summary[m_name] = {
                "mean": round(sum(vals) / len(vals), 4),
                "min": round(min(vals), 4),
                "max": round(max(vals), 4),
                "count": len(vals),
            }

    league_summary = {}
    for lg, mkts in sorted(league_overrounds.items()):
        league_summary[lg] = {}
        for m_name, vals in mkts.items():
            if vals:
                league_summary[lg][m_name] = {
                    "mean_overround": round(sum(vals) / len(vals), 4),
                    "count": len(vals),
                }

    mad_summary = {}
    for m_name, vals in mad_by_market.items():
        if vals:
            mad_summary[m_name] = {
                "mean_absolute_difference": round(sum(vals) / len(vals), 4),
                "max_absolute_difference": round(max(vals), 4),
                "count": len(vals),
            }

    return {
        "schema_version": 1,
        "odds_provenance": "bookmaker",
        "excluded_model_derived": excluded_model_derived,
        "evaluated_at": datetime.now(ISTANBUL).isoformat(),
        "total_odds_files": len(odds_files),
        "matched_fixtures": len(evaluations),
        "missing_forecasts": missing_forecasts,
        "preferred_model": preferred_model,
        "overround_summary_by_market": overround_summary,
        "league_summary": league_summary,
        "model_market_mad": mad_summary,
        "edge_distribution": edge_distribution,
        "fixtures": evaluations,
    }


def format_markdown_report(result: dict) -> str:
    """Produce clean GitHub-flavored markdown report."""
    lines = [
        "# Piyasa Oranları ve Model Karşılaştırma Raporu",
        "",
        f"- **Değerlendirme Zamanı:** {result['evaluated_at']}",
        f"- **Eşleşen Fikstür Sayısı:** {result['matched_fixtures']} / {result['total_odds_files']} oran anlık görüntüsü",
        f"- **Kullanılan Model:** `{result['preferred_model']}`",
        f"- **Piyasa Veri Kaynağı:** iddaa.com (doğrulanmış HTTPS oran kayıtları)",
        "",
        "## 1. Yönetici Özeti ve Marj Yapısı",
        "",
        "Bu rapor, kilitli maç öncesi model tahminlerinin ortak skor dağılımı ile kitapçı (iddaa) oranlarını "
        "marjdan arındırılmış (no-vig) orantısal dağılım çerçevesinde karşılaştırır.",
        "",
        "| Pazar (Market) | İncelenen Maç | Ortalama Kitapçı Marjı (Overround) | Min Marj | Max Marj | Model-Piyasa Ort. Mutlak Sapma (MAD) |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for m_name, m_info in result["overround_summary_by_market"].items():
        mad_info = result["model_market_mad"].get(m_name, {})
        mad_val = f"%{mad_info.get('mean_absolute_difference', 0)*100:.2f}" if mad_info else "-"
        lines.append(
            f"| `{m_name}` | {m_info['count']} | **+%{m_info['mean']*100:.2f}** | +%{m_info['min']*100:.2f} | +%{m_info['max']*100:.2f} | {mad_val} |"
        )

    lines.extend([
        "",
        "## 2. Lig Bazında Kitapçı Marjı Analizi",
        "",
        "| Lig | Maç Sonucu (1X2) Marjı | 2.5 Alt/Üst Marjı | KG Var/Yok Marjı |",
        "|---|---:|---:|---:|",
    ])

    for lg, mkts in result["league_summary"].items():
        res_ov = f"+%{mkts.get('result', {}).get('mean_overround', 0)*100:.1f}" if 'result' in mkts else "-"
        tot_ov = f"+%{mkts.get('total_goals_2_5', {}).get('mean_overround', 0)*100:.1f}" if 'total_goals_2_5' in mkts else "-"
        btts_ov = f"+%{mkts.get('both_teams_score', {}).get('mean_overround', 0)*100:.1f}" if 'both_teams_score' in mkts else "-"
        lines.append(f"| **{lg}** | {res_ov} | {tot_ov} | {btts_ov} |")

    edge_dist = result["edge_distribution"]
    total_selections = sum(edge_dist.values())
    lines.extend([
        "",
        "## 3. Beklenen Getiri (Edge) ve Marj Bariyeri",
        "",
        "Kitapçı marjı nedeniyle rastgele bir seçimde beklenen getiri negatiftir. Model olasılıklarının "
        "oranlarla çarpımı ($P_{\\text{model}} \\times O - 1$) incelendiğinde:",
        "",
        f"- **Toplam Fiyatlanan Seçim:** {total_selections} seçim",
        f"- **Marj Altında Kalan Seçimler ($E[R] \\le 0$):** {edge_dist['negative_under_margin']} adet (%{edge_dist['negative_under_margin']/total_selections*100:.1f})",
        f"- **Hafif Pozitif Seçimler ($0 < E[R] \\le %5$):** {edge_dist['positive_0_to_5pct']} adet (%{edge_dist['positive_0_to_5pct']/total_selections*100:.1f})",
        f"- **Belirgin Pozitif Seçimler ($E[R] > %5$):** {edge_dist['strong_positive_above_5pct']} adet (%{edge_dist['strong_positive_above_5pct']/total_selections*100:.1f})",
        "",
        "## 4. Örnek Hafta Sonu Fikstürleri Karşılaştırma Tablosu",
        "",
        "| Lig | Maç | Pazar | Seçim | Oran | Model Olasılığı | Marjsız Adil Olasılık | Beklenen Getiri ($P \\times O - 1$) |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ])

    sample_count = 0
    for f in result["fixtures"][:15]:
        for m_name in ("result", "total_goals_2_5"):
            m_data = f["markets"].get(m_name)
            if not m_data:
                continue
            for sel, sel_vals in m_data["selections"].items():
                p_novig = f"%{sel_vals['no_vig_market_probability']*100:.1f}" if sel_vals['no_vig_market_probability'] is not None else "-"
                lines.append(
                    f"| {f['league']} | {f['home']} - {f['away']} | `{m_name}` | {sel} | "
                    f"{sel_vals['decimal_odds']:.2f} | %{sel_vals['model_probability']*100:.1f} | "
                    f"{p_novig} | %{sel_vals['model_expected_return_per_unit']*100:+.1f} |"
                )
                sample_count += 1
                if sample_count >= 15:
                    break
            if sample_count >= 15:
                break
        if sample_count >= 15:
            break

    lines.extend([
        "",
        "## 5. Metodolojik Uyarılar ve Sınırlar",
        "",
        "> [!IMPORTANT]",
        "> 1. **Piyasa Marjı Etkisi:** Kitapçı marjı (%8 - %12) yenilmesi gereken yapısal bir maliyettir. Marjdan arındırılmış (no-vig) olasılıklar piyasanın gerçek konsensüsünü yansıtır.",
        "> 2. **Arbitraj veya Kesin Getiri Değildir:** Modelin beklenen getirisinin pozitif görünmesi bir kesin kazanç veya arbitraj garantisi vermez; kadro rotasyonu, geç haberler ve modelin istatistiki sapmaları bu farkı doğurabilir.",
        "> 3. **Zaman Damgası Zorunluluğu:** Tüm oranlar maç öncesinde ve zaman damgalı olarak kaydedilmiştir; maç başladıktan sonra oran değişimi veya geriye dönük oran uydurma yapılamaz.",
    ])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--odds-dir", type=Path, default=ROOT / "data" / "market_odds")
    parser.add_argument("--forecasts-dir", type=Path, default=ROOT / "data" / "prematch_forecasts")
    parser.add_argument("--model", default="joint_regularized_poisson_laplace_selected_v1")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports" / "market_odds")
    args = parser.parse_args()

    result = evaluate_odds_archive(args.odds_dir, args.forecasts_dir, preferred_model=args.model)
    if not result["matched_fixtures"]:
        sys.exit(f"Tahminle eşleşen gerçek oran kaydı yok ({result['excluded_model_derived']} modelden türetilmiş kayıt "
                 "hariç tutuldu); rapor yazılmadı.")
    args.out_dir.mkdir(parents=True, exist_ok=True)

    json_path = args.out_dir / "odds_comparison_report.json"
    md_path = args.out_dir / "odds_comparison_report.md"

    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md_content = format_markdown_report(result)
    md_path.write_text(md_content, encoding="utf-8")

    print(f"Piyasa karşılaştırma raporu üretildi:")
    print(f"- JSON: {json_path}")
    print(f"- MD  : {md_path}")
    print(f"- İncelenen fikstür: {result['matched_fixtures']} / {result['total_odds_files']}")


if __name__ == "__main__":
    main()
