"""DIENTES LIMPIOS (comun): repinta en la textura de color SOLO los texeles de unas caras (los dientes) en un
marfil limpio. Se conserva un sombreado suave (la luminancia original muy difuminada, asi que la base queda algo
mas oscura que la punta), pero desaparecen las manchas. Lo usan iso_max_dientes.py y pez_max_dientes.py.
"""
import numpy as np

MARFIL = np.array([0.95, 0.91, 0.83], np.float32)    # blanco hueso calido (no blanco puro: es un bicho)


def piezas(bm):
    """las piezas sueltas de la malla (listas de vertices)"""
    visto = set(); out = []
    for v in bm.verts:
        if v.index in visto:
            continue
        pila = [v]; comp = []; visto.add(v.index)
        while pila:
            x = pila.pop(); comp.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in visto:
                    visto.add(o.index); pila.append(o)
        out.append(comp)
    return out


def _mascara(caras, uvl, W, H):
    """sus texeles (triangulos de UV rasterizados, con un pelin de margen para no dejar bordes sucios)"""
    mask = np.zeros((H, W), bool)
    for f in caras:
        uv = [l[uvl].uv * 1.0 for l in f.loops]
        for i in range(1, len(uv) - 1):
            t = np.array([uv[0], uv[i], uv[i + 1]], np.float32) * np.array([W, H], np.float32)
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, [W - 1, H - 1])
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            a, b, c = t
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b[0] - gx) * (c[1] - gy) - (c[0] - gx) * (b[1] - gy)) / d
            l2 = ((c[0] - gx) * (a[1] - gy) - (a[0] - gx) * (c[1] - gy)) / d
            dentro = (l1 >= -0.06) & (l2 >= -0.06) & (1 - l1 - l2 >= -0.06)
            mask[gy[dentro].astype(int), gx[dentro].astype(int)] = True
    return mask


def _caja(a, r):
    """difuminado de caja (2 pasadas = casi gaussiano) con sumas acumuladas"""
    for _ in range(2):
        for eje in (0, 1):
            c = np.cumsum(np.pad(a, [(r + 1, r) if k == eje else (0, 0) for k in range(2)], mode='edge'), axis=eje)
            a = (np.take(c, range(2 * r + 1, c.shape[eje]), axis=eje) - np.take(c, range(0, c.shape[eje] - 2 * r - 1), axis=eje)) / (2 * r + 1)
    return a


def limpiar(img, caras, uvl, fuerza=0.9, difumina=7, sombra=(0.72, 1.04), marfil=MARFIL):
    """Repinta los texeles de 'caras' (BMFaces) en 'img' y la empaqueta. Devuelve cuantos texeles cambio."""
    W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    mask = _mascara(caras, uvl, W, H)
    if not mask.any():
        return 0
    lum = px[..., :3].mean(-1)
    m = mask.astype(np.float32)
    suave = _caja(lum * m, difumina) / np.maximum(_caja(m, difumina), 1e-4)    # sin mezclar con lo de fuera del diente
    ref = np.percentile(suave[mask], 85)
    s = np.clip(suave / max(ref, 1e-3), *sombra)
    limpio = marfil[None, None, :] * s[..., None]
    col = px[..., :3]
    px[..., :3] = np.where(mask[..., None], np.clip(col * (1 - fuerza) + limpio * fuerza, 0, 1), col)
    img.pixels = px.ravel()
    img.pack()
    return int(mask.sum())
