import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
d = pd.read_csv("data/cleaned_listings.csv")
rt = d.groupby("room_type").price.agg(["median","count"]).sort_values("median")
bo = d.groupby("neighbourhood_group").price.agg(["median","count"]).sort_values("median")
av = d.groupby("room_type").availability_365.agg(["median","count"]).sort_values("median")
st = d.stay_type.value_counts().sort_values()
fig, ax = plt.subplots(4, 1, figsize=(8, 15))
for a, s, title, unit, f in [
    (ax[0], rt["median"], "Median listed price by room type", "USD", "${:,.0f}"),
    (ax[1], bo["median"], "Median listed price by borough", "USD", "${:,.0f}"),
    (ax[2], av["median"], "Median days open for booking by room type", "days out of 365", "{:,.0f}"),
    (ax[3], st, "Listings by minimum stay type", "listings", "{:,.0f}")]:
    bars = a.barh(s.index, s.values, color="#2a78d6")
    a.bar_label(bars, labels=[f.format(v) for v in s.values], padding=4)
    a.set_title(title, loc="left", fontweight="bold"); a.set_xlabel(unit)
    a.spines[["top","right"]].set_visible(False); a.margins(x=0.15)
fig.tight_layout(h_pad=3); fig.savefig("data/eda_charts.png", dpi=150)
for x in (rt, bo, av, st): print(x, "\n")
print(d.price.notna().sum(), d.stay_type.notna().sum(), d.groupby("neighbourhood_group").price.apply(lambda s: s.isna().mean()))
