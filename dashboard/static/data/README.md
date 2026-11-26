# Offline geographic reference

`region-outline.geojson` bundles nine country features from Natural Earth 1:110m admin-0 countries, version5.1.2. Source URL, upstream SHA-256 and terms URL are embedded in the file. Source: https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_110m_admin_0_countries.geojson

Natural Earth map data are public domain: https://www.naturalearthdata.com/about/terms-of-use/. The frontend downloads no tiles, fonts, scripts or map data at runtime from external services. This file is served locally with the dashboard.

The outlines provide geographic orientation; they are not authoritative administrative boundaries. No state/district polygons, high-resolution downscaling or station observations are implied. Forecast cell centres remain exactly6.5–37.5°N and65.5–100.5°E. Rendering uses cell edges6–38°N and65–101°E, north-up. Country polygons do not alter/mask/interpolate model output.
