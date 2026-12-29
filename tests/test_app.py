"""Reference checks: tool output vs independent pandas on the RAW file. The LLM is replaced by fixed plans."""
import pandas as pd, pytest
from backend import app, planner, tools

RAW = pd.read_csv("data/raw_listings.csv")

def ask(monkeypatch, plan):
    monkeypatch.setattr(planner, "make_plan", lambda q, p=None: plan)
    return app.answer("q", None)

def test_kpi(monkeypatch):
    r = ask(monkeypatch, {"action": "analyze", "operation": "summary", "metrics": ["price"]})
    assert r["result"]["kpis"][0]["value"] == RAW.price.median()

def test_grouped(monkeypatch):
    r = ask(monkeypatch, {"action": "analyze", "operation": "compare", "metrics": ["price"], "group_by": "room_type"})
    assert {x["label"]: x["value"] for x in r["result"]["chart"]["data"]} == RAW.groupby("room_type").price.median().to_dict()

def test_distribution(monkeypatch):
    r = ask(monkeypatch, {"action": "analyze", "operation": "distribution", "metrics": ["price"]})
    p = RAW.price.dropna()
    assert sum(x["value"] for x in r["result"]["chart"]["data"]) == (p <= p.quantile(.99)).sum()

def test_followup_filter(monkeypatch):
    r = ask(monkeypatch, {"action": "analyze", "operation": "compare", "metrics": ["price"], "group_by": "room_type",
                          "filters": [{"field": "neighbourhood_group", "op": "in", "value": ["Brooklyn"]}]})
    assert r["result"]["matched"] == (RAW.neighbourhood_group == "Brooklyn").sum()

@pytest.mark.parametrize("plan,status", [
    ({"action": "clarify", "message": "Best by what?"}, "clarify"),
    ({"action": "unsupported", "message": "No bookings data."}, "unsupported"),
    ({"action": "analyze", "operation": "summary", "metrics": ["revenue"]}, "rejected"),
    ({"action": "analyze", "operation": "summary", "metrics": ["price"], "agg": "sum"}, "rejected"),
    ({"action": "analyze", "operation": "summary", "metrics": ["price"], "filters": [{"field": "neighbourhood_group", "op": "in", "value": ["Paris"]}]}, "rejected"),
])
def test_refusals(monkeypatch, plan, status):
    assert ask(monkeypatch, plan)["status"] == status

def test_empty(monkeypatch):
    r = ask(monkeypatch, {"action": "analyze", "operation": "summary", "metrics": ["price"], "filters": [{"field": "price", "op": "gte", "value": 1e9}]})
    assert r["result"]["matched"] == 0
