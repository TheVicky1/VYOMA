# Receiving Vicky's promoted model safely

Do not replace active files while training is still writing them or the official server is running. No PR, push, merge or automatic model promotion is part of this cleanup.

## Deliver one complete, stable bundle

Vicky should supply a separate staging directory with repository-relative layout:

```text
candidate/
  artifacts/manifest.json
  artifacts/static.npz
  artifacts/transforms.json
  checkpoints/model.pt
  demo_inputs/sample_initial_state.json
  reports/science/<candidate>_val_benchmark.json
  reports/science/<candidate>_shock_benchmark.json
```

Actual artifact filenames/relative paths are defined by the manifest, not assumed from the example. All referenced files must stay within the bundle. Include the trained checkpoint bytes, model architecture metadata, matching transformation version, static fields, physical demo input and checkpoint-matched reports. No LFS pointers, symlinks, partial files or report/checkpoint mixtures. Vicky should confirm writing is finished and explicitly identify the candidate he recommends promoting, with known failures/negative skill disclosed.

## Preflight without changing the active model

Use the tested Python environment and an output path outside the candidate:

```sh
python scripts/platform/check_model_handoff.py --bundle-root /tmp/monsoon-candidate --output /tmp/candidate-preflight-001.json
```

The command checks metadata, hashes, containment, real weights, scientific report identity/counts, and genuine CPU inference at 1/10/14 days using our current trusted engine code. It checks exact zero shock, nonzero response, input immutability and request isolation, then rechecks file hashes for changes during execution. It writes a new evidence file and exits nonzero on failure. It never copies, promotes, edits or imports Python code from the incoming directory. This is integration preflight, not scientific qualification, proof of source authenticity, or constrained Linux acceptance. Use a separate stable directory; concurrent mutation during individual reads cannot be treated as a trusted delivery protocol.

If the candidate requires engine/model source changes, Vicky must provide those through the agreed source workflow. Do not bypass architecture or transformation checks, patch weights, relax physical validation or load a development fallback to get a pass.

## Promote only after both owners review

1. Review the source changes and all science results with Vicky. Preserve the old complete bundle and its identity outside the release tree for rollback.
2. Stop the dashboard and official engine. Replace the complete compatible artifact/demo/report set together while services are stopped; do not combine old transforms/static fields/reports with new weights. No hot checkpoint swap.
3. Start fresh processes and initialize fresh product contexts. Old scenario bundles/results may be incompatible and must be rejected rather than relabelled.
4. Run consolidated acceptance using a new external evidence directory and the exact pinned official tools. Verify the resulting model hash in the official server, product adapter, reports and manifest. Rerun browser workflows, replay compatibility and model-change rejection.
5. Run the final constrained Linux rehearsal and scientific review on the promoted bundle. Regenerate the two-page brief and screenshots for that checkpoint; an earlier draft must not certify a new model.
6. Only after an explicit later instruction should we proceed with PR/release actions. This cleanup leaves changes local.

## Deliberately retained material

Tests/explicit development fixtures, historical scientific candidates and offline asset-authoring scripts are not production fallback or automatically dead code. Do not delete another owner's research/candidates or original assets to make the tree smaller. The required release inventory controls what is needed at runtime. Cache/install directories are ignored separately, without hiding incoming checkpoints, manifests or reports.
