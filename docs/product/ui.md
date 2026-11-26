# Judge-facing offline simulator workflow

The simulator is served at `/` by `python -m dashboard.serve_dashboard` (default http://127.0.0.1:8080), connected over loopback HTTP to the genuine official engine. The independent marketing site is outside this workflow. The UI uses local HTML/CSS/JavaScript, system fonts and bundled geographic data; no remote tiles or frontend framework installation is needed.

## Navigation and first use

The header exposes Explore India, Compare worlds, Regional impact and Model evidence. The page presents one primary first action: Load sample forecast. It does not render empty black grids. India and neighbouring country outlines appear immediately as geographic reference, and missing forecasts have explicit empty-state guidance.

1. Load the historical sample, or open Your data & replay for JSON/NetCDF input. Forecast length1–14 applies on input load; changing the length does not relabel an existing rollout. Source/dates remain visible and phase/model/context details are collapsed.
2. Explore the six genuine output layers on India. Original, What-if and Difference are explicit map modes. The daily slider, previous/next buttons and Play/Pause use actual cached forecast frames; playback makes no new predictions or fabricated interpolation.
3. Select a Bay, Arabian, null or custom intervention and Run what-if. Custom bounds/physical units are disclosed; the inspected impact region is separate from the intervention region. Saved scenario slots A/B/C preserve independent branches. Names, revision/run identity, forced rerun and reset remain available under secondary controls.
4. Click the main geographic map or choose a named location. This selects a centre-snapped model-grid box, not a city/state boundary. Choose1,3×3 or5×5 cells. The explicit box outline, coordinates, actual cell count and regional mean rainfall are displayed. Keyboard arrows move the selected grid cell; Enter computes its impact.
5. Compare worlds displays original/alternate/difference geographic maps, shared absolute scales and a symmetric difference scale. Variable/day controls stay synchronized with Explore. Saved intervention geometry is a dashed amber rectangle; the inspected region is a solid rectangle. Display conversion is K→°C for absolute temperature and Pa→hPa for absolute/difference pressure, exactly once.
6. Regional impact displays the selected area's original and what-if accumulation, signed/percentage changes, actual daily curves and accessible numeric table. Rainfall metrics, streaks, temperature exposure and optional soil proxy come from the existing product API. Source limitations and assumptions remain visible. Zero-baseline percentage stays undefined.
7. Model evidence presents a readable six-channel recorded validation table and expandable training/rain/structure/shock details. It remains checkpoint-matched and separate from live sensitivity. Negative skill and producer-note warnings are displayed; no ensemble uncertainty or live RMSE is invented.
8. Export/import through the data dialog. Import verifies compatibility and recomputes Original; saved alternates rerun explicitly. Clear workspace has a confirmation dialog and clears all displayed data while keeping geographic reference.

## Geographic selection and state integrity

Map projection covers model cell edges65–101°E /6–38°N. Clicks resolve to `col=floor(lon-65)`, `row=floor(lat-6)` clamped to the actual36×32 grid. Region edges are integer degrees around selected cell centres. The same bounds go to `/api/impact/rainfall`; the backend selects actual model cell centres and cosine-latitude weights. Named locations are navigation coordinates; the selected centre/bounds are always shown rather than claiming a precise municipal forecast. Boxes may contain land/ocean and are clipped at the model domain.

Selection changes clear prior impact numbers before requesting new aggregation. Failure leaves no old region's numbers under a new label. Forecast context/run checks prevent using a response for another input. New input clears cached alternate results. Inputs, replay and scenario operations retain backend validation/admission limits. Playback pauses for operations and stops on non-map views or after the final day. Multiple simultaneous mutations can return a controlled busy response; the UI never automatically duplicates inference.

The UI is responsive. On narrow screens the map remains first and a What-if setup button opens the same controls in a native modal dialog. Desktop retains a compact setup sidebar. Native dialogs, visible keyboard focus, named controls, a focus-only skip link, numeric tables, status announcements and reduced-motion styling support non-pointer navigation. No PR or scientific model modification is part of this UI change.

## Evidence and scope

`tests/e2e/audit_repairs.cjs` exercises real map pointer selection, exact API bounds, independent regional aggregation, simulated regional-error clearing, keyboard selection, actual model playback, single-conversion pressure differences, synchronized comparison, null equality, custom preview/live execution, multiple slots, replay/rerun, uploads/error recovery, recorded evidence and mobile dialog/overflow behaviour. Its optional engine fault injection targets only the engine started by the test runner. `scripts/platform/check_browser.py` runs this with genuine services and saves screenshots/logs.

Natural Earth source/terms/hash are in `dashboard/static/data/README.md` and the bundled GeoJSON. Country outlines are orientation, not authoritative borders or administrative-resolution modelling. The climate product remains deterministic, local and in-memory; it is not a live weather feed or an authenticated public multi-user service.
