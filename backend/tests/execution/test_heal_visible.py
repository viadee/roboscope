"""A selector that is ambiguous only because of hidden elements is healed to its
visible match, and recorded XPath steps find their alternatives."""

import json

from RoboScopeHeal.candidate_finder import find_heal_candidates, transpose_selector


def _counts(**_):
    counts = {
        'text="Leistungen"': 3,
        'text="Leistungen" >> visible=true': 1,
        'xpath=//button[normalize-space()="Leistungen"]': 2,
        'xpath=//button[normalize-space()="Leistungen"] >> visible=true': 1,
    }
    return lambda selector: counts.get(selector, 0)


def _sidecar(tmp_path):
    path = tmp_path / "a.rbs.json"
    candidates = [
        {"strategy": "text", "value": 'text="Leistungen"', "quality_score": 70},
        {
            "strategy": "xpath",
            "value": '//button[normalize-space()="Leistungen"]',
            "quality_score": 65,
        },
    ]
    path.write_text(json.dumps({"commands": [{"selector_candidates": candidates}]}), "utf-8")
    return path


def test_ambiguous_selector_is_narrowed_to_the_visible_match(tmp_path):
    found = find_heal_candidates(
        'text="Leistungen"', sidecar_path=_sidecar(tmp_path), verify=_counts()
    )
    assert [(c.value, c.source) for c in found] == [
        ('text="Leistungen" >> visible=true', "visible"),
        ('xpath=//button[normalize-space()="Leistungen"] >> visible=true', "sidecar"),
    ]
    assert found[0].confidence > found[1].confidence


def test_a_selector_that_matches_nothing_or_one_is_not_offered_again():
    assert find_heal_candidates("#gone", verify=lambda s: 0) == []
    assert "#one" not in [c.value for c in find_heal_candidates("#one", verify=lambda s: 1)]


def test_recorded_xpath_step_finds_its_alternatives(tmp_path):
    for written in (
        'xpath=//button[normalize-space()="Leistungen"]',
        'xpath=//button[normalize-space()="Leistungen"] >> visible=true',
    ):
        found = find_heal_candidates(written, sidecar_path=_sidecar(tmp_path))
        assert 'text="Leistungen"' in [c.value for c in found]


def test_exact_text_is_transposed_without_its_quotes():
    values = [c.value for c in transpose_selector('text="Los"')]
    assert 'role=button[name="Los"]' in values
    assert not any('""' in v for v in values)
