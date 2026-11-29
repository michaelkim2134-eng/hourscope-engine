"""Moon phase, tithi, sign changes and void-of-course."""

import random
from datetime import datetime
from zoneinfo import ZoneInfo

import swisseph as swe

from hourscope_engine.lunar import (
    ASPECT_ANGLES, moon_aspect_times, moon_state, next_moon_ingress, phase_of,
    previous_moon_ingress, tithi_of, void_of_course_window,
)
from hourscope_engine.sky import PLANET_IDS, datetime_from_jd, jd_from_datetime, longitude_of, signed_diff

ECLIPSE_NEW_MOON = swe.julday(2024, 4, 8, 18 + 21 / 60)  # verified in test_charts.py


def test_tithi_and_phase_math():
    assert tithi_of(0.5)[:2] == (1, "Shukla Pratipada")
    assert tithi_of(130)[:2] == (11, "Shukla Ekadashi")
    assert tithi_of(170)[:2] == (15, "Purnima")
    assert tithi_of(185)[:3] == (16, "Krishna Pratipada", "Krishna")
    assert tithi_of(359)[:2] == (30, "Amavasya")
    assert phase_of(10) == "New Moon" and phase_of(95) == "First Quarter"
    assert phase_of(190) == "Full Moon" and phase_of(350) == "Balsamic"


def test_tithi_around_a_real_new_moon():
    assert moon_state(ECLIPSE_NEW_MOON + 1 / 24).tithi == "Shukla Pratipada"
    assert moon_state(ECLIPSE_NEW_MOON - 1 / 24).tithi == "Amavasya"


def test_moon_ingress_lands_on_a_sign_boundary():
    rng = random.Random(3)
    for _ in range(10):
        jd = 2447892.5 + rng.random() * 14600
        t = next_moon_ingress(jd)
        lon = longitude_of("Moon", t)[0]
        assert min(lon % 30, 30 - lon % 30) < 0.001
        assert 0 < t - jd < 2.8  # the Moon spends about 2.5 days in a sign


def test_previous_ingress_matches_next_ingress():
    """Searching backwards must find the same instant as searching forwards.

    Regression: previous_moon_ingress once passed bisect_root its bounds in the
    wrong order, so it stopped after one step and could be ~30 minutes off.
    """
    rng = random.Random(7)
    for _ in range(25):
        jd = 2419403.5 + rng.random() * (2462502.5 - 2419403.5)  # 1910-2030
        prev = previous_moon_ingress(jd)
        assert 0 < jd - prev < 2.8
        assert abs(next_moon_ingress(prev - 0.1) - prev) * 86400 < 1  # within a second
        lon = longitude_of("Moon", prev)[0]
        assert min(lon % 30, 30 - lon % 30) < 0.001


def test_moon_enters_cancer_on_2026_11_26():
    """Known ingress: Moon enters Cancer at 5:51:09 AM America/New_York."""
    ny = ZoneInfo("America/New_York")
    expected = datetime(2026, 11, 26, 5, 51, 9, tzinfo=ny)
    jd = jd_from_datetime(datetime(2026, 11, 26, 12, 0, tzinfo=ny))
    prev = previous_moon_ingress(jd)
    assert int(longitude_of("Moon", prev + 1e-4)[0] // 30) == 3  # Cancer
    assert abs((datetime_from_jd(prev) - expected).total_seconds()) <= 1
    nxt = next_moon_ingress(jd_from_datetime(datetime(2026, 11, 25, 12, 0, tzinfo=ny)))
    assert abs((nxt - prev) * 86400) < 1


def test_aspect_times_are_exact():
    begin = ECLIPSE_NEW_MOON - 2
    for t, planet, angle in moon_aspect_times(begin, begin + 3):
        sep = signed_diff(longitude_of("Moon", t)[0], longitude_of(planet, t)[0])
        assert min(abs(abs(sep) - angle), 360 - abs(abs(sep) - angle)) < 1 / 3600


def test_void_of_course_has_no_aspects_inside_it():
    """Brute-force scan, independent of the search used by the engine."""
    rng = random.Random(11)
    planets = [p for p in PLANET_IDS if p != "Moon"]
    for _ in range(6):
        jd = 2447892.5 + rng.random() * 14600
        begin, start, end = void_of_course_window(jd)
        assert begin <= start <= end
        step = 10 / 1440
        t = start + 1 / 1440
        prev = None
        while t < end - 1 / 1440:
            moon = longitude_of("Moon", t)[0]
            now = {(p, a): signed_diff(abs(signed_diff(moon, longitude_of(p, t)[0])), a)
                   for p in planets for a in ASPECT_ANGLES}
            if prev:
                for k, v in now.items():
                    assert not (abs(v) < 5 and abs(prev[k]) < 5 and (v > 0) != (prev[k] > 0)), (k, t)
            prev = now
            t += step


def test_moon_state_vedic_has_nakshatra():
    s = moon_state(ECLIPSE_NEW_MOON, sidereal=True)
    assert s.nakshatra is not None
    assert moon_state(ECLIPSE_NEW_MOON).nakshatra is None
