# commitwise

Cloud providers give a large discount if you promise to pay for a fixed amount for one or three years. The usual advice looks at recent use and names one size, without saying how likely that size is to lose money.

![The demo page](demo/screenshot.png)

## Quick start

```sh
uv run commitwise demo                        # offline, one to three minutes, writes demo/index.html
uv run commitwise plan use.csv --rate 0.62    # your own use: one row per hour, last column is the use
uv run commitwise plan use.csv --rate 0.62 --change 90:0.5:0.7
```

The last line adds a planned change: from day 90, use halves, with a chance of 70%.

## How it works

1. It describes your history with four numbers: size, hourly swing, change over time, and change from day to day.
2. It finds the 200 most similar histories among 2,671 real subscriptions, and takes what happened to each of them next.
3. It applies those 200 futures to your last week, and adds any planned change.
4. For each size it works out the saving in every future. You see the average, the bad cases and the odds of a loss.

No language model is used.

## Results

1,109 subscriptions were kept apart. The size was chosen after 10 days and judged on the next 20, at 62% of the normal price.

| Way to choose | Average saving | Lost money | Worst 5 in 100 |
|---|---|---|---|
| Usual advice: best size for the past | 33.1% | 3.5% | -10.3% |
| **Commitwise** | **33.2%** | **3.0%** | **-8.0%** |
| Commitwise, careful | 32.9% | 2.3% | -8.2% |
| Lowest hour | 32.6% | 1.9% | -7.5% |
| Perfect hindsight | 35.2% | 0.0% | 5.6% |

- **The average saving is not clearly better.** The gain is 0.11 points, with a 95% range of -0.05 to 0.26.
- **The worst cases are better than with the usual advice**, by 0.8 to 4.1 points. The simple "lowest hour" rule avoids losses even better, and saves a little less.
- **The odds are roughly right.** Where we said 0.5%, 1.3% lost money. Where we said 3.5%, 2.9% did. In a small group of 24, we said 13.5% and 29.2% did.

The method was fixed on a separate design set before the first look at these results. After that look we corrected one rounding slip in the "best size for the past" and "hindsight" rules. No saving or loss figure for commitwise changed.

## Limits

- **A year was not tested.** The data covers 30 days. Longer plans join short futures end to end. We checked that by joining 10-day pieces into 20 days (said 3.1%, happened 3.5%), and no further.
- All use comes from Microsoft's own teams in one region in 2019. Three in four subscriptions hardly move.
- Ten days of history cannot show a season.
- Subscriptions with fewer than 8 cores, or an idle day in the week before the decision, are left out.
- It handles one pool of capacity and one price. It does not choose between machine families or terms.
- This is not financial advice.

## Measure again

```sh
uv run pytest
uv run commitwise evaluate
# From the original table (438 MB):
mkdir -p data && curl -L -o data/vmtable.csv.gz https://github.com/Azure/AzurePublicDataset/releases/download/dataset-v2/trace_data_vmtable_vmtable.csv.gz
uv run python scripts/prepare.py data/vmtable.csv.gz
uv run python scripts/prices.py
```

## Data

[Azure Public Dataset](https://github.com/Azure/AzurePublicDataset) V2, CC BY 4.0, added up by hour. Details are in [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
