"""Fetches heights, aerial photo, roads and buildings of a real place in the USA, and says where the sun stood.

Ask the user before: a few to 100 MB, from US government servers and OpenStreetMap. --sun works anywhere, without the
net.

    python kit.py run land_fetch FOLDER --middle 37.7456,-119.5936 --size 4000 [--points 2000] [--photo 4000]
                                        [--streets]
                                                            a middle (latitude, longitude) and a width in metres
    python kit.py run land_fetch FOLDER --box W,S,E,N       or a box in degrees; 0.01 degrees = about 1.1 km north-south
    python kit.py run land_fetch FOLDER --from HEIGHTS.tif  a height file that is here already (metres, UTM)
    python kit.py run land_fetch --sun 37.74,-119.59 "2026-10-12 16:30" --zone -7
                                                            where the sun stood there and then (zone = hours to UTC,
                                                            daylight saving counted: Boston summer -4, California
                                                            summer -7)

Writes FOLDER/height.npy, photo.jpg, streets.json, place.json (size in metres, credit lines). In Blender: land.

Heights: USGS 3DEP, 1 m where laser flights exist (most towns, many parks), else 3 to 10 m; whole USA. Photo: USDA
NAIP, 0.6 m. Both public domain. Streets and buildings: OpenStreetMap (ODbL: its line must stand in the description of
the film; the tool prints all lines). Good for mountains, valleys, a town from the air, the horizon. Not for the
ground in front of the camera: the photo is blurred there and carries its own shadows.

Tested: sun, coordinates, reading of heights. The addresses answered by hand on 2026-12-28 and 2027-01-01; the
download inside this program has not been run yet: look at height.npy as a picture before you build on it. Needs the
program curl.
"""

# kit: runs=python card=no test=test_land from=usgs-3dep,openstreetmap

import sys, os, json, math, subprocess, struct, argparse, datetime
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

UA = 'place-fetch/1.0'
DEM = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage'
PIC = 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage'
OSM = 'https://overpass-api.de/api/interpreter'
CREDIT = dict(height='Elevation data: U.S. Geological Survey, National Geospatial Program (3DEP).',
    photo='Aerial photo: USDA NAIP, via U.S. Geological Survey.',
    streets='Roads and buildings: (c) OpenStreetMap contributors, openstreetmap.org/copyright')


def curl(url, out, data=None):
    for k in range(3):
        r = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', '300', '-A', UA, '-o', out + '.part',
                *(['--data-urlencode', data] if data else []), url], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(out + '.part') > 400:
            os.replace(out + '.part', out)
            return out
    sys.exit('%s did not answer: %s' % (url[:80], r.stderr.strip()[-200:]))


def utm(lat, lon, zone):
    """degrees -> metres east, north (WGS84, good to a millimetre inside a zone)"""
    a, f = 6378137.0, 1 / 298.257223563
    k0 = .9996
    e2 = f * (2 - f)
    ep = e2 / (1 - e2)
    p, l = math.radians(lat), math.radians(lon - (zone * 6 - 183))
    N = a / math.sqrt(1 - e2 * math.sin(p) ** 2)
    T = math.tan(p) ** 2
    C = ep * math.cos(p) ** 2
    A = l * math.cos(p)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * p - (3 * e2 / 8 + 3 * e2 ** 2 / 32
            + 45 * e2 ** 3 / 1024) * math.sin(2 * p)
        + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * p) - (35 * e2 ** 3 / 3072) * math.sin(6 * p))
    return k0 * N * (A + (1 - T + C) * A ** 3 / 6
        + (5 - 18 * T + T * T + 72 * C - 58 * ep) * A ** 5 / 120) + 500000, k0 * (M
        + N * math.tan(p) * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
            + (61 - 58 * T + T * T + 600 * C - 330 * ep) * A ** 6 / 720))


def sun(lat, lon, when, zone):
    """azimuth (0 = north, 90 = east; with +y = north it is the azimuth of real_light.py) and height in degrees, light
    bent by the air counted (after NOAA; good to about 0.1 degrees)"""
    t = datetime.datetime.strptime(when, '%Y-%m-%d %H:%M') - datetime.timedelta(hours=zone)
    j = (t - datetime.datetime(2000, 1, 1, 12)).total_seconds() / 86400
    c = j / 36525
    r = math.radians
    L = (280.46646 + c * (36000.76983 + c * .0003032)) % 360
    m = 357.52911 + c * (35999.05029 - .0001537 * c)
    q = math.sin(r(m)) * (1.914602 - c * (.004817 + .000014 * c)) + math.sin(r(2 * m)) * (
        .019993 - .000101 * c) + math.sin(r(3 * m)) * .000289
    lam = r(L + q - .00569 - .00478 * math.sin(r(125.04 - 1934.136 * c)))
    eps = r(23.43929 - .013 * c + .00256 * math.cos(r(125.04 - 1934.136 * c)))
    d = math.asin(math.sin(eps) * math.sin(lam))
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    gm = (280.46061837 + 360.98564736629 * j) % 360
    h = r((gm + lon) % 360) - ra
    p = r(lat)
    e = math.asin(math.sin(p) * math.sin(d) + math.cos(p) * math.cos(d) * math.cos(h))
    az = math.degrees(math.atan2(-math.sin(h), math.tan(d) * math.cos(p) - math.sin(p) * math.cos(h))) % 360
    e = math.degrees(e)
    return az, e + (1.02 / math.tan(r(e + 10.3 / (e + 5.11))) / 60 if e > -1 else 0)


def tags(path):
    """size of a point and corner of a UTM height file"""
    b = open(path, 'rb').read()
    E = '<' if b[:2] == b'II' else '>'
    i = struct.unpack(E + 'I', b[4:8])[0]
    n = struct.unpack(E + 'H', b[i:i + 2])[0]
    T = {}
    for k in range(n):
        t, y, c, v = struct.unpack(E + 'HHII', b[i + 2 + 12 * k:i + 14 + 12 * k])
        if t in (33550, 33922):
            T[t] = struct.unpack(E + 'd' * c, b[v:v + 8 * c])
    return T[33550][0], T[33922][3], T[33922][4]


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('folder', nargs='?')
    P.add_argument('--box')
    P.add_argument('--middle')
    P.add_argument('--size', type=float, default=1000)
    P.add_argument('--points', type=int, default=2000)
    P.add_argument('--photo', type=int, default=0)
    P.add_argument('--streets', action='store_true')
    P.add_argument('--from', dest='src')
    P.add_argument('--sun', nargs=2)
    P.add_argument('--zone', type=float, default=-5)
    A = P.parse_args([' ' + q if q[:1] == '-' and q[1:2].isdigit() else q for q in sys.argv[1:]])
    if A.sun:
        la, lo = map(float, A.sun[0].split(','))
        a, e = sun(la, lo, A.sun[1], A.zone)
        print('sun: azimuth %.1f, height %.1f   rl.daylight(scene, elevation=%.1f, azimuth=%.1f)   (+y = north)' % (a,
                e, e, a))
        return
    import cv2
    os.environ['OPENCV_LOG_LEVEL'] = 'ERROR'
    cv2.setLogLevel(2) if hasattr(cv2, 'setLogLevel') else None
    d = A.folder
    os.makedirs(d, exist_ok=True)
    J = dict(credit=[])
    q = os.path.join(d, 'height.tif')
    if A.src:
        q = A.src
    else:
        if A.middle:
            la, lo = map(float, A.middle.split(','))
            a = A.size / 2 / 111320
            b = a / math.cos(math.radians(la))
            W, S, E, N = lo - b, la - a, lo + b, la + a
        else:
            W, S, E, N = map(float, A.box.split(','))
        z = int((W + E) / 2 // 6 + 31)
        c = [utm(y, x, z) for y in (S, N) for x in (W, E)]
        x0, x1, y0, y1 = min(p[0] for p in c), max(p[0] for p in c), min(p[1] for p in c), max(p[1] for p in c)
        s = max((x1 - x0) / A.points, (y1 - y0) / A.points, .5)
        w, h = round((x1 - x0) / s), round((y1 - y0) / s)
        box = '%.2f,%.2f,%.2f,%.2f' % (x0, y0, x0 + w * s, y0 + h * s)
        ref = '&bboxSR=%d&imageSR=%d&size=%d,%d&f=image' % (32600 + z, 32600 + z, w, h)
        J.update(box=[W, S, E, N], zone=z)
        curl(DEM + '?bbox=' + box + ref + '&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation', q)
        if A.photo:
            k = min(4000, A.photo) / max(w, h)
            curl(PIC + '?bbox=' + box + '&bboxSR=%d&imageSR=%d&size=%d,%d&f=image&format=jpgpng' % (32600 + z,
                    32600 + z, round(w * k), round(h * k)), os.path.join(d, 'photo.jpg'))
            J['credit'].append(CREDIT['photo'])
        if A.streets:
            f = os.path.join(d, 'osm.json')
            b = '%f,%f,%f,%f' % (S, W, N, E)
            curl(OSM, f,
                'data=[out:json][timeout:60];(way["building"](%s);way["highway"](%s);way["waterway"](%s););out tags geom;' % (
                    b, b, b))
            R = json.load(open(f, encoding='utf-8'))['elements']
            X = []
            for r in R:
                g = [utm(p['lat'], p['lon'], z) for p in r.get('geometry', [])]
                X.append(dict(kind=next(k for k in ('building', 'highway', 'waterway') if k in r['tags']),
                        tags={k: v for k, v in r['tags'].items() if k in ('building', 'highway', 'waterway', 'height',
                                'building:levels', 'lanes', 'width', 'surface', 'roof:shape')},
                        line=[[round(p[0] - (x0 + w * s / 2), 2), round(p[1] - (y0 + h * s / 2), 2)] for p in g]))
            json.dump(X, open(os.path.join(d, 'streets.json'), 'w'))
            J['credit'].append(CREDIT['streets'])
            print('%d buildings, %d roads' % (sum(q['kind'] == 'building' for q in X),
                    sum(q['kind'] == 'highway' for q in X)))
    a = cv2.imread(q, cv2.IMREAD_UNCHANGED)
    s, x, y = tags(q)
    a = np.where((a < -500) | (a > 9000), np.nan, a)
    holes = np.isnan(a)
    a[holes] = np.nanmean(a) if holes.any() else 0
    np.save(os.path.join(d, 'height.npy'), a.astype(np.float32))
    J['credit'].insert(0, CREDIT['height'])
    J.update(point_m=s, size_m=[a.shape[1] * s, a.shape[0] * s], low=float(a.min()), high=float(a.max()),
        utm=[x, y - a.shape[0] * s])
    json.dump(J, open(os.path.join(d, 'place.json'), 'w'), indent=1)
    print('%.0f x %.0f m, a point every %.2f m, %.0f to %.0f m high%s -> %s' % (*J['size_m'], s, a.min(), a.max(),
            ', %.1f %% holes filled' % (100 * holes.mean()) if holes.any() else '', d))
    print('for the description of the film:', *J['credit'], sep='\n  ')


if __name__ == '__main__':
    main()
