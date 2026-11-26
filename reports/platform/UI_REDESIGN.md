# Judge-facing simulator UI redesign — 27 November 2026

User request: replace the difficult technical dashboard with a polished, understandable workflow, visible India geography and click-to-inspect regional monsoon effects. This implements the missing geographic interaction; the earlier screen had only raster grids/coordinate controls. No scientific model or official/product API signature changed. No PR/commit/push was performed.

## Delivered

- A complete replacement UI under dashboard/static: local index.html, explorer.css, explorer.js and bundled geographic data. Light, high-contrast visual hierarchy, compact setup, source/date visibility, one clear first action and explicit empty states; no empty black panels or permanently visible raw configuration wall.
- Four navigation destinations: Explore India, Compare worlds, Regional impact and Model evidence. Navigation preserves the run/region, scrolls to the destination heading and communicates active state. Desktop primary what-if action is visible at1440×900; mobile map stays first with native setup dialog, not a long stacked controls page.
- Country/coastline orientation for India and eight neighbours from pinned public-domain Natural Earth data, bundled offline. City navigation points and geographic labels. No external tiles, fonts, images or scripts are needed. All forecast grids remain the actual32×36 one-degree arrays; no data interpolation/downscaling or administrative-resolution claim.
- Actual map-click selection, named location jump,1/3×3/5×5-cell sizes, clipped domain bounds, visible selection box, cell-centre coordinates and cell count. Arrow-key selection and Enter offer a keyboard alternative. Country polygons are reference only; selected model boxes may include land/ocean.
- Clicking a region calls existing /api/impact/rainfall with exactly the selected bounds. The regional summary, original/alternate cumulative rainfall, signed/percentage changes, daily curve/table and optional soil proxy use backend calculations. Old impact values clear before new-region requests; failed requests cannot leave another region's numbers under the new label.
- Original/what-if/difference map modes plus synchronized side-by-side geographic comparison. Explicit physical-unit legends, shared absolute scales, symmetric difference scale, saved intervention dashed box distinct from inspected-area solid box, optional normalized wind directions, point hover values and forecast dates.
- Daily slider/step buttons and explicit Play/Pause over genuine cached model frames. Playback performs no additional inference, artificial advection or temporal interpolation, pauses for operations, stops after the last day and stops outside map/comparison views.
- All previous product workflows preserved behind clearer controls: sample, JSON/NetCDF upload,1–14 horizon, preset/null/custom intervention, tensor preview, three alternate slots, names/revisions/forced rerun/reset, exact replay export/import, context clearing with confirmation and checkpoint-matched scientific evidence.
- Readable evidence table and expandable diagnostics; model identity and technical provenance are secondary information. No fake accuracy, uncertainty, weather values or new forecast implementation.

## Corrected display issue

The old pressure-difference renderer converted Pa to hPa twice through its subtraction/render helpers. New subtraction is raw physical arithmetic and the geographic painter converts exactly once. Browser acceptance independently computes max(abs(alternate.msl - prime.msl))/100 and verifies the displayed hPa scale. Model and API tensors were not changed.

## Verification

Final genuine-server Chrome run: reports/platform/ui-redesign-20261127/browser_repair_test.txt. All checks pass:

- Offline India feature and usable pre-forecast geographic view.
- Real pointer click near Mumbai resolves to18–21°N /71–74°E, and the same bounds reach the backend.
- Independent nine-cell cosine-latitude weighted rainfall accumulation matches the displayed backend result to3-decimal presentation precision.
- Synthetic503 regional failure clears values; choosing another region recovers.
- Keyboard region selection, real forecast playback, all six layers, synchronized comparison/day controls and single-conversion pressure differences.
- Genuine preset/custom inference, exact null-shock equality, independent scenario slots, preview, replay/imported rerun, JSON upload and invalid-upload recovery.
- Recorded evidence table, actual upstream engine termination clears obsolete alternate/impact state, no uncaught page errors and no external browser requests. Fault injection only stops the temporary engine owned by the test runner.
- Mobile390×844 has no horizontal document overflow, setup dialog opens/closes and the map remains available. Desktop/mobile loaded/empty/comparison/impact/dialog screenshots were captured and visually reviewed. Desktop1440×900 primary action visibility was explicitly checked.

Platform regression suite:104 passed,2 warnings,12 subtests passed. Root Ruff, source whitespace, JavaScript syntax and bundled geography JSON checks pass. This targeted UI change did not rerun training or claim constrained Linux acceptance. The required-file manifest includes all new UI assets.

## Honest scope

The selected region is a model-grid box, not an official municipal/district/state boundary. Names are navigation aids. Rainfall is a regional daily mean; impacts are illustrative model-conditioned sensitivity, not flood depth, crop yield or official warnings. A responsive map/playback does not improve the learned model's forecast accuracy or prove causality. Scientific candidate selection, C3-A weights/metadata and known longer-lead weaknesses are preserved.

Local preview: http://127.0.0.1:8080. The existing genuine engine remains on loopback port8000. Static assets are served directly; refresh the browser to load the redesigned UI. The independent marketing site was not changed by this redesign.
