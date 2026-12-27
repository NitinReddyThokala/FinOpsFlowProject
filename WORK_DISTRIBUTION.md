# Team & Work Distribution — FinOpsFlowProject

## Current Team Structure
Following the departure of our original Team Lead at the start of the project, the team is currently organized into an active pair and one solo contributor:

- **Active Pair:** Nithin Reddy & active teammate (collaborating on core pipeline, data cleaning, FOCUS 1.0 normalization, and verification)
- **Solo Contributor:** Shanpal (working independently on assigned modules)
- **Original Team Lead:** Departed at project start

## Nithin Reddy — Branch: `nithin-work`
### Week 1 (Completed)
- Loaded the 100,000-row AWS CUR dataset and validated column dtypes and null patterns.
- Investigated the missing `ProductCode` null cluster and measured its cost share.

### Week 2 (Completed)
- Built `code files/nithin_w2_clean_transform.py` for end-to-end cleaning, reconciliation, and normalization.
- Separated 97,000 `Usage` rows (`712,652.56`) from 3,000 `Non-Usage` rows (`-560.20`) with a `0.000000` reconciliation delta against the raw total (`712,092.36`).
- Audited cost concentration across Service, Account, and Region (top 5 services = 95.37% of usage spend).
- Mapped raw AWS CUR fields to a FOCUS 1.0–aligned schema (`ProviderName`, `ChargeCategory`, `ServiceName`, `SubAccountId`, `RegionId`, `EffectiveCost`).
- Exported `output/aws_cur_focus_v1.csv` (100,000 rows) and `output/aws_focus_service_region_summary.csv` (42 rows), with read-back verification confirming `0.000000` delta.

## Upcoming Focus (Weeks 3 & 4)
- Downstream FinOpsFlow analysis, cost optimization reporting, and final review preparation.
