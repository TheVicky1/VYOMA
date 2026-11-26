# Attribution and licensing review inventory

This file records review obligations, not a new license grant.

- Original project authors: Harshita and Vicky. Harshita selected MIT during release preparation; root LICENSE and NOTICE now record that choice for original code. This does not assign rights to third-party software or provided datasets.
- Organizer problem statement, kit and contract: OfficialAbhinavSingh/yug-monsoon-kit, pinned commit `689c8798bbff7f318a1e74878a6985abc646080a`. Official tooling is fetched into a separate preparation environment and remains unchanged; its source digests are recorded in scripts/platform/official_sources.json.
- Provided climate dataset, statistics and static fields: Vicky must verify source, permitted usage, redistribution and any WeatherBench2/ERA5 upstream attribution. Training-data permission is not automatically a redistribution license. Do not include full weather archives merely to run inference.
- Third-party Python packages: retain names/versions in the environment snapshot and review installed distribution license metadata/license files. A package version list is not a complete legal notice; review transitive dependencies and bundled native libraries, especially PyTorch, NumPy, NetCDF/HDF5 and scientific libraries.
- Offline dashboard: locally served HTML/canvas implementation, no required remote tiles/fonts/CDNs. Audit any added assets individually. The independent marketing site is excluded from the runtime; publishing it requires a separate asset/service review.
- Brief screenshot: generated locally from actual genuine-engine application output; checkpoint identity and draft limitations are stated in the brief. No stock weather imagery or fabricated maps are used.

Root LICENSE/NOTICE are prepared. The final reviewer must confirm third-party/data rights and add any required source-specific notices. This is an open attribution review gate, not completed legal review.
