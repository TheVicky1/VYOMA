# Offline map surface upgrade — 27 November 2026

The main explorer and all three comparison maps now share a NASA Blue Marble surface, optional Natural Earth terrain relief, and an optional historical Köppen–Geiger climate overlay. The visible surface is selectable from Explore India. Weather opacity is adjustable from 0–100%; it changes painting only. Source attribution is visible on the map and in Your data & replay → Map sources.

Assets: NASA and terrain crops are 2160 × 1920 pixels. The historical climate-class crop is 4320 × 3840 pixels. Detailed Natural Earth 1:10m boundaries replace the old 1:110m outlines. Canvas backing resolution adapts to the display and device pixel ratio, with a 2880-pixel width cap. Country paths are cached per canvas and size. All assets are local; no runtime tile service, token, CDN or external imagery request is required. See dashboard/static/data/README.md and reference-layers.json for sources, transformations, citations, licenses and original/output hashes.

Scientific separation: NASA imagery is a static composite, not live imagery. Climate zones represent 1991–2020 historical averages, not model predictions or changes produced by an intervention. Numeric classes are rendered with nearest-neighbour sampling and grouped into five climate families. Model output remains the original 32 × 36 one-degree grid. No image or classification is passed into inference or used to alter rainfall/impact calculations. Zero weather opacity exposes the reference surface without deleting the forecast.

A pre-existing alignment issue was corrected: the main canvas now physically fits its 36:32 geographic aspect ratio in its container. This avoids object-fit letterboxing making the apparent location differ from the clickable latitude/longitude. Selection, keyboard navigation, bounding boxes and regional aggregation retain the same geographic edges and model indices.

Verification completed:

- Genuine engine + product Chrome acceptance suite passed. Transcript: /tmp/vyoma-surface-final-check/browser_repair_test.txt.
- New checks cover all three loaded references and their dimensions, climate legend/period, surface switching, weather opacity, preservation of model values and canvas/click aspect alignment.
- Existing tests passed for real map selection, independently calculated regional rainfall, preset/custom live inference, zero-shock equality, replay, uploads, synchronized channels/days, playback, API failure recovery and mobile navigation.
- No browser errors or external browser requests.
- Retina visual inspection of satellite, relief and climate views; mobile 390-pixel check passed without horizontal overflow. Screenshots: /tmp/vyoma-surface-satellite.png, /tmp/vyoma-surface-relief.png, /tmp/vyoma-surface-climate.png, /tmp/vyoma-surface-mobile.png.
- All four asset hashes matched the manifest. Map builder Ruff check passed; frontend and browser-test JavaScript syntax checks passed.
- Existing simulator URL http://127.0.0.1:8080/ returned HTTP 200.

No model, training pipeline, engine contract or PR was changed by this work. This verification does not replace the separate constrained Linux/container rehearsal.

## Full-panel fit and zoom follow-up

The main map now fills the entire panel with a geographically correct camera rather than a letterboxed fixed-aspect canvas. A separate 3420 × 2025 offline NASA surroundings crop supplies imagery outside the weather-grid rectangle. Forecast cells are painted only within their original geographic extent. Clicks outside that extent are rejected, and hover does not show edge-cell values there.

Added + / − buttons (1–8×), a displayed zoom level, Fit India reset, and pointer dragging when zoomed. Dragging does not select another region. Inverse projection is shared by hover/click; imagery, climate classes, outlines, forecast cells and selection boxes use the same forward projection. Named/keyboard selections outside a zoomed viewport bring the selected point back into view. Comparison maps retain their shared original model extent.

Live Chrome acceptance passed at /tmp/vyoma-zoom-check/browser_repair_test.txt, including zoomed Mumbai selection with the expected model bounds, pan without selection, zoom out/reset, outside-domain rejection and independently calculated regional rainfall. Visual checks at 1440, 1024, 760 and 390 pixels confirmed that the canvas fills its container without horizontal page overflow. Maximum zoom was clamped at 8×. Retina previews: /tmp/vyoma-map-fitted.png and /tmp/vyoma-map-zoomed.png.
