# C6-A CPU benchmark reconciliation

The two existing benchmark series are not comparable as absolute latency
claims.

| Series | Shape | Threads/runtime | Warm-up / repeats | Timing details | Baseline / C6 10-step |
| --- | --- | --- | --- | --- | --- |
| Earlier prototype investigation | 32x36 | unspecified | 2 / 10 | `inference_mode`, prototype classes, no tracemalloc | 23.23 / 28.34 ms |
| C6 verification report | 33x33 | PyTorch 2.15.0+cpu, 20 threads | 5 / 30 | `no_grad`, `tracemalloc` active during samples | 104.610 / 146.335 ms |
| Independent matched rerun | 32x36 | GPU-venv PyTorch runtime, 20 threads | 5 / 30 | `inference_mode`, model-only autoregressive rollout | 23.183 / 30.482 ms |

The implementation report's own script fixes 33x33 and holds `tracemalloc`
through the sampled region.  The prior investigation used 32x36, a different
prototype implementation, fewer samples, and did not specify threads.  Shape,
thread pools, PyTorch build, tracing allocation hooks, warm-up/repetition, and
model class differ; the 104/146 ms figures must not be described as a
regression from 23/28 ms.

The independent rerun was read-only and used random seed 123, `[1,3,6,32,36]`
history, `[1,2,32,36]` static, `[1,2]` phase, 20 CPU threads, 5 warm-ups, 30
samples, `eval()` plus `torch.inference_mode()`, and a complete ten-step
autoregressive history update per sample.  Mean/p95 were C3 **23.183/27.195
ms** and C6 **30.482/35.990 ms**.  This is a 31.5% mean model-only overhead in
this environment, still far below the five-second service constraint; it is
not an end-to-end service latency result.

## Required reproducible benchmark

Publish a version-controlled benchmark which fixes: CPU model and OS, Python
and PyTorch version, `torch.set_num_threads(N)` and inter-op threads, 32x36
shape, dtype, seed, static/history/phase generation, architecture source,
five warm-ups, at least 30 repeats, eval plus inference mode, and a ten-step
autoregressive loop.  Time only the full rollout boundary with
`perf_counter_ns`; measure allocation separately, never while timing.  Report
raw samples, mean, median, p95, min/max, thread count, and commit/hash.  Run
C3 and C6 alternately in the same process and repeat the full series in a
fresh process.  Once loader integration exists, also report end-to-end
`load_engine`-excluded request/rollout latency separately from model-only
latency.
