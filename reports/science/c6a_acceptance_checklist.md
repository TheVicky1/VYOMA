# C6-A Gate 1 Implementation Acceptance Checklist

- [ ] Topology exactly matches two 48→24 parallel first-convolution branches (d=1 and d=3), concatenate, ChannelLayerNorm, GELU, 48→48 fuse, ChannelLayerNorm, residual GELU.
- [ ] MonsoonResCNN source and C3-A/C5-A artifacts remain unchanged.
- [ ] Input [B,3,6,32,36], static [2 or B,2,32,36], phase [B,2], and output [B,6,32,36] contracts are preserved.
- [ ] Channel ordering and residual addition to the last normalized history frame are preserved.
- [ ] Exact parameter count is 179,286, independently asserted in a test.
- [ ] Theoretical local-path RF is 21×21 and wide-path maximum RF is 37×37, asserted from source topology.
- [ ] Both branches receive finite nonzero gradients on a representative loss.
- [ ] d=3 padding is replicate padding 3; no periodic wraparound occurs at either longitude edge.
- [ ] Boundary regression probes cover at least corners and cells within three grid cells of all edges.
- [ ] Deterministic CPU forward and 1/10/14-step inference pass existing physical checks.
- [ ] New manifest/loader dispatch is explicit by architecture name and preserves existing C3-A loader behavior byte-for-byte.
- [ ] Candidate checkpoint/static/transforms hashes are verified before load.
- [ ] CPU 10-step rollout latency is measured after training; server-level readiness/request timing is measured separately.
- [ ] Existing science tests pass without weakening.
- [ ] No sealed-test data, training, or production-default change occurs during Gate 1.

