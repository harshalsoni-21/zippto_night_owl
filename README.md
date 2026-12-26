# Zippto Night Owl project report

## CFO memo

**Decision:** Do not scale free delivery across night orders yet. Keep the offer in a controlled test while the night unit economics are improved.

**Evidence:**

- Night delivery accounts for 16.89% of launch-period orders, but its contribution margin is ₹-21.52 per order after store-night costs. Day margin is ₹97.17.
- Free delivery has 14.85% higher night-order frequency per assigned user. The frequency-difference 95% interval is 0.0670 to 0.1262 orders per assigned user (p = 1.661e-10).
- The estimated free-delivery margin is ₹-32.97 per night order, versus ₹-8.25 for control. The difference interval is ₹-25.87 to ₹-23.59 (p < 1e-300).

**Risks:** Store-night costs are shared fixed costs allocated across orders. Assignment balance checks can only test observed customer city and pre-launch night activity. Weekly lift also changes over time, so the overall experiment average may not describe a mature offer.

## Data quality

The cleaning script removes duplicate IDs and test rows, standardizes city spelling, and converts UTC timestamps to IST. It keeps refund and cancelled rows in the cleaned file; delivered-order answers filter those statuses as needed.

| Issue | Rows affected before → after | Total rows before → after | Fix |
|---|---:|---:|---|
| Duplicate order IDs | 3,702 → 0 | 340,249 → 336,547 | Keep the first row for each order ID. |
| Test orders | 917 raw rows; 900 unique rows removed | 336,547 → 335,647 | Remove test orders after deduplication. |
| City spelling variants | 102,359 → 0 | 340,249 → 335,647 | Map known spellings to the four city names. |
| UTC timestamps | 102,224 → 0 | 340,249 → 335,647 | Convert timestamps ending in Z to IST. |
| Non-delivered rows | 18,666 retained in clean data | 335,647 → 316,981 used for delivered-order answers | Filter to delivered status for order measures. Refund rows retained: 10,005; unlinked refunds: 0. |

## Contribution margin by hour band and city

Margin per order uses goods margin after discount, plus delivery fee, less rider and packaging costs. The 00-04 band also subtracts each enabled store's night cost for every launch-period night, including nights with no orders.

| Hour band | City | Orders | GMV | Margin per order |
|---|---|---:|---:|---:|
| 00-04 | Bengaluru | 10,070 | ₹4,806,626.25 | ₹-1.77 |
| 04-10 | Bengaluru | 4,866 | ₹2,797,072.57 | ₹98.01 |
| 10-16 | Bengaluru | 15,604 | ₹9,044,317.43 | ₹98.86 |
| 16-22 | Bengaluru | 23,252 | ₹13,293,237.09 | ₹97.25 |
| 22-24 | Bengaluru | 4,957 | ₹2,827,675.36 | ₹88.85 |
| 00-04 | Gurugram | 5,239 | ₹2,469,618.56 | ₹-50.65 |
| 04-10 | Gurugram | 2,571 | ₹1,477,418.72 | ₹97.75 |
| 10-16 | Gurugram | 8,321 | ₹4,816,961.87 | ₹98.79 |
| 16-22 | Gurugram | 12,267 | ₹7,083,981.95 | ₹98.38 |
| 22-24 | Gurugram | 2,611 | ₹1,503,685.82 | ₹90.26 |
| 00-04 | Hyderabad | 5,061 | ₹2,420,228.80 | ₹-52.14 |
| 04-10 | Hyderabad | 2,635 | ₹1,509,689.73 | ₹97.38 |
| 10-16 | Hyderabad | 8,323 | ₹4,768,657.22 | ₹97.53 |
| 16-22 | Hyderabad | 12,067 | ₹6,947,907.27 | ₹98.04 |
| 22-24 | Hyderabad | 2,556 | ₹1,486,536.80 | ₹91.37 |
| 00-04 | Mumbai | 8,973 | ₹4,243,680.65 | ₹-9.41 |
| 04-10 | Mumbai | 4,457 | ₹2,551,372.05 | ₹97.36 |
| 10-16 | Mumbai | 14,272 | ₹8,229,025.11 | ₹98.29 |
| 16-22 | Mumbai | 21,092 | ₹12,109,787.85 | ₹97.77 |
| 22-24 | Mumbai | 4,532 | ₹2,616,324.34 | ₹90.41 |

## The 12 business answers

### 1. How many delivered orders are there after cleaning?

**Answer:** 316,981 delivered orders.

**Query:**

```python
delivered = clean_orders.loc[clean_orders['status'].eq('DELIVERED')]
answer = delivered['order_id'].nunique()
```

### 2. What is net GMV by city since launch, ranked?

**Answer:** Ranked net GMV: Bengaluru ₹32,123,771.74; Mumbai ₹29,164,027.49; Gurugram ₹17,017,372.66; Hyderabad ₹16,815,852.52.

**Query:**

```python
city_net_gmv = delivered_since_launch.groupby('city')['gmv'].sum().add(
    linked_refunds.groupby('original_city')['gmv'].sum(), fill_value=0
).sort_values(ascending=False)
```

### 3. What share of orders since launch are night orders?

**Answer:** 16.89%.

**Query:**

```python
answer = night_orders['order_id'].nunique() / delivered_since_launch['order_id'].nunique()
```

### 4. What is average GMV for night and day orders since launch?

**Answer:** night ₹475.08; day ₹575.30.

**Query:**

```python
night_aov = night_orders['gmv'].mean()
day_aov = day_orders['gmv'].mean()
```

### 5. What is on-time percentage for night and day orders since launch?

**Answer:** night 80.31%; day 66.58%.

**Query:**

```python
night_on_time = night_orders['delivered_minutes'].le(night_orders['promised_minutes']).mean()
day_on_time = day_orders['delivered_minutes'].le(day_orders['promised_minutes']).mean()
```

### 6. What is contribution margin per night and day order since launch?

**Answer:** night ₹-21.52; day ₹97.17.

**Query:**

```python
night_margin = (night_orders['margin'].sum() - all_store_night_cost) / len(night_orders)
day_margin = day_orders['margin'].mean()
```

### 7. Which city has the most negative night margin per order?

**Answer:** Hyderabad at ₹-52.14 per night order.

**Query:**

```python
city_margin = (night_margin_by_city - enabled_store_cost_by_city) / night_order_count_by_city
answer = city_margin.idxmin()
```

### 8. What is the night repeat rate?

**Answer:** 85.72%.

**Query:**

```python
orders_per_customer = night_orders.groupby('customer_id')['order_id'].count()
answer = orders_per_customer.ge(2).mean()
```

### 9. What is the refund rate for night and day orders?

**Answer:** night 2.72%; day 1.81%.

**Query:**

```python
night_refund_rate = abs(night_refunds['gmv'].sum()) / night_orders['gmv'].sum()
day_refund_rate = abs(day_refunds['gmv'].sum()) / day_orders['gmv'].sum()
```

### 10. How many duplicate order rows were removed?

**Answer:** 3,702 rows.

**Query:**

```python
answer = raw_orders['order_id'].duplicated().sum()
```

### 11. How many raw timestamp rows were stamped in UTC?

**Answer:** 102,224 rows.

**Query:**

```python
answer = raw_orders['created_at'].astype(str).str.endswith('Z').sum()
```

### 12. What are night orders per assigned user and lift by experiment group?

**Answer:** free delivery 0.7467; control 0.6501; lift 14.85%.

**Query:**

```python
free_rate = free_group_night_orders / free_group_assigned_users
control_rate = control_group_night_orders / control_group_assigned_users
lift = (free_rate / control_rate - 1) * 100
```

## Experiment analysis

### Randomization check

| Check | Result |
|---|---:|
| Assigned users | Free delivery 21,098; control 20,902 |
| Group-size test against 50/50 | p=0.3413 |
| Customer-city balance chi-square test | p=0.4925 |
| Pre-launch delivered orders per user, free delivery | 3.4076 |
| Pre-launch delivered orders per user, control | 3.4141 |
| Pre-launch delivered-order Welch test | p=0.8257 |

### Outcomes

| Outcome | Free delivery | Control | Free minus control (95% CI) | p-value |
|---|---:|---:|---:|---:|
| Converted users | 21.53% | 21.18% | 0.35 pp (-0.43 to 1.14) | 0.3773 |
| Night orders per assigned user | 0.7467 | 0.6501 | 0.0966 (0.0670 to 0.1262) | 1.661e-10 |
| Night-order AOV | ₹475.54 | ₹474.54 | ₹0.99 (₹-4.21 to ₹6.19) | 0.7081 |
| Night margin per order | ₹-32.97 | ₹-8.25 | ₹-24.73 (₹-25.87 to ₹-23.59) | <1e-300 |

Relative order-frequency lift is **14.85%** (95% CI 10.09% to 19.83%). AOV and margin intervals use customer-level clustered ratio estimates. Both arms receive the same average store-night cost per night order, calculated across all night orders. Conversion uses a two-proportion normal interval. Frequency uses a Welch interval on assigned-user order counts. P-values are two-sided.

### Weekly novelty check

| Week | Control orders per assigned user | Free-delivery orders per assigned user | Lift |
|---|---:|---:|---:|
| 2026-09-28/2026-10-04 | 0.0794 | 0.1084 | 36.57% |
| 2026-10-05/2026-10-11 | 0.0789 | 0.1003 | 27.19% |
| 2026-10-12/2026-10-18 | 0.0851 | 0.0954 | 12.05% |
| 2026-10-19/2026-10-25 | 0.0790 | 0.0904 | 14.42% |
| 2026-10-26/2026-11-01 | 0.0801 | 0.0883 | 10.19% |
| 2026-11-02/2026-11-08 | 0.0815 | 0.0917 | 12.51% |
| 2026-11-09/2026-11-15 | 0.0819 | 0.0880 | 7.47% |
| 2026-11-16/2026-11-22 | 0.0843 | 0.0842 | -0.03% |

Lift was 36.57% in the first week and averaged 6.65% over the last three observed weeks. This pattern is consistent with novelty fading, but weekly estimates are noisy.

## AI judgment

AI built the analysis code and this report. The numerical results are calculated by the project code from the supplied files.
## How I checked it:

 "I matched the dashboard's night margin and order count with the script output."

## Where AI was wrong:

 "Codex's first dashboard had date and night-hour filters, but the task needed hour band, week and experiment group filters. I asked it to fix this."
TO BE WRITTEN BY ME
