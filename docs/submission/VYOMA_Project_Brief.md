# VYOMA

**Offline Monsoon Forecasting and Scenario Simulation**

**Track 2 | Harshita Gupta and Vicky**  
**Repository:** https://github.com/TheVicky1/DevForge

[Editable Google Doc](https://docs.google.com/document/d/1fYWyQUnEi0QHYiXYv00G8wATmLFBoIQnJ1d5dYBu--A/edit) · [Repository PDF](VYOMA_Brief.pdf)

This Markdown preserves the copy-paste brief text. The linked Google Doc is the editable source; the repository PDF was generated separately and is not a fresh export of that document.

## 1. Project Overview

VYOMA lets users explore how changes in weather conditions affect the modelled monsoon over India. Starting with three observed days, it generates a daily forecast, repeats the forecast with a selected change, and displays the difference. The system combines a trained weather model with an interactive regional explorer and runs entirely offline on CPU.

## 2. User Workflow and Features

**Load weather → Select a region → Run a forecast → Change a condition → Compare results**

Users can load the bundled historical sample or upload compatible weather data, click a region of India, and inspect its forecast. The simulator provides:

- Original, changed and difference maps across six weather variables.
- Daily forecast playback and area-weighted regional rainfall summaries.
- Preset and custom weather changes with multiple saved scenarios.
- Replay export containing inputs and model identity; import recomputes results.
- Satellite, terrain and climate-zone reference layers for geographic context.

## 3. System Architecture

**Weather inputs → Validation and normalisation → Daily forecast model → Physical weather fields → Maps and regional rainfall**

**Frontend:** The local dashboard handles map navigation, region selection, scenario controls, forecast comparison and rainfall summaries.

**Backend:** Python validates requests and invokes the same inference engine for original and changed forecasts. The submission API exposes **POST `/health`** for readiness and **POST `/simulate`** for forecasting.

**Forecast engine:** Bundled weights, normalisation parameters, land-sea mask and terrain height support deterministic inference. The model predicts one day, adds that prediction to the next three-day input window, and repeats for the requested horizon. Outputs return in physical units.

## 4. Model and Data

The submitted **MonsoonResCNN-1.0.0, checkpoint C3-A**, is a residual convolutional network with 48 hidden channels and four blocks. It uses recent weather, static geography and seasonal phase to learn the next-day transition.

- **Weather fields:** Temperature, rainfall, east and north 10 m wind, surface pressure and column moisture.
- **Input and output:** Three observed days; 1–14 daily forecast steps.
- **Coverage:** A 32 × 36 grid at 1° spacing over India and surrounding areas.
- **Data split:** Training 2005–2017; validation 2018–2019; sealed test 2020–2021.

Windows stay within their partition. Normalisation uses training data, including a log transform for rainfall. The sealed test was not evaluated in this audit.

## 5. Scenario Simulation

Both forecasts begin with identical observed weather. A selected change is applied **once to the final observed day**, after which the model predicts its response.

**Bay warming** adds 3 K to air temperature and 15% to column moisture. **Arabian Sea wind weakening** reduces winds by 40%. Custom regional changes use the same engine.

The resulting difference represents the model’s response to the changed input. A zero-change scenario reproduced the original forecast exactly across **718/718 validation windows**.

## 6. Validation and Offline Performance

| Check | Recorded result |
|---|---|
| Forecast quality | At day 4, all six fields beat persistence. Error reductions against the better of persistence and seasonal climatology range from **2.29% to 11.23%**; rainfall improves by **3.44%**. |
| Scenario response | Bay warming spreads outward in **707/718** validation windows; Arabian wind weakening does so in **55/718**, indicating a propagation weakness. All shock outputs pass physical validity checks. |
| Offline execution | Linux rehearsal with **4 CPUs, 6 GB RAM cap, no GPU, no network and a read-only repository**. |
| Speed and memory | Slowest of 11 ten-day HTTP calls: **0.388 seconds**. Peak container memory: **934 MiB**. |
| Verification | Official API validator passed; repository scanner **15/15**. **213 tests passed**, two skipped, and 12 subtests passed. Browser checks covered inference, maps, scenarios, uploads and replay. |

Run the submission with **`python serve.py --port 8000`**. Model weights and runtime assets are included in the public repository; inference requires no downloads. The Linux rehearsal used x86 emulation on Apple Silicon, so judge-hardware timing remains unmeasured.

## 7. Scope and Limitations

VYOMA supports regional weather comparisons at roughly 100 km resolution. Detailed basemaps improve navigation without increasing forecast resolution. Day-8 temperature, rainfall and moisture fall below the stronger baseline; rainfall can lose spatial structure, and some scenario responses exceed the stability threshold. Hidden-test performance remains unmeasured.

Flood depth, dam inflow and crop yield are outside the model’s scope. Soil and sector indicators are illustrative summaries rather than separately trained impact models.

**Evidence:** `reports/science/c3a_val_benchmark.json`, `c3a_shock_benchmark.json`, and `reports/platform/track2-guidelines-20261127/`.  
**Code licence:** MIT. **Map references:** NASA Earth Observatory, Natural Earth and Beck et al. (2023).
