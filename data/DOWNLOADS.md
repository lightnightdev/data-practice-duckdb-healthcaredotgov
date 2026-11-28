# Files to download

Links marked (checked) returned a file when tested on 2026-11-28. Your two 2027 files are the same size as CMS's current release, so they don't need refreshing. CMS updates the 2027 files during the year, so check back before relying on them.

Files are stored as `data/raw/<year>/<name>_<year>.csv`, for example `data/raw/2026/rate_2026.csv`. The crosswalk is `data/raw/2027/plan_id_crosswalk_2026_to_2027.csv`.

## Needed to compare 2026 and 2027 (you have all three)

| File | Why | Link |
|---|---|---|
| 2026 Rate | Prior-year premiums | https://download.cms.gov/marketplace-puf/2026/rate-puf.zip (checked, 16 MB zip) |
| 2026 Plan Attributes | Prior-year metal levels, markets and cost sharing | https://download.cms.gov/marketplace-puf/2026/plan-attributes-puf.zip (checked, 1 MB) |
| 2027 Plan ID Crosswalk | Which 2027 plan replaced each 2026 plan. Without it, renamed plans look like exits | https://download.cms.gov/marketplace-puf/2027/plan-id-crosswalk-puf.zip (checked, 0.5 MB) |

The columns match across years, except two dental waiting-period columns that are new in 2027. The 2026 file has Oregon and 2027's doesn't, so compare only shared states.

## Adds accuracy

| File | Why | Link |
|---|---|---|
| 2026 and 2027 Service Area | Which counties each plan is sold in. Needed for a real county benchmark and for competition by county | https://download.cms.gov/marketplace-puf/2026/service-area-puf.zip and https://download.cms.gov/marketplace-puf/2027/service-area-puf.zip (both checked, under 50 KB) |
| 2026 and 2027 Benefits and Cost Sharing | Copays, coinsurance and visit limits by benefit. Big: the 2026 CSV is 375 MB | https://download.cms.gov/marketplace-puf/2026/benefits-and-cost-sharing-puf.zip and https://download.cms.gov/marketplace-puf/2027/benefits-and-cost-sharing-puf.zip (both checked, 11 to 12 MB zip) |
| 2026 and 2027 Business Rules | Age and dependent rules | https://download.cms.gov/marketplace-puf/2026/business-rules-puf.zip and https://download.cms.gov/marketplace-puf/2027/business-rules-puf.zip (both checked) |
| 2026 and 2027 Network | Links to issuers' network lists, for network-breadth work | https://download.cms.gov/marketplace-puf/2026/network-puf.zip and https://download.cms.gov/marketplace-puf/2027/network-puf.zip (both checked) |

## Other sources (pages, not single files)

| Source | Why | Link |
|---|---|---|
| Issuer Level Enrollment | Enrollment counts, so averages can be weighted by members | https://www.cms.gov/marketplace/resources/data/issuer-level-enrollment-data (checked) |
| Marketplace open-enrollment reports | Plan selections by state and metal level | https://www.cms.gov/data-research/statistics-trends-and-reports/marketplace-products (checked) |
| Rate Review | Issuers' stated reasons for rate increases | https://www.cms.gov/marketplace/resources/data/rate-review-data (checked) |
| State-based Marketplace PUF | States not on HealthCare.gov, which these files leave out | https://www.cms.gov/marketplace/resources/data/state-based-public-use-files (checked) |
| Quality ratings | Star ratings by plan | https://www.cms.gov/marketplace/resources/data/public-use-files (page reached; the file link was not checked) |

Machine-readable URL and Transparency in Coverage files also exist at the same address pattern (`machine-readable-url-puf.zip`, `transparency-in-coverage-puf.zip`, both checked for both years). I'd skip those unless you need provider directories or claims-denial data.
