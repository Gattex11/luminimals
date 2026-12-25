"""Leer, cambiar y volver a escribir un .glb SIN pasar por Blender (no se pierde nada: ni materiales, ni pesos, ni imagenes).
Lo usan ataques_pro.py (animaciones) y pbr_3d.py (texturas)."""
import json, struct
import numpy as np

TIPO = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
N = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Glb:
    def __init__(s, ruta):
        d = open(ruta, 'rb').read()
        l = struct.unpack('<I', d[12:16])[0]
        s.j = json.loads(d[20:20 + l])
        s.b = bytearray(d[28 + l:])
        s.trozos = {i: None for i in range(len(s.j['bufferViews']))}

    def acc(s, i):
        a = s.j['accessors'][i]
        v = s.j['bufferViews'][a['bufferView']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        t, n = TIPO[a['componentType']], N[a['type']]
        paso = v.get('byteStride', 0)
        if paso and paso != n * np.dtype(t).itemsize:
            raw = np.frombuffer(s.b, np.uint8, (a['count'] - 1) * paso + n * np.dtype(t).itemsize, o)
            return np.stack([np.frombuffer(raw[k * paso:].tobytes()[:n * np.dtype(t).itemsize], t) for k in range(a['count'])])
        return np.frombuffer(s.b, t, a['count'] * n, o).reshape(a['count'], n).copy()

    def pon(s, i, x):
        """reemplaza los datos de un accesor (mismo tamano)"""
        a = s.j['accessors'][i]
        v = s.j['bufferViews'][a['bufferView']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        q = np.asarray(x, TIPO[a['componentType']]).reshape(a['count'], -1).tobytes()
        s.b[o:o + len(q)] = q
        if 'max' in a:
            a['max'] = np.asarray(x, float).reshape(a['count'], -1).max(0).tolist()
            a['min'] = np.asarray(x, float).reshape(a['count'], -1).min(0).tolist()

    def _vista(s, q):
        while len(s.b) % 4:
            s.b.append(0)
        s.j['bufferViews'].append({'buffer': 0, 'byteOffset': len(s.b), 'byteLength': len(q)})
        s.b += q
        return len(s.j['bufferViews']) - 1

    def nuevo(s, x, tipo, comp=5126):
        x = np.asarray(x, TIPO[comp]).reshape(-1, N[tipo])
        s.j['accessors'].append({'bufferView': s._vista(x.tobytes()), 'componentType': comp, 'count': len(x), 'type': tipo,
                                 'min': x.min(0).tolist(), 'max': x.max(0).tolist()})
        return len(s.j['accessors']) - 1

    def imagen(s, i):
        v = s.j['bufferViews'][s.j['images'][i]['bufferView']]
        return bytes(s.b[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])

    def pon_imagen(s, datos, mime, nombre, i=None):
        im = {'bufferView': s._vista(datos), 'mimeType': mime, 'name': nombre}
        if i is None:
            s.j.setdefault('images', []).append(im)
            i = len(s.j['images']) - 1
            s.j.setdefault('textures', []).append({'source': i, 'sampler': 0} if s.j.get('samplers') else {'source': i})
            return len(s.j['textures']) - 1
        s.j['images'][i] = im

    def guardar(s, ruta):
        """compacta (tira lo que ya nadie usa) y escribe"""
        usa = {a['bufferView'] for a in s.j['accessors'] if 'bufferView' in a} | {i['bufferView'] for i in s.j.get('images', [])}
        nb, nuevo, vistas = bytearray(), {}, []
        for i, v in enumerate(s.j['bufferViews']):
            if i not in usa:
                continue
            o = v.get('byteOffset', 0)
            while len(nb) % 4:
                nb.append(0)
            nuevo[i] = len(vistas)
            vistas.append({**v, 'byteOffset': len(nb)})
            nb += s.b[o:o + v['byteLength']]
        for a in s.j['accessors']:
            if 'bufferView' in a:
                a['bufferView'] = nuevo[a['bufferView']]
        for a in s.j.get('images', []):
            a['bufferView'] = nuevo[a['bufferView']]
        while len(nb) % 4:
            nb.append(0)
        s.j['bufferViews'], s.b = vistas, nb
        s.trozos = None
        s.j['buffers'] = [{'byteLength': len(nb)}]
        t = json.dumps(s.j, separators=(',', ':')).encode()
        t += b' ' * (-len(t) % 4)
        open(ruta, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(t) + len(nb)) + struct.pack('<II', len(t), 0x4E4F534A) + t
                               + struct.pack('<II', len(nb), 0x004E4942) + bytes(nb))
