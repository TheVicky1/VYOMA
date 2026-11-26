# C6-A Independent Architecture Review

## Recommendation: accept with conditions

C6-A is a scientifically defensible **single architecture experiment**, not an established remedy. The current model has measurable local concentration of sensitivity and unresolved negative Day-8/10 temperature skill, so broader context is a plausible hypothesis. It must not be presented as a proven explanation for precipitation behavior or shock dynamics.

## Verified facts

- Baseline graph is stem 22→48, four two-convolution residual blocks, and 48→6 head: ten 3×3 stride-one convolutions and 179,286 trainable parameters.
- Baseline theoretical receptive field is 21×21 (radius 10). The recorded Jacobian measurement at one central Day-1 tp output has 50% sensitivity by Chebyshev radius 3 and 90% by radius 5 for C3-A.
- The proposal is fully specified in the prototype: every first residual convolution becomes two parallel 48→24 convolutions, local d=1 and wide d=3, concatenated to 48 channels, then ChannelLayerNorm, GELU, existing 48→48 fusion convolution, ChannelLayerNorm, and residual GELU.
- Existing evidence shows association between Bay tp differences and TCWV/wind differences. It does not identify physical causal direction and does not prove a receptive-field cause.

## Independent architecture assessment

Parameter parity is exact. A baseline block contains two 48×48×3×3 convolutions plus biases and two 48-channel layer norms. C6-A replaces only the first with two 48×24×3×3 convolutions; their weights and biases sum exactly to the original first convolution. Fusion is the unchanged second 48→48 convolution. Each block remains 41,760 parameters; total remains 179,286.

For receptive field, the local path adds radius 2 per residual block (d=1 branch plus fusion), reproducing 21×21. The wide path adds radius 4 per block (d=3 branch plus d=1 fusion). With stem and head each adding radius 1, the longest path has radius 1 + 4×4 + 1 = 18, hence 37×37. This is a theoretical support bound, not evidence that trained sensitivity will use it.

Dilation 3 samples 3-degree-spaced neighbours, approximately 330 km at the equator and latitude-dependent in longitude. It is reasonable on a 32×36 one-degree grid as a controlled regional-context branch, but risks sparse gridding and replicated-edge overuse. The d=1 branch retains local coverage; it does not remove the need to inspect boundary and checkerboard-like sensitivity after training.

The untrained CPU prototype mean of 28.34 ms for a 10-step rollout is about 22% slower than 23.23 ms baseline, but remains far below the 5 s operational limit. It is not a server-level runtime result and must be repeated with trained artifacts, engine loading, and official server conditions.

## Competing explanations not resolved

Loss allocation, free-running compounding error, inadequate rare-rain sampling, normalization, C3-A capacity, replicate padding, and unobserved multiscale atmospheric dynamics can all explain portions of the current forecast/shock behavior. C5-A demonstrates that loss weighting creates t2m/rain trade-offs; it does not isolate receptive field. The one-input, one-channel ERF probe supports a hypothesis but cannot establish an architecture limitation across seasons, channels, leads, or boundaries.

## Required clarification for implementation owner

Implement exactly the topology above. Keep MonsoonResCNN intact. The C6 manifest must name the new architecture so the engine can instantiate it intentionally; current engine loading is hard-coded to MonsoonResCNN and cannot load a different state dict without an explicitly reviewed compatibility change. That loader/configuration change is part of C6 implementation scope and must not silently alter C3-A inference.

