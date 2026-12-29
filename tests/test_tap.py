"""Runs the whole tap against answers kept here, and once against the real server (-m live)."""

import json

import pytest
from singer_sdk.exceptions import FatalAPIError

from tap_skip_the_rest.tap import TapSkipTheRest

API = "https://api.test"
COST = {
    "tool": "acme", "name": "Acme", "page": "https://skiptherest.com/tools/acme?people=7", "for": "7 people",
    "costs": {
        "says": "$84 a month, or $840 for a year at once", "a_month": 84, "a_year": 1008, "currency": "usd", "plan": "Standard",
        "a_year_at_once": {"says": "$840 for a year at once", "saves_a_year": 168}, "paid": "by the month",
        "how": "Standard: 7 people at $12 a month.", "seen_at": [{"page": "https://acme.test/pricing", "words": "$12 /seat/mo", "seen": "2026-12-27"}],
    },
}
CHANGE = {"day": "2026-12-20", "tool": "acme", "name": "Acme", "what": "price", "says": "Standard went from $10 to $12", "was": "$10", "now": "$12", "dearer": True}


def run(capsys, state=None, **config):
    """Sync and give back the records by stream."""
    tap = TapSkipTheRest(config={"api_url": API, "software": [{"tool": "acme", "people": 7}], **config}, state=state)
    tap.sync_all()
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    out = {}
    for m in lines:
        if m["type"] == "RECORD":
            out.setdefault(m["stream"], []).append(m["record"])
    return out, [m["value"] for m in lines if m["type"] == "STATE"]


def test_one_row_per_tool_and_size(requests_mock, capsys):
    requests_mock.get(f"{API}/cost", json=COST)
    requests_mock.get(f"{API}/changed", json={"since": "2026-11-29", "changes": [CHANGE]})
    out, _ = run(capsys, software=[{"tool": "acme", "people": 7}, {"tool": "acme", "people": 7}, {"tool": "acme", "people": 20}])
    rows = out["software_costs"]
    assert [r["people"] for r in rows] == [7, 20]
    assert rows[0]["a_month"] == 84
    assert rows[0]["source_url"] == "https://acme.test/pricing"
    assert rows[0]["source_seen"] == "2026-12-27"
    assert len(out["software_changes"]) == 1


def test_price_that_is_not_known(requests_mock, capsys):
    requests_mock.get(f"{API}/cost", json={"tool": "acme", "name": "Acme", "costs": {"says": "on request"}})
    requests_mock.get(f"{API}/changed", json={"since": "2026-11-29", "changes": []})
    out, _ = run(capsys)
    assert out["software_costs"][0]["says"] == "on request"
    assert out["software_costs"][0]["a_month"] is None


def test_next_run_asks_from_the_last_day(requests_mock, capsys):
    requests_mock.get(f"{API}/cost", json=COST)
    m = requests_mock.get(f"{API}/changed", json={"since": "2026-12-01", "changes": [CHANGE]})
    _, states = run(capsys, start_date="2026-12-01")
    assert m.last_request.qs["since"] == ["2026-12-01"]
    run(capsys, state=states[-1], start_date="2026-12-01")
    assert m.last_request.qs["since"] == ["2026-12-20"]


def test_unknown_tool_stops_with_the_words_of_the_api(requests_mock):
    requests_mock.get(f"{API}/cost", status_code=404, json={"error": "We don't have it."})
    requests_mock.get(f"{API}/changed", json={"changes": []})
    tap = TapSkipTheRest(config={"api_url": API, "software": [{"tool": "nope", "people": 1}]})
    with pytest.raises(FatalAPIError, match="We don't have it"):
        tap.sync_all()


@pytest.mark.live
def test_real_server(capsys):
    out, _ = run(capsys, api_url="https://skiptherest.com/api", software=[{"tool": "calendly", "people": 7}])
    row = out["software_costs"][0]
    assert row["tool"] == "calendly"
    assert row["says"]
    assert row["source_url"].startswith("https://")
