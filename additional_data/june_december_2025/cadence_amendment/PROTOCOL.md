# Source-QA cadence amendment before scoring

All35monthlysource requests succeeded after the originalfreeze. Source timestamps
then showed Potomac changing to5min observations in the same fixedtime-seriesID;
the first5min transition ends2025-06-26T13:20UTC. The original15min implementation
could fail rather than recording a cadence-ineligible mask. The firstevaluation
attempt was interrupted duringinput ingestion; no reconstruction outcomes were
produced orinspected before fixing this amendment.

The strict run records those windows as excluded under the originalcadence rule.
The aligned run retains actual approved values at00/15/30/45 minutes forUSGS,
and the existing6min grid forNOAA. It does not interpolate, average, or invent
observations. All selectors,2024 calibration,normalizers,gates,dates,and masks
remain fixed. Both runs and their exclusionsare reported. This amendment was
fixed AFTERsourceQA but BEFOREoutcome scoring; it is not externalpreregistration.
