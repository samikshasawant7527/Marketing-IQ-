# Marketing IQ — Data Preparation & Attribution Assumptions

## Campaign-name normalisation

- Text values are trimmed before matching.
- Campaign names are compared using a case-insensitive key that ignores spaces and punctuation.
- The canonical spelling comes from the Campaigns master dataset.
- This handles formatting variants (for example, `Summer Sale`, `summer-sale`, and ` SUMMER SALE `).
- It does not infer semantic aliases with genuinely different words. Those require an explicit, reviewed alias-to-campaign mapping table.

## Event deduplication

- Campaign master rows are deduplicated by Campaign + Platform.
- Orders are deduplicated by `order_id`.
- Refunds are deduplicated by `refund_id`.
- Sessions are deduplicated by `Session_ID`.
- Touchpoints are deduplicated by `Touchpoint_ID`.
- The first occurrence is retained. Legitimate repeated activity is preserved when it has a distinct source event ID.
- Removed row counts are reported in Data Quality & Lineage.

## Conversion and campaign efficiency

- Click-through rate = ad clicks / impressions.
- Click-to-reported-order rate = campaign-reported orders / ad clicks.
- CPA = campaign spend / campaign-reported orders.
- The order numerator comes from campaign reporting; it is not independently verified by joining every campaign order to a customer event.

## Attribution comparison

- Default lookback window: 7 days. The dashboard allows 1, 7, 14, or 30 days.
- A touchpoint is eligible when its customer ID matches the order's customer ID, its timestamp is on or before the order date, and it falls within the inclusive lookback window.
- Both recorded Click and View interactions are eligible.
- First-Touch gives the order's full credit to the earliest eligible touchpoint.
- Last-Touch gives the order's full credit to the latest eligible touchpoint.
- Linear splits the order's credit equally across eligible touchpoint events.
- Gross order value and refunds are allocated using the same credit weights; net attributed revenue is gross attributed revenue less attributed refunds.
- Orders without an eligible customer-matched touchpoint are not attributed in these model tables.

## Interpretation limits

These are documented, rule-based comparisons, not causal measurement. They depend on customer IDs and timestamps rather than a verified click/session-to-order identifier. The sample dataset is small and contains no duplicate source event IDs, so the dashboard's deduplication counters are zero for the supplied sample. Campaign-level reported revenue and order-level net revenue reconcile in aggregate here, but that does not prove each refund is correctly assigned to a campaign.
