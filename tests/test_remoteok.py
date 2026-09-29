import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive.remoteok import _repair  # noqa: E402


@pytest.mark.parametrize("sent, expected", [
    # What remoteok's API sent (text UTF-8-encoded twice) → what the ad says
    ("MecÃ¡nico Automotriz DiagnÃ³stico", "Mecánico Automotriz Diagnóstico"),
    ("A Stone Ã© uma empresa de tecnologia e serviÃ§os", "A Stone é uma empresa de tecnologia e serviços"),
    ("Donâ\x80\x99t see your role", "Don’t see your role"),
    ("Cloud Lead â\x80\x94 Logistics", "Cloud Lead — Logistics"),
    ("MecÃ\x83Â¡nico", "Mecánico"),     # encoded three times
    ("å\x8c\x96æ\x8c", "化æ\x8c"),     # the API cut the title mid-character: the rest stays as sent
])
def test_repair_double_encoded(sent, expected):
    assert _repair(sent) == expected


@pytest.mark.parametrize("text", ["Normal café, 5°C, ¿qué?, Ñandú", "©2026 Acme®", "a nossa RAZÃO.", "", None])
def test_repair_leaves_correct_text_alone(text):
    assert _repair(text) == text
