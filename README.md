# Automated Test & Report Pipeline

**Synthetic data and simulation replay.** Across 15 paired readings, two channels had perfect correlation and a 12 mV offset. The offline pipeline checks 120 synthetic readings and separately replays 180 simulated samples.

[Visual case study](https://soramax.xyz/hardware/autotest/) · [Reproduce](#reproduce) · [Results](#results) · [All hardware projects](https://soramax.xyz/hardware/)

[![Two CSV inputs pass through voltage screening and produce HTML, Excel and JSON reports.](docs/images/pipeline.svg)](docs/images/pipeline.svg)

*The two input sets use the same limits while keeping their source labels and test histories separate.*

## Can two channels track perfectly and still disagree?

A meter and an ADC can move together even when one reads high. In the synthetic A dataset, both channels share the same fluctuations. Subtracting the mean removes the offset, so Pearson correlation reaches 1. Comparing the paired readings directly reveals a consistent 12 mV difference outside the ±5 mV review band.

Follow a record through [validation and decisions](lab/core.py), [screening limits](config/rules.json) and [report generation](lab/reporting.py). Separate run IDs keep a later pass from erasing an earlier failure.

The pipeline checks each reading against the limits, flags uncertainty near a boundary and preserves the initial decision after a retest. In the HTML Readings table, run B-1-3 shows the ADC at 4.810 V on sample 3. Its paired meter reading was 4.960 V. Device B passed a full retest, but its initial failure stays in the summary.

## Results

The synthetic set uses three loads and five repeats per channel. The replay samples the modeled connector every 4.1 µs starting at 300 µs. Reports apply the 4.850–5.150 V range and a 5 mV guard.

| Report location | Input | Decision |
| --- | --- | --- |
| Readings · B-1-3 | ADC #3, 4.810 V | Fail |
| Summary · B | Complete retest | Pass on retest |
| Readings · C-1-3 | DMM #1, 4.851 V | Review |
| Replay · A, 10.8 V | #1, 0.1 A, 5.00906 V | Pass |

[Synthetic readings](data/synthetic.csv) · [Replay](data/simulation.csv) · [Full windows](data/steady.csv)

A separate replay imported 20 samples from each of nine steady-state windows in the buck converter study. The largest absolute difference between a sampled mean and its full-window mean was 3.91 µV. Sparse sampling still missed ripple peaks.

The replay is a local snapshot of the [buck converter study](https://github.com/Max-Sora/buck-converter-pcb). Both inputs are bundled.

[![Fifteen ADC minus meter differences for device A at three loads, all 12 mV above zero.](docs/images/offset.svg)](docs/images/offset.svg)

*Each dot is one pair. All fifteen sit above the green review band, even though the readings move together.*

[![Selected Readings columns show the ADC failure and the passing meter value for B-1-3.](docs/images/synthetic-1600.webp)](docs/images/synthetic-1600.webp)

*The ADC missed the 4.850 V floor by 40 mV. The report retains the original failure.*

[![The first three passing simulation samples in the Readings table for 10.8 V input and 0.1 A load.](docs/images/simulation-1600.webp)](docs/images/simulation-1600.webp)

*Sample 1 passed at 5.00906 V. These rows come from the buck simulation and contain no meter readings.*

## Reproduce

Expect two workbook readback checks and a nine-window comparison. Open **outputs/synthetic/index.html** at Readings and **outputs/simulation/index.html** for the replay. Each directory also contains screen.xlsx and results.json. The report excerpts below are fixed captures of selected columns.

From the repository root, use an activated Python 3.11.9 environment and Node.js 24.22.0.

~~~sh
python -m pip install -r requirements.txt
python verify.py
node figures.mjs
~~~

[Verification](verify.py) prints results to the terminal. The [plot script](figures.mjs) rebuilds the SVG figures in [docs/images](docs/images).

## What remains open

Offline Python screening with independent synthetic and simulation inputs. No instrument was connected or calibrated.

Keep the full waveforms for ripple checks. Before using the pipeline on hardware, characterize fixture offsets and validate the uncertainty budget against a calibrated reference.
