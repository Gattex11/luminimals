"""Mapa de TIERRA/MAR del planeta del mapa del mundo (mapa.gd), con los continentes reales.
Fuente: Natural Earth «ne_50m_land» (dominio publico, naturalearthdata.com), en GeoJSON.
Salida: mapa/tierra.png, equirectangular 4096x2048 (u = longitud -180..180, v = latitud 90..-90):
  R = tierra (1) / mar (0) con el borde suavizado (la costa)
  G = lo mismo muy desenfocado: cuanto «dentro» del continente esta un punto (relieve, colores de interior)
Uso: python herramientas/mapa_tierra.py <ne_50m_land.geojson>
"""
import json, sys
from PIL import Image, ImageDraw, ImageFilter

W, H = 4096, 2048
datos = json.load(open(sys.argv[1], encoding='utf-8'))
mascara = Image.new('L', (W, H), 0)
dib = ImageDraw.Draw(mascara)


def px(anillo):
    return [((lon + 180.0) / 360.0 * W, (90.0 - lat) / 180.0 * H) for lon, lat in anillo]


n = 0
for f in datos['features']:
    g = f['geometry']
    polis = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    for poli in polis:
        dib.polygon(px(poli[0]), fill=255)
        for hueco in poli[1:]:
            dib.polygon(px(hueco), fill=0)
        n += 1
costa = mascara.filter(ImageFilter.GaussianBlur(1.5))
interior = mascara.filter(ImageFilter.GaussianBlur(28))
Image.merge('RGB', (costa, interior, Image.new('L', (W, H), 0))).save('mapa/tierra.png', optimize=True)
print('[tierra] %d poligonos -> mapa/tierra.png %dx%d' % (n, W, H))
