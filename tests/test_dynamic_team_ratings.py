"""Unit tests for dynamic team strength ratings and cross-league variance policies."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dynamic_team_ratings import (
    TeamDatasetRepository,
    get_team_dynamic_profile,
    resolve_dynamic_fixture_rates,
    teams_match,
    validate_cross_league_market,
)


class DynamicTeamRatingsTest(unittest.TestCase):
    def test_team_profile_current_season_active(self):
        # Como 1907 and RC Lens are in data/current/matches.csv
        como_prof = get_team_dynamic_profile("Como 1907")
        self.assertTrue(como_prof["is_empirically_grounded"])
        self.assertGreaterEqual(como_prof["sample_sizes"]["current_season"], 4)
        self.assertGreater(como_prof["venue"]["away_attack"], 1.0)

        lens_prof = get_team_dynamic_profile("Racing Club de Lens")
        self.assertTrue(lens_prof["is_empirically_grounded"])
        self.assertGreaterEqual(lens_prof["sample_sizes"]["current_season"], 4)
        self.assertGreater(lens_prof["venue"]["home_defense"], 1.0)

    def test_lens_como_cross_league_under_veto(self):
        # The exact fixture where the hardcoded fallback caused catastrophic failure (pinned to Nov 8, 2026 snapshot)
        cutoff = date(2026, 11, 8)
        rates = resolve_dynamic_fixture_rates("RC Lens", "Como 1907", "Champions League", match_date=cutoff)
        self.assertIn("current_season_dynamic_empirical", rates["basis"])
        self.assertGreater(rates["total_expected_goals"], 3.0)
        self.assertTrue(rates["under_veto"]["under_2_5_vetoed"])
        self.assertTrue(rates["under_veto"]["under_3_5_vetoed"])

        # Market validation must strictly veto Under 3.5
        eligible, reason = validate_cross_league_market("RC Lens", "Como 1907", "Champions League", "total_goals_3_5", "under", match_date=cutoff)
        self.assertFalse(eligible)
        self.assertIn("VETO", reason)

    def test_uefa_competition_empirical_grounding(self):
        # Slavia Prag has 42 UEFA matches
        slavia = get_team_dynamic_profile("Slavia Prag")
        self.assertTrue(slavia["is_empirically_grounded"])
        self.assertGreaterEqual(slavia["sample_sizes"]["uefa_competitions"], 30)

        rates = resolve_dynamic_fixture_rates("Slavia Prag", "Arsenal", "Champions League")
        self.assertEqual(rates["basis"], "uefa_historical_dynamic_empirical")
        self.assertGreater(rates["sample_size"], 40)

    def test_unknown_team_prior_and_veto(self):
        rates = resolve_dynamic_fixture_rates("Fictional FC", "Nonexistent United", "Champions League")
        self.assertFalse(rates["is_empirically_grounded"])
        self.assertTrue(rates["under_veto"]["under_2_5_vetoed"])

        eligible, reason = validate_cross_league_market("Fictional FC", "Nonexistent United", "Champions League", "total_goals_2_5", "under")
        self.assertFalse(eligible)
        self.assertIn("VETO", reason)

    def test_token_matching_distinctiveness(self):
        # Must not match rival/generic clubs
        self.assertFalse(teams_match("Manchester City FC", "Manchester United FC"))
        self.assertFalse(teams_match("Manchester City FC", "Hull City AFC"))
        self.assertFalse(teams_match("Manchester City FC", "Coventry City FC"))
        self.assertFalse(teams_match("Real Madrid CF", "Real Betis Balompié"))
        self.assertFalse(teams_match("Real Madrid CF", "Real Sociedad"))
        self.assertFalse(teams_match("Real Madrid CF", "Rayo Vallecano de Madrid"))
        self.assertFalse(teams_match("Real Madrid CF", "Club Atlético de Madrid"))

        # Must match official sponsor/corporate names
        self.assertTrue(teams_match("Galatasaray", "GALATASARAY A.Ş."))
        self.assertTrue(teams_match("Fenerbahçe", "FENERBAHÇE A.Ş."))
        self.assertTrue(teams_match("Amed SK", "AMED SPORTİF FAALİYETLER"))
        self.assertTrue(teams_match("Kasımpaşa", "KASIMPAŞA A.Ş."))
        self.assertTrue(teams_match("Başakşehir", "İSTANBUL BAŞAKŞEHİR FK"))

    def test_man_city_and_real_madrid_sample_cleanliness(self):
        repo = TeamDatasetRepository.get_instance()
        mc_cur = repo.filter_team_matches("Manchester City FC", repo.cur_df)
        # Should be exactly the current season match count for City (~9), definitely NOT 119
        self.assertGreaterEqual(len(mc_cur), 7)
        self.assertLessEqual(len(mc_cur), 15)

        rm_cur = repo.filter_team_matches("Real Madrid CF", repo.cur_df)
        # Should be exactly the current season match count for Real (~10), definitely NOT 52
        self.assertGreaterEqual(len(rm_cur), 8)
        self.assertLessEqual(len(rm_cur), 15)

    def test_turkish_teams_empirical_coverage(self):
        gs_prof = get_team_dynamic_profile("Galatasaray")
        self.assertTrue(gs_prof["is_empirically_grounded"])
        self.assertGreater(gs_prof["sample_sizes"]["total_observed"], 50)

        amed_prof = get_team_dynamic_profile("Amed SK")
        self.assertTrue(amed_prof["is_empirically_grounded"])
        self.assertGreater(amed_prof["sample_sizes"]["total_observed"], 50)

    def test_stuttgart_bremen_deflation_and_elite_preservation(self):
        # Fix 2 verification (pinned to Nov 8, 2026 snapshot so future matches do not drift fixture expectations)
        cutoff = date(2026, 11, 8)
        st_br = resolve_dynamic_fixture_rates("VfB Stuttgart", "SV Werder Bremen", "Bundesliga", match_date=cutoff)
        self.assertLessEqual(st_br["total_expected_goals"], 2.90)
        self.assertGreaterEqual(st_br["total_expected_goals"], 2.60)

        # High-scoring elite teams must not be excessively crushed
        mc_south = resolve_dynamic_fixture_rates("Manchester City FC", "Southampton FC", "Premier League", match_date=cutoff)
        self.assertGreaterEqual(mc_south["home_expected_goals"], 1.65)
        self.assertGreaterEqual(mc_south["total_expected_goals"], 2.60)


if __name__ == "__main__":
    unittest.main()

