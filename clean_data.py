"""Clean the NYC listings CSV. Usage: python clean_data.py RAW.csv [OUT_DIR]"""
import sys, pathlib
import pandas as pd

raw = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else ".")
out.mkdir(parents=True, exist_ok=True)
df = pd.read_csv(raw)  # original is only read, never written
n = len(df); log = []
def note(rule, count, reason): log.append({"rule": rule, "rows_affected": int(count), "reason": reason})

text = ["neighbourhood_group", "neighbourhood", "room_type"]
changed = pd.Series(False, index=df.index)
for c in text:
    s = df[c].str.strip(); changed |= s != df[c]; df[c] = s
note("Trim spaces in text columns", changed.sum(), "Stop one category appearing as two")

d = pd.to_datetime(df.last_review, format="%Y-%m-%d", errors="coerce")
note("Invalid review dates set to blank", (d.isna() & df.last_review.notna()).sum(), "Dates must be real dates")
note("Review dates after 2026-09-14 (kept)", (d > "2026-09-14").sum(), "Cannot postdate the snapshot")
df["last_review"] = d

# flags are computed on original columns, before adding new ones
cols = list(df.columns)
df["is_repeated_row"] = df.duplicated(subset=cols, keep=False)
note("Flag rows identical to another row (kept)", df.is_repeated_row.sum(),
     f"No listing ID, so duplication is unproven; {int(df.duplicated(subset=cols).sum())} are extra copies")
note("Price missing (left blank)", df.price.isna().sum(), "Guessing prices would invent data")
note("Price zero or negative", (df.price <= 0).sum(), "Invalid value check")
df["is_extreme_price"] = df.price > 10000
note("Flag price above $10,000 (kept)", df.is_extreme_price.sum(), "Unusual but not provably wrong")
note("Minimum nights missing (left blank)", df.minimum_nights.isna().sum(), "No reliable way to know it")
df["is_extreme_min_nights"] = df.minimum_nights > 365
note("Flag minimum nights above 365 (kept)", df.is_extreme_min_nights.sum(), "Unusual stay requirement")
note("availability_365 outside 0-365", (~df.availability_365.between(0, 365)).sum(), "Valid range check")
df["has_reviews"] = df.number_of_reviews > 0
note("No reviews: date and monthly rate left blank", (~df.has_reviews).sum(), "Blank because no review exists")
note("Reviewed listings with missing review fields",
     (df.has_reviews & (df.last_review.isna() | df.reviews_per_month.isna())).sum(), "Consistency check")
df["stay_type"] = pd.Series(pd.NA, index=df.index, dtype="string")
df.loc[df.minimum_nights >= 30, "stay_type"] = "long stay"
df.loc[df.minimum_nights < 30, "stay_type"] = "short stay"
note("New column stay_type", df.stay_type.notna().sum(), "Separates 30+ night rentals from shorter ones")

assert len(df) == n
df.to_csv(out / "cleaned_listings.csv", index=False, date_format="%Y-%m-%d")
pd.DataFrame(log).to_csv(out / "cleaning_log.csv", index=False)

meaning = {
 "neighbourhood_group": "Borough", "neighbourhood": "Neighbourhood", "room_type": "Type of accommodation",
 "price": "Listed price (USD assumed; not a booked price)", "minimum_nights": "Minimum stay, nights",
 "number_of_reviews": "Total reviews", "last_review": "Date of latest review",
 "reviews_per_month": "Average reviews per month", "calculated_host_listings_count": "Listings held by the host",
 "availability_365": "Days open for booking in next 365 (not occupancy)",
 "number_of_reviews_ltm": "Reviews in last 12 months",
 "is_repeated_row": "True if identical to another row", "is_extreme_price": "True if price > 10000",
 "is_extreme_min_nights": "True if minimum_nights > 365", "has_reviews": "True if number_of_reviews > 0",
 "stay_type": "long stay if minimum_nights >= 30, short stay if < 30, blank if unknown"}
pd.DataFrame([{"column": c, "type": str(df[c].dtype), "missing": int(df[c].isna().sum()), "meaning": meaning[c]}
              for c in df.columns]).to_csv(out / "data_dictionary.csv", index=False)
print(pd.DataFrame(log)[["rule","rows_affected"]].to_string())
print(df.stay_type.value_counts())
for k, x in [("all", df), ("dedup", df.drop_duplicates(subset=cols))]:
    print(k, x.price.median(), x.groupby("room_type").price.median().to_dict())
