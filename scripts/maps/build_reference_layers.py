"""Build offline geographic references. Run with Pillow, numpy and rasterio installed.

Inputs are the unmodified Natural Earth HYP_HR_SR.zip, Beck et al.'s
koppen_geiger_tif.zip, and Natural Earth ne_10m_admin_0_countries.geojson.
These assets never enter the model or change forecast resolution.
"""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'dashboard/static/data'
BOUNDS = (65, 6, 101, 38)


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def read_crop(path):
    with rasterio.open(path) as source:
        if source.crs.to_epsg() != 4326:
            raise ValueError('Expected geographic EPSG:4326 source')
        window = from_bounds(*BOUNDS, source.transform)
        if not np.allclose([window.col_off, window.row_off, window.width, window.height],
                           np.round([window.col_off, window.row_off, window.width, window.height]), atol=.01):
            raise ValueError('Crop must align to source pixel edges')
        return source.read(window=window.round_offsets().round_lengths()), list(source.res)


def build(args):
    DEST.mkdir(exist_ok=True)
    metadata = {'bounds': list(BOUNDS), 'crs': 'EPSG:4326', 'north_up': True,
                'purpose': 'Static geographic reference only; not model inputs or forecasts', 'assets': {}}
    with zipfile.ZipFile(args.terrain) as archive:
        name = next(n for n in archive.namelist() if n.endswith('HYP_HR_SR.tif'))
        path = f'/vsizip/{args.terrain.resolve()}/{name}'
        data, resolution = read_crop(path)
    image = Image.fromarray(data[:3].transpose(1, 2, 0))
    image.save(DEST / 'india-relief.webp', quality=94, method=6)
    metadata['assets']['india-relief.webp'] = {
        'source': 'https://naturalearth.s3.amazonaws.com/10m_raster/HYP_HR_SR.zip',
        'source_archive_sha256': digest(args.terrain), 'version': '3.2.0',
        'license': 'Public domain', 'source_pixel_degrees': resolution, 'pixels': list(image.size)}
    with zipfile.ZipFile(args.climate) as archive:
        names = [n for n in archive.namelist() if '1991_2020/' in n and n.endswith('koppen_geiger_0p00833333.tif')]
        if len(names) != 1:
            raise ValueError(f'Expected one 1991–2020 1km class map, found {names}')
        path = f'/vsizip/{args.climate.resolve()}/{names[0]}'
        classes, resolution = read_crop(path)
        legend_name = next(n for n in archive.namelist() if n.endswith('legend.txt'))
        (DEST / 'koppen-legend.txt').write_bytes(archive.read(legend_name))
    # Preserve numeric classes losslessly; nearest-neighbour display only.
    image = Image.fromarray(classes[0].astype('uint8'))
    image.save(DEST / 'india-climate-classes.png', optimize=True)
    metadata['assets']['india-climate-classes.png'] = {
        'source': 'https://ndownloader.figshare.com/files/61012822',
        'source_archive_sha256': digest(args.climate), 'period': '1991–2020',
        'license': 'CC BY 4.0', 'citation': 'Beck et al. (2023), doi:10.1038/s41597-023-02549-6; corrected January 2026 archive',
        'source_pixel_degrees': resolution, 'pixels': list(image.size),
        'class_values': sorted(int(v) for v in np.unique(classes))}
    image = Image.open(args.satellite).convert('RGB')
    if image.size != (2160, 1920):
        raise ValueError('Expected exact 2160×1920 geographic NASA crop')
    image.save(DEST / 'india-satellite.webp', quality=94, method=6)
    metadata['assets']['india-satellite.webp'] = {
        'source': 'https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=BlueMarble_ShadedRelief_Bathymetry&STYLES=&FORMAT=image/jpeg&CRS=EPSG:4326&BBOX=6,65,38,101&WIDTH=2160&HEIGHT=1920',
        'source_sha256': digest(args.satellite), 'pixels': list(image.size),
        'credit': 'NASA Earth Observatory, via NASA GIBS',
        'purpose': 'Static Blue Marble composite, not live satellite weather'}
    image = Image.open(args.surroundings).convert('RGB')
    if image.size != (3420, 2025):
        raise ValueError('Expected 3420×2025 NASA surroundings crop')
    image.save(DEST / 'india-surroundings.webp', quality=94, method=6)
    metadata['assets']['india-surroundings.webp'] = {
        'bounds': [45, 0, 121, 45], 'pixels': list(image.size),
        'credit': 'NASA Earth Observatory, via NASA GIBS',
        'purpose': 'Static background beyond the model domain; no forecast data outside model grid',
        'source': 'https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=BlueMarble_ShadedRelief_Bathymetry&STYLES=&FORMAT=image/jpeg&CRS=EPSG:4326&BBOX=0,45,45,121&WIDTH=3420&HEIGHT=2025',
        'source_sha256': digest(args.surroundings)}
    countries = json.loads(args.countries.read_text())
    codes = {'IND', 'PAK', 'CHN', 'NPL', 'BTN', 'BGD', 'MMR', 'LKA', 'AFG'}
    features = []
    for feature in countries['features']:
        props = feature['properties']
        if props['ADM0_A3'] in codes:
            features.append({'type': 'Feature', 'properties': {'code': props['ADM0_A3'], 'name': props['NAME']}, 'geometry': feature['geometry']})
    (DEST / 'region-outline.geojson').write_text(json.dumps({
        'type': 'FeatureCollection', 'features': features,
        'source': {'name': 'Natural Earth 1:10m admin 0 countries', 'license': 'Public domain',
                   'url': 'https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_10m_admin_0_countries.geojson',
                   'source_sha256': digest(args.countries)}}, separators=(',', ':')))
    for name in list(metadata['assets']) + ['region-outline.geojson']:
        if name not in metadata['assets']:
            metadata['assets'][name] = {}
        metadata['assets'][name]['sha256'] = digest(DEST / name)
    (DEST / 'reference-layers.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(json.dumps(metadata, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['terrain', 'climate', 'countries', 'satellite', 'surroundings']:
        parser.add_argument('--' + name, type=Path, required=True)
    build(parser.parse_args())
