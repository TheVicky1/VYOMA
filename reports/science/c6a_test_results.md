# C6-A Technical Verification & Benchmark Results

All dynamic measurements below are **untrained random-initialization** checks. No C6-A training was performed, and the sealed `2020-2021` test split was not accessed.

## 1. Automated Test Suite (`tests/science/test_c6a_architecture.py`)
- **11 passed in 1.94s** (`..\monsoon-venv\Scripts\python.exe -m pytest tests\science\test_c6a_architecture.py -v`):
  - I/O contract & finite outputs for batch sizes `1`, `2`, `4` (`[B, 3, 6, 33, 33]`, `[B, 2, 33, 33]`, `[B, 2]` -> `[B, 6, 33, 33]`).
  - Input validation errors for wrong tensor ranks/channel counts and odd hidden channels.
  - Exact parameter parity: `179,286 == 179,286` (`+0.0%`).
  - Empirical `37x37` (radius `18`) receptive field support on a `45x45` grid (`diff > 0` at radius `15` and `18`, identically `0.0` at radius `19`).
  - Finite, non-zero gradients across all parameters, including all 4 `branch_local`, `branch_large`, and `conv2` layers.
  - Determinism in `eval()` mode (`max_diff == 0.0`).
  - Replicate padding preserved on all 14 `Conv2d` layers; constant spatial input yields spatially constant output (`std < 1e-6`).
  - Strict C3-A checkpoint load raises `RuntimeError` as expected.
  - 10-step autoregressive rollout loop produces finite `[1, 6, 33, 33]` tensors.

## 2. Untrained Diagnostics (`reports/science/c6a_architecture_metrics.json`)
- **Border vs. Interior RMS ratio (3-cell border, untrained):** `1.0212` (C6-A) vs `1.0117` (baseline).
- **High-frequency / total energy ratio (untrained):** `2.1098` (C6-A) vs `1.1985` (baseline). Because `d=3` untrained kernels introduce more high-frequency variance prior to training, post-training V4 qualification should verify spatial smoothness and absence of gridding artifacts.

## 3. CPU Latency & Memory Benchmark (`reports/science/c6a_cpu_benchmark.json`)
Environment: `torch 2.15.0+cpu`, `torch_num_threads = 20`, input `[1, 3, 6, 33, 33]`, `warmup = 5`, `repeats = 30`.

| Benchmark | Baseline (`MonsoonResCNN`) | C6-A (`MultiScaleBranchResCNN`) |
|---|---:|---:|
| 1-step mean (ms) | 3.381 | 3.379 |
| 1-step p95 (ms) | 4.193 | 4.543 |
| 1-step peak tracemalloc (KB) | 3.70 | 2.78 |
| 10-step rollout mean (ms) | 104.610 | 146.335 |
| 10-step rollout p95 (ms) | 125.717 | 165.173 |
| 10-step peak tracemalloc (KB) | 3.14 | 2.85 |

