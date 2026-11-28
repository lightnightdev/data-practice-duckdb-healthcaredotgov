"""Independent audit: recompute every gold table from the raw CSVs in pandas and compare with the warehouse.

Run from anywhere:  .venv\\Scripts\\python.exe scripts\\audit.py   (exit code 1 if anything differs)
"""
import os
import sys
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
os.chdir(Path(__file__).parent.parent)
R = "data/raw/"
W = duckdb.connect("data/warehouse.duckdb", read_only=True)
gold = lambda t: W.sql(f"SELECT * FROM gold.{t}").df()
bad = 0
def check(name, ok, extra=""):
    global bad
    bad += (not ok)
    print(("ok   " if ok else "FAIL ") + name, extra)

rc = ["BusinessYear", "StateCode", "PlanId", "RatingAreaId", "Tobacco", "Age", "IndividualRate", "IndividualTobaccoRate", "RateEffectiveDate"]
rates = pd.concat([pd.read_csv(R + f"{y}/rate_{y}.csv", usecols=rc, dtype=str, keep_default_na=False, na_values=[""]) for y in (2026, 2027)])
attr = pd.concat([pd.read_csv(R + f"{y}/plan_attributes_{y}.csv", dtype=str, keep_default_na=False, na_values=[""], low_memory=False) for y in (2026, 2027)])
for d in (rates, attr):
    d["y"] = d.BusinessYear.astype(int)
rates["rate"] = rates.IndividualRate.astype(float); rates["tob"] = rates.IndividualTobaccoRate.astype(float)
attr["var"] = attr.PlanId.str[-2:]
std = attr[attr["var"].isin(["00", "01"])].sort_values("var").groupby(["y", "StandardComponentId"]).tail(1)
std = std.rename(columns={"PlanId": "VariantId"})
d = rates.merge(std, left_on=["y", "PlanId"], right_on=["y", "StandardComponentId"], how="inner", suffixes=("", "_a"))
check("no rates lost joining to plans", len(d) == len(rates), f"{len(d):,}")
dental = d.DentalOnlyPlan == "Yes"
valid = (d.Age != "Family Option") & (d.rate > 0) & (d.rate < 9999) & ~(dental & (d.rate >= 300))
st = W.sql("SELECT plan_year, rate_status, count(*) n FROM silver.fct_rate GROUP BY ALL").df()
check("valid-rate count", int(valid.sum()) == int(st[st.rate_status == "valid"].n.sum()), f"{int(valid.sum()):,}")
base = d[valid & ~dental & (d.MarketCoverage == "Individual") & (d.QHPNonQHPTypeId != "Off the Exchange")]
m40 = base[base.Age == "40"]
check("age-40 base: one rate per plan and area", not m40.duplicated(["y", "PlanId", "RatingAreaId"]).any(), f"{len(m40):,}")
money = lambda s: pd.to_numeric(s.str.extract(r"\$([\d,.]+)")[0].str.replace(",", ""), errors="coerce")
key = ["y", "StateCode", "RatingAreaId"]

# benchmark
sil = m40[m40.MetalLevel == "Silver"].sort_values("rate")
b = sil.groupby(key).rate.apply(lambda x: x.iloc[1] if len(x) > 1 else x.iloc[0])
g = gold("benchmark_silver").set_index(["plan_year", "state_code", "rating_area_id"]).benchmark_premium
check("benchmark_silver", len(b) == len(g) and np.allclose(b.sort_index().values, g.sort_index().values), f"{len(g)} areas")
# competition
c = m40.groupby(key).agg(i=("IssuerMarketPlaceMarketingName", "nunique"), n=("PlanId", "nunique"))
g = gold("area_competition").set_index(["plan_year", "state_code", "rating_area_id"])
check("area_competition issuers, plans", (c.i.sort_index().values == g.issuers.sort_index().values).all() and (c.n.sort_index().values == g.plans.sort_index().values).all())
share = m40.groupby(key + ["IssuerMarketPlaceMarketingName"]).PlanId.nunique().groupby(level=[0, 1, 2]).agg(lambda x: x.max() / x.sum()).round(3)
check("area_competition largest share", np.allclose(share.sort_index().values, g.largest_issuer_plan_share.sort_index().values, atol=0.0011))
# metal prices
br = m40[m40.MetalLevel.isin(["Bronze", "Expanded Bronze"])].groupby(key).rate.min(); sv = sil.groupby(key).rate.min(); go = m40[m40.MetalLevel == "Gold"].groupby(key).rate.min()
g = gold("metal_prices").set_index(["plan_year", "state_code", "rating_area_id"])
check("metal_prices", all(np.allclose(a.sort_index().values, g[c].dropna().sort_index().values) for a, c in ((br, "cheapest_bronze"), (sv, "cheapest_silver"), (go, "cheapest_gold"))))
print("     areas with no gold plan:", g.cheapest_gold.isna().sum(), "| no silver:", g.cheapest_silver.isna().sum())
# premium_by_area
p = base[base.Age.isin(["21", "40", "64 and over"])].assign(a=lambda x: x.Age.replace({"64 and over": "64"}).astype(int))
e = p.groupby(key + ["MetalLevel", "PlanType", "a"]).rate.median().round(2)
g = gold("premium_by_area").set_index(["plan_year", "state_code", "rating_area_id", "metal_level", "plan_type", "age"]).median_premium
check("premium_by_area", len(e) == len(g) and np.allclose(e.sort_index().values, g.sort_index().values, atol=0.011), f"{len(g):,} rows")
# issuer price position
ip = sil.groupby(key + ["IssuerMarketPlaceMarketingName"]).rate.median(); am = sil.groupby(key).rate.median()
e = (ip / am.reindex(ip.index.droplevel(3)).values - 1).round(4)
g = gold("issuer_price_position").set_index(["plan_year", "state_code", "rating_area_id", "issuer_name"]).pct_vs_area_median
check("issuer_price_position", len(e) == len(g) and np.allclose(e.sort_index().values, g.sort_index().values, atol=1.1e-4))
# plan value
integ = m40.MedicalDrugDeductiblesIntegrated == "Yes"
moop, ded = money(m40.TEHBInnTier1IndividualMOOP), money(m40.TEHBDedInnTier1Individual).where(integ, money(m40.MEHBDedInnTier1Individual))
e = m40.assign(v=(m40.rate * 12 + moop).round(2), ded=ded).set_index(["y", "StateCode", "RatingAreaId", "PlanId"]).sort_index()
g = gold("plan_value").set_index(["plan_year", "state_code", "rating_area_id", "plan_id"]).sort_index()
check("plan_value cost, deductible", np.allclose(e.v.values, g.worst_case_annual_cost.values, atol=0.011) and np.allclose(e.ded.values.astype(float), g.medical_deductible.values.astype(float)))
# tobacco (state rows)
t = m40.assign(s=(m40.tob / m40.rate - 1).fillna(0)).groupby(["y", "StateCode", "PlanId"]).s.median().reset_index()
e = t[t.s > 0].groupby(["y", "StateCode"]).s.median().round(4)
g = gold("tobacco_surcharge"); g = g[g.scope == "state"].set_index(["plan_year", "state_code"]).median_surcharge.dropna()
check("tobacco_surcharge", len(e) == len(g) and np.allclose(e.sort_index().values, g.sort_index().values, atol=1.1e-4))
# dental
dn = d[valid & dental & (d.RateEffectiveDate.str[5:7] == "01") & ((d.Age == "0-14") | ((d.Age == "40") & (d.ChildOnlyOffering == "Allows Adult and Child-Only")))]
e = dn.groupby(["y", "StateCode", "MarketCoverage", "MetalLevel", "Age"]).rate.median().round(2)
g = gold("dental_pricing")
check("dental_pricing", len(e) == len(g) and np.allclose(np.sort(e.values), np.sort(g.median_premium.values), atol=0.011), f"{len(g)} rows")
# shop quarterly
s = d[valid & (d.MarketCoverage != "Individual") & (d.Age == "40")].assign(T=lambda x: x.Tobacco.fillna(""))
k = ["y", "PlanId", "RatingAreaId", "T"]; s = s[s.groupby(k).rate.transform("size") == 4].sort_values("RateEffectiveDate")
e = s.assign(q=(s.RateEffectiveDate.str[5:7].astype(int) + 2) // 3).groupby(["y", "StateCode", "DentalOnlyPlan", "q"]).rate.median().round(2)
check("shop_quarterly", len(e) == len(gold("shop_quarterly")) and np.allclose(np.sort(e.values), np.sort(gold("shop_quarterly").median_rate.values), atol=0.011))
# csr
v = attr[(attr.MetalLevel == "Silver") & (attr.DentalOnlyPlan == "No") & (attr.MarketCoverage == "Individual") & (attr.QHPNonQHPTypeId != "Off the Exchange") & attr["var"].isin(["01", "04", "05", "06"])]
e = v.assign(m=money(v.TEHBInnTier1IndividualMOOP)).groupby(["y", "StateCode", "var"]).m.median()
check("csr_value", np.allclose(np.sort(e.values), np.sort(gold("csr_value").median_out_of_pocket_max.astype(float).values)))
# year over year
x = pd.read_csv(R + "2027/plan_id_crosswalk_2026_to_2027.csv", dtype=str, keep_default_na=False)
x = x[(x.DentalPlan == "N") & ~x.PlanID_2027.str.startswith("00000")][["PlanID_2026", "PlanID_2027"]].drop_duplicates()
n = x.groupby("PlanID_2026").PlanID_2027.agg(list)
link = {a: (a if a in l else l[0]) for a, l in n.items() if len(l) == 1 or a in l}
a = m40[m40.y == 2026][["PlanId", "RatingAreaId", "rate", "StateCode"]].assign(p27=lambda z: z.PlanId.map(link)).dropna(subset=["p27"])
j = a.merge(m40[m40.y == 2027][["PlanId", "RatingAreaId", "rate"]], left_on=["p27", "RatingAreaId"], right_on=["PlanId", "RatingAreaId"], suffixes=("", "_27"))
e = (j.rate_27 / j.rate - 1).round(4)
g = gold("yoy_plan")
check("yoy_plan", len(e) == len(g) and np.allclose(np.sort(e.values), np.sort(g["pct_change"].values), atol=1.1e-4), f"{len(g):,} rows")
name = attr.groupby(["y", "IssuerId"]).IssuerMarketPlaceMarketingName.first().to_dict()
def label(a, b):
    if a == b:
        return "same plan"
    if a[:5] == b[:5]:
        return "same issuer, new plan"
    return "same brand, new issuer ID" if name[(2026, a[:5])] == name[(2027, b[:5])] else "different issuer"
want = {(a, r): (b, label(a, b), name[(2026, a[:5])], name[(2027, b[:5])]) for a, r, b in zip(j.PlanId, j.RatingAreaId, j.p27)}
have = {(a, r): (b, t, n1, n2) for a, r, b, t, n1, n2 in zip(g.plan26, g.rating_area_id, g.plan27, g.link_type, g.issuer_2026, g.issuer_2027)}
check("yoy_plan: linked plan, link_type and brand names, row by row", want == have, str(g.drop_duplicates("plan26").link_type.value_counts().to_dict()))
check("yoy_plan: plan-area pairs unique", not g.duplicated(["plan26", "rating_area_id"]).any())
both = set(m40[m40.y == 2026].StateCode) & set(m40[m40.y == 2027].StateCode)
bb = b.unstack(0).dropna()
gy = gold("yoy_benchmark")
check("yoy_benchmark", len(bb) == len(gy) and np.allclose(np.sort((bb[2027] / bb[2026] - 1).round(4).values), np.sort(gy["pct_change"].values), atol=1.1e-4))
iss = base[base.StateCode.isin(both)].groupby(["y", "StateCode"]).IssuerMarketPlaceMarketingName.unique()
S = {yr: {(s_, n_) for s_ in both for n_ in iss[(yr, s_)]} for yr in (2026, 2027)}
gi = gold("yoy_issuer").status.value_counts()
check("yoy_issuer", (gi["stayed"], gi["left"], gi["entered"]) == (len(S[2026] & S[2027]), len(S[2026] - S[2027]), len(S[2027] - S[2026])), str(dict(gi)))

print("\n--- probing modeling assumptions")
# 1 do brand exits reflect real exits, or renames? same issuer ID still filing in the state
ids = base.groupby(["y", "StateCode", "IssuerMarketPlaceMarketingName"]).IssuerId.unique() if "IssuerId" in base else None
allid = attr[(attr.MarketCoverage == "Individual") & (attr.DentalOnlyPlan == "No") & (attr.QHPNonQHPTypeId != "Off the Exchange")]
pres = {yr: set(zip(z.StateCode, z.IssuerId)) for yr, z in allid.groupby("y")}
nm = allid.groupby(["y", "StateCode", "IssuerMarketPlaceMarketingName"]).IssuerId.unique()
left = S[2026] - S[2027]; ent = S[2027] - S[2026]
print("exits whose issuer ID still files in 2027 under another name:", sorted((s_, n_) for s_, n_ in left if any((s_, i) in pres[2027] for i in nm[(2026, s_, n_)])))
print("entries whose issuer ID already filed in 2026:", sorted((s_, n_) for s_, n_ in ent if any((s_, i) in pres[2026] for i in nm[(2027, s_, n_)])))
# 2 which issuer brands share an ID family
# 3 on-exchange issuers whose 2026 plans are in the file but suppressed/closed
print("Mending Health 2026 plans counted:", int(allid[(allid.y == 2026) & allid.IssuerMarketPlaceMarketingName.str.contains("Mending")].StandardComponentId.nunique()))
# 4 cost model coverage
pv = gold("plan_value"); pv = pv[pv.plan_year == 2027]
print("2027 plan-areas:", len(pv), "| no coinsurance:", int(pv.coinsurance_medical.isna().sum()), "| separate drug deductible:", int((~pv.has_integrated_deductible).sum()))
tiers = std[(std.y == 2027) & (std.MarketCoverage == "Individual") & (std.DentalOnlyPlan == "No")].MultipleInNetworkTiers.value_counts(normalize=True)
print("2027 plans with several in-network tiers (we use tier 1):", f"{tiers.get('Yes', 0):.1%}")
# 5 benchmark: share of areas where the two cheapest silvers are from the same issuer
two = sil.groupby(key).head(2).groupby(key).IssuerMarketPlaceMarketingName.nunique()
print("areas where the 2 cheapest silvers share one brand:", f"{(two == 1).mean():.0%}")
# 6 crosswalk coverage
a26 = set(m40[(m40.y == 2026) & m40.StateCode.isin(both)].PlanId)
print("2026 on-exchange plans:", len(a26), "linked:", len(a26 & set(link)), "in yoy_plan:", g.plan26.nunique())
print("\nFAILED:" if bad else "\nALL MATCH", bad or "")
sys.exit(1 if bad else 0)
