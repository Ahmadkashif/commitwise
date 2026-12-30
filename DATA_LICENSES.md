# Data

## Azure Public Dataset V2 (2019 virtual machines)

- Page read: https://github.com/Azure/AzurePublicDataset and `AzurePublicDatasetV2.md`. Licence file: "Attribution 4.0 International" (CC BY 4.0).
- Fetched 2026-12-31: `trace_data_vmtable_vmtable.csv.gz` (438 MB) from the project's GitHub release, once, with curl and a generic client name.
- In this repo: `src/commitwise/bundled/usage.npz` (590 KB). It holds only our sums: cores in use by hour, for 4,435 subscriptions. The hashed ids are left out. The original table is not here.
- Changes made: machines were added up by subscription and hour, and rounded to a tenth of a core. Machines listed as ">24" cores are counted as 32, which is our guess.
- Cite: Cortez and others, "Resource Central: Understanding and Predicting Workloads for Improved Resource Management in Large Cloud Platforms", SOSP 2017.

## Azure Retail Prices

- Page read: https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices. "This API gives you an unauthenticated experience to get retail rates for all Azure services." We found no terms about reuse on that page.
- Asked 2026-12-31 with `scripts/prices.py`, four requests, East US, Linux.
- In this repo: no price list, only rounded shares of the normal price. For Standard_D4s_v5: one year reservation 0.617, three years 0.395, one year savings plan 0.686.
- The page does not say if a reservation price is for the whole term. We read it that way, because the result then fits the savings plan prices.
