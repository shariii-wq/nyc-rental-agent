"""Allowlisted analysis tools. The LLM only proposes a plan; all numbers come from here."""
from pathlib import Path
from typing import Literal, Optional, Union
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

DF = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "cleaned_listings.csv")

METRICS = {"price": "USD", "availability_365": "days", "minimum_nights": "nights",
           "number_of_reviews": "reviews", "number_of_reviews_ltm": "reviews",
           "reviews_per_month": "reviews/month", "calculated_host_listings_count": "listings"}
CATS = ["neighbourhood_group", "neighbourhood", "room_type", "stay_type"]
Metric = Literal["price", "availability_365", "minimum_nights", "number_of_reviews",
                 "number_of_reviews_ltm", "reviews_per_month", "calculated_host_listings_count"]
Cat = Literal["neighbourhood_group", "neighbourhood", "room_type", "stay_type"]

class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: Union[Cat, Metric]
    op: Literal["in", "gte", "lte"]
    value: Union[float, list[str]]

class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["analyze", "clarify", "unsupported"]
    message: str = ""
    operation: Optional[Literal["summary", "compare", "distribution", "correlation"]] = None
    metrics: list[Metric] = Field(default_factory=list, max_length=2)
    agg: Literal["median", "mean", "min", "max", "count", "share"] = "median"
    group_by: Optional[Cat] = None
    filters: list[Filter] = Field(default_factory=list, max_length=6)
    sort: Literal["desc", "asc"] = "desc"
    limit: int = Field(10, ge=1, le=25)

def apply_filters(filters):
    d, labels = DF, []
    for f in filters:
        if f.field in CATS:
            if f.op != "in" or not isinstance(f.value, list):
                raise ValueError(f"{f.field} only supports 'in' with a list of names")
            known = set(DF[f.field].dropna())
            bad = [v for v in f.value if v not in known]
            if bad:
                raise ValueError(f"Unknown {f.field}: {', '.join(bad)}")
            d = d[d[f.field].isin(f.value)]
            labels.append(f"{f.field} = {', '.join(f.value)}")
        else:
            if f.op == "in" or isinstance(f.value, list):
                raise ValueError(f"{f.field} needs 'gte' or 'lte' with a number")
            d = d[d[f.field] >= f.value] if f.op == "gte" else d[d[f.field] <= f.value]
            labels.append(f"{f.field} {'>=' if f.op == 'gte' else '<='} {f.value:g}")
    return d, labels

def num(x):
    return None if pd.isna(x) else round(float(x), 2)

def run(plan: Plan):
    if not plan.operation:
        raise ValueError("The plan has no operation")
    d, labels = apply_filters(plan.filters)
    out = {"filters": labels, "matched": len(d), "kpis": [], "chart": None, "table": None, "note": ""}
    if d.empty:
        out["note"] = "No listings match these filters."
        return out
    if plan.operation == "correlation":
        if len(set(plan.metrics)) != 2:
            raise ValueError("Correlation needs two different numeric fields")
        a, b = plan.metrics
        x = d[[a, b]].dropna()
        if len(x) < 3 or x[a].nunique() < 2 or x[b].nunique() < 2:
            raise ValueError("Not enough variation to calculate a correlation")
        r = num(x[a].corr(x[b], method="spearman"))
        out["kpis"] = [{"label": "Spearman correlation", "value": r, "unit": ""}, {"label": "Valid rows", "value": len(x), "unit": ""}]
        out["note"] = f"Correlation between {a} and {b} is {r}. This does not show cause."
        return out
    if plan.agg in ("count", "share"):
        if not plan.group_by:
            if plan.operation != "summary" or plan.agg == "share":
                raise ValueError("Choose a category to count by")
            out["kpis"] = [{"label": "Listings", "value": len(d), "unit": ""}]
            out["note"] = f"{len(d):,} listings match."
            return out
        g = d.groupby(plan.group_by).size()
        total = int(g.sum())
        if plan.agg == "share":
            g = g / total * 100
        g = g.sort_values(ascending=plan.sort == "asc").head(plan.limit)
        unit = "%" if plan.agg == "share" else "listings"
        return finish(out, g, unit, f"{plan.agg} by {plan.group_by}", total, plan)
    if not plan.metrics:
        raise ValueError("No numeric field was chosen")
    m = plan.metrics[0]
    unit = METRICS[m]
    valid = d.dropna(subset=[m])
    if valid.empty:
        out["note"] = f"No valid {m} values for these filters."
        return out
    if plan.operation == "distribution":
        cap = float(valid[m].quantile(0.99))
        shown = valid[valid[m] <= cap][m]
        bins = pd.cut(shown, bins=12, include_lowest=True)
        g = bins.value_counts(sort=False)
        g.index = [f"{max(i.left, 0):,.0f}-{i.right:,.0f}" for i in g.index]
        out["kpis"] = [{"label": f"Median {m}", "value": num(valid[m].median()), "unit": unit},
                       {"label": "Valid rows", "value": len(valid), "unit": ""}]
        out["chart"] = {"title": f"Distribution of {m} ({unit})", "unit": "listings",
                        "data": [{"label": k, "value": int(v)} for k, v in g.items()]}
        out["note"] = f"Chart covers values up to the 99th percentile ({cap:,.0f}); {len(valid) - len(shown)} larger values are not drawn."
        return out
    if plan.operation == "summary" or not plan.group_by:
        out["kpis"] = [{"label": f"{plan.agg.title()} {x}", "value": num(d[x].agg(plan.agg)), "unit": METRICS[x]} for x in plan.metrics]
        out["kpis"].append({"label": f"Valid {m} rows", "value": len(valid), "unit": ""})
        out["note"] = f"Calculated from {len(valid):,} of {len(d):,} matching listings."
        return out
    g = valid.groupby(plan.group_by)[m].agg(plan.agg).sort_values(ascending=plan.sort == "asc").head(plan.limit)
    out = finish(out, g, unit, f"{plan.agg} {m} by {plan.group_by}", len(valid), plan)
    n = valid.groupby(plan.group_by).size()
    out["table"] = {"columns": [plan.group_by, f"{plan.agg} {m} ({unit})", "valid rows"],
                    "rows": [[k, num(v), int(n[k])] for k, v in g.items()]}
    if len(plan.metrics) == 2:
        m2 = plan.metrics[1]
        g2 = d.groupby(plan.group_by)[m2].agg(plan.agg)
        out["table"]["columns"].append(f"{plan.agg} {m2} ({METRICS[m2]})")
        for row in out["table"]["rows"]:
            row.append(num(g2[row[0]]))
    if int(n[g.index].min()) < 30:
        out["note"] += " Some groups have fewer than 30 rows, so read them with care."
    return out

def finish(out, g, unit, title, valid_n, plan):
    data = [{"label": str(k), "value": num(v)} for k, v in g.items()]
    out["kpis"] = [{"label": "Valid rows", "value": valid_n, "unit": ""}]
    out["chart"] = {"title": title, "unit": unit, "data": data}
    out["table"] = {"columns": [plan.group_by, unit], "rows": [[r["label"], r["value"]] for r in data]}
    out["note"] = f"{'Lowest' if plan.sort == 'asc' else 'Highest'} is {data[0]['label']} at {data[0]['value']:,} {unit}."
    return out
