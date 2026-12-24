# -*- coding: utf-8 -*-
# ICONOS PROPIOS DE LUMINIMALS: dibuja todos los iconos del juego (nada de emojis) y genera
#   fuentes/luminimals_iconos.otf   fuente de iconos (zona de uso privado U+E000...), respaldo de la letra del juego
#   scripts/ic.gd                   sus nombres para GDScript: Ic.CHISPA, Ic.CANDADO...
#   herramientas/iconos/muestra.png hoja con todos, para revisarlos
# Como son letras, sirven en cualquier texto (Label, Button, tooltips, BBCode) y toman su color y tamano.
# Uso: python -X utf8 herramientas/iconos/crear_fuente_iconos.py      (necesita fonttools, skia-pathops y Pillow)
# Para anadir uno: una funcion mas en ICONOS (rejilla 0..100, y hacia abajo) y volver a ejecutar.
import math, os
import pathops
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = 10.0                        # grosor de linea por defecto (rejilla 0..100)
K = 0.5523                      # curva de Bezier para un cuarto de circulo


# ------------------------------------------------------------------ primitivas (rejilla 0..100) ----
def poly(*pts):
    p = pathops.Path(); pen = p.getPen()
    pen.moveTo(pts[0])
    for q in pts[1:]:
        pen.lineTo(q)
    pen.closePath()
    return p


def rect(x, y, w, h):
    return poly((x, y), (x + w, y), (x + w, y + h), (x, y + h))


def elipse(cx, cy, rx, ry):
    p = pathops.Path(); pen = p.getPen()
    pen.moveTo((cx + rx, cy))
    pen.curveTo((cx + rx, cy + ry * K), (cx + rx * K, cy + ry), (cx, cy + ry))
    pen.curveTo((cx - rx * K, cy + ry), (cx - rx, cy + ry * K), (cx - rx, cy))
    pen.curveTo((cx - rx, cy - ry * K), (cx - rx * K, cy - ry), (cx, cy - ry))
    pen.curveTo((cx + rx * K, cy - ry), (cx + rx, cy - ry * K), (cx + rx, cy))
    pen.closePath()
    return p


def circ(cx, cy, r):
    return elipse(cx, cy, r, r)


def rrect(x, y, w, h, r):
    return U(rect(x + r, y, w - 2 * r, h), rect(x, y + r, w, h - 2 * r),
             circ(x + r, y + r, r), circ(x + w - r, y + r, r), circ(x + r, y + h - r, r), circ(x + w - r, y + h - r, r))


def linea(*pts, w=W, redonda=True):
    p = pathops.Path(); pen = p.getPen()
    pen.moveTo(pts[0])
    for q in pts[1:]:
        pen.lineTo(q)
    pen.endPath()
    p.stroke(w, pathops.LineCap.ROUND_CAP if redonda else pathops.LineCap.BUTT_CAP,
             pathops.LineJoin.ROUND_JOIN if redonda else pathops.LineJoin.MITER_JOIN, 4)
    p.convertConicsToQuads()                          # los remates redondos salen como conicas: la fuente no las admite
    return p


def arco_pts(cx, cy, r, a0, a1, n=40, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def aro(cx, cy, r, w=W, ry=None):
    return linea(*arco_pts(cx, cy, r, 0, 360, 72, ry), w=w)


def estrella(cx, cy, r1, r2, puntas):
    return poly(*[(cx + math.cos(-math.pi / 2 + k * math.pi / puntas) * (r1 if k % 2 == 0 else r2),
                   cy + math.sin(-math.pi / 2 + k * math.pi / puntas) * (r1 if k % 2 == 0 else r2)) for k in range(puntas * 2)])


def U(*ps):
    out = ps[0]
    for p in ps[1:]:
        out = pathops.op(out, p, pathops.PathOp.UNION)
    return out


def D(a, *bs):
    for b in bs:
        a = pathops.op(a, b, pathops.PathOp.DIFFERENCE)
    return a


def I(a, b):
    return pathops.op(a, b, pathops.PathOp.INTERSECTION)


def espejo_x(p):
    q = pathops.Path()
    p.draw(TransformPen(q.getPen(), (-1, 0, 0, 1, 100, 0)))
    return q


def girar(p, grados):
    a = math.radians(grados); c, s = math.cos(a), math.sin(a)
    q = pathops.Path()
    p.draw(TransformPen(q.getPen(), (c, s, -s, c, 50 - 50 * c + 50 * s, 50 - 50 * s - 50 * c)))
    return q


def flecha_fina():                                    # hacia la derecha
    return U(linea((12, 50), (84, 50)), linea((60, 26), (86, 50), (60, 74)))


def ola(y, amp=9, w=W):
    return linea(*[(12 + 76 * k / 40, y + amp * math.sin(k / 40 * 2 * math.pi)) for k in range(41)], w=w)


# ------------------------------------------------------------------------------------- iconos ----
# nombre: (que es / a que sustituye, funcion que lo dibuja)
ICONOS = {
    "CHISPA":     ("chispas, la moneda", lambda: estrella(50, 50, 47, 13, 4)),
    "ESTRELLA":   ("nuevo / destacado", lambda: estrella(50, 54, 46, 19, 5)),
    "OK":         ("hecho, si, encendido", lambda: linea((14, 52), (40, 77), (86, 24), w=14)),
    "NO":         ("no, apagado, falta", lambda: U(linea((22, 22), (78, 78), w=14), linea((78, 22), (22, 78), w=14))),
    "CANDADO":    ("bloqueado", lambda: D(U(rrect(18, 44, 64, 46, 8), linea((32, 46), *arco_pts(50, 32, 18, 180, 360, 24), (68, 46), w=10)),
                                        circ(50, 62, 7), rect(47, 62, 6, 16))),
    "DUELO":      ("combate: dos espadas cruzadas", lambda: _espadas()),
    "COPA":       ("torneo", lambda: U(rect(24, 12, 52, 20), I(circ(50, 30, 26), rect(0, 30, 100, 40)),
                                       linea(*arco_pts(24, 30, 12, 90, 270, 16), w=7), linea(*arco_pts(76, 30, 12, -90, 90, 16), w=7),
                                       rect(45, 54, 10, 18), rrect(28, 72, 44, 9, 3), rrect(22, 82, 56, 9, 3))),
    "REGALO":     ("premio", lambda: U(D(U(rect(16, 44, 68, 44), rect(11, 30, 78, 16)), rect(42, 26, 16, 66), rect(0, 44, 100, 3)),
                                       rect(46, 30, 8, 58), aro(36, 20, 9, w=6), aro(64, 20, 9, w=6))),
    "LIBRO":      ("historia, capitulo", lambda: D(U(poly((50, 26), (8, 16), (8, 78), (50, 88)), poly((50, 26), (92, 16), (92, 78), (50, 88))),
                                                    linea((50, 24), (50, 92), w=4, redonda=False))),
    "DIANA":      ("caza, apuntar, aviso de esquiva", lambda: U(aro(50, 50, 41), aro(50, 50, 22), circ(50, 50, 8))),
    "HUELLA":     ("criatura por descubrir", lambda: U(elipse(50, 68, 21, 17), elipse(20, 42, 8, 10), elipse(38, 24, 8, 10),
                                                       elipse(62, 24, 8, 10), elipse(80, 42, 8, 10))),
    "SENAL":      ("senal del detector", lambda: U(circ(24, 78, 9), linea(*arco_pts(24, 78, 32, -90, 0, 20)), linea(*arco_pts(24, 78, 56, -90, 0, 30)))),
    "SIGUIENTE":  ("ir a, lleva a", lambda: poly((8, 40), (52, 40), (52, 18), (92, 50), (52, 82), (52, 60), (8, 60))),
    "DERECHA":    ("tecla flecha derecha", lambda: flecha_fina()),
    "IZQUIERDA":  ("tecla flecha izquierda, volver", lambda: espejo_x(flecha_fina())),
    "ARRIBA":     ("hacia arriba", lambda: girar(flecha_fina(), -90)),
    "ABAJO":      ("hacia abajo", lambda: girar(flecha_fina(), 90)),
    "ARRIBA_ABAJO": ("sacudir arriba y abajo", lambda: U(linea((50, 14), (50, 86)), linea((30, 32), (50, 12), (70, 32)), linea((30, 68), (50, 88), (70, 68)))),
    "PLAY":       ("reproducir, siguiente", lambda: poly((22, 12), (88, 50), (22, 88))),
    "ATRAS_TRI":  ("anterior (triangulo)", lambda: espejo_x(poly((22, 12), (88, 50), (22, 88)))),
    "ADELANTE":   ("pista siguiente, saltar", lambda: U(poly((6, 18), (50, 50), (6, 82)), poly((48, 18), (92, 50), (48, 82)))),
    "ATRAS":      ("pista anterior", lambda: espejo_x(U(poly((6, 18), (50, 50), (6, 82)), poly((48, 18), (92, 50), (48, 82))))),
    "PAUSA":      ("pausa", lambda: U(rrect(20, 14, 21, 72, 4), rrect(59, 14, 21, 72, 4))),
    "REPETIR":    ("otra vez, volver a empezar", lambda: U(linea(*arco_pts(50, 52, 32, -50, 220, 40)),
                                                         poly((76, 4), (82, 38), (50, 30)))),
    "RUNA":       ("Runa Oscura, forma oscura", lambda: D(circ(50, 50, 42), circ(68, 36, 34))),
    "SOL":        ("forma normal (de luz)", lambda: U(circ(50, 50, 19), *[linea(*[(50 + r * math.cos(math.radians(a)), 50 + r * math.sin(math.radians(a))) for r in (31, 44)], w=8)
                                                                        for a in range(0, 360, 45)])),
    "RAYO":       ("energia, electrico", lambda: poly((60, 2), (18, 56), (46, 56), (36, 98), (82, 40), (54, 40))),
    "OLAS":       ("agua (Skylance)", lambda: U(ola(36), ola(64))),
    "TERREMOTO":  ("ataque Terremoto", lambda: U(ola(24, 7, 8), ola(50, 7, 8), ola(76, 7, 8))),
    "CONCHA":     ("Isopod", lambda: U(D(elipse(50, 54, 30, 38), *[rect(0, y, 100, 4) for y in (30, 43, 56, 69)]),
                                       linea((40, 18), (30, 4), w=6), linea((60, 18), (70, 4), w=6))),
    "GLOBO":      ("mapa del mundo", lambda: U(aro(50, 50, 41, w=8), aro(50, 50, 17, w=7, ry=41), linea((9, 50), (91, 50), w=7),
                                               linea((16, 30), (84, 30), w=6), linea((16, 70), (84, 70), w=6))),
    "PUNTO":      ("forma conseguida, ronda actual", lambda: circ(50, 50, 24)),
    "PUNTO_VACIO": ("forma por conseguir", lambda: aro(50, 50, 20, w=8)),
    "ROMBO":      ("vineta de la leyenda", lambda: poly((50, 12), (86, 50), (50, 88), (14, 50))),
    "ARO":        ("aros del Skylance", lambda: aro(50, 50, 38, w=11)),
    "STATS":      ("stats y ataques", lambda: U(rrect(10, 56, 22, 34, 3), rrect(39, 32, 22, 58, 3), rrect(68, 10, 22, 80, 3))),
    "PALETA":     ("color de la criatura", lambda: D(elipse(50, 50, 44, 40), circ(30, 36, 7), circ(50, 26, 7), circ(70, 34, 7),
                                                       circ(66, 66, 11), poly((66, 66), (100, 70), (100, 100), (70, 100)))),
    "MENU":       ("menu de inicio", lambda: U(rrect(12, 16, 76, 13, 4), rrect(12, 44, 76, 13, 4), rrect(12, 72, 76, 13, 4))),
    "CATALOGO":   ("catalogo (cuadricula)", lambda: U(*[rrect(12 + 27 * i, 12 + 27 * j, 22, 22, 3) for i in range(3) for j in range(3)])),
    "NOTA":       ("musica", lambda: U(elipse(34, 76, 17, 13), rect(43, 12, 9, 64), poly((52, 12), (84, 26), (84, 42), (52, 30)))),
    "RATON":      ("raton", lambda: D(rrect(26, 8, 48, 84, 24), rect(48.5, 8, 3, 30), rect(26, 36, 48, 3))),
    "PAPELERA":   ("borrar", lambda: U(rrect(14, 18, 72, 10, 3), rrect(38, 9, 24, 12, 3),
                                       D(poly((22, 32), (78, 32), (72, 92), (28, 92)), rect(36, 42, 6, 40), rect(47, 42, 6, 40), rect(58, 42, 6, 40)))),
    "TECLADO":    ("tecla", lambda: D(rrect(4, 22, 92, 58, 8), *[rect(13 + 13 * i, 31, 9, 9) for i in range(6)],
                                      *[rect(13 + 13 * i, 45, 9, 9) for i in range(6)], rect(26, 60, 48, 9))),
    "MATRAZ":     ("laboratorio", lambda: U(rrect(32, 6, 36, 9, 3), D(U(rect(40, 12, 20, 26), poly((40, 34), (60, 34), (88, 82), (12, 82)),
                                                                     rrect(12, 72, 76, 20, 8)), rect(0, 54, 100, 4)))),
    "INTRO":      ("tecla Intro", lambda: U(linea((82, 16), (82, 56), (30, 56)), poly((8, 56), (34, 32), (34, 80)))),
    "ESPACIO":    ("tecla Espacio", lambda: linea((12, 48), (12, 72), (88, 72), (88, 48))),
    "CHEVRON_IZQ": ("pestana anterior", lambda: linea((62, 18), (34, 50), (62, 82), w=13)),
    "CHEVRON_DER": ("pestana siguiente", lambda: linea((38, 18), (66, 50), (38, 82), w=13)),
    "FUEGO": ("fuego (Phantire)", lambda: D(poly((53, 4), (64, 22), (68, 35), (77, 25), (85, 47), (83, 68), (71, 86), (50, 94), (29, 86), (17, 68), (19, 47), (33, 28), (46, 17)),
                                                poly((52, 44), (66, 68), (59, 84), (41, 84), (34, 68)))),
}


def _espadas():
    def una():                                        # de abajo-izquierda a arriba-derecha
        hoja = poly((24, 70), (30, 76), (88, 18), (90, 10), (82, 12))
        guarda = linea((14, 60), (40, 86), w=8)
        mango = linea((22, 78), (10, 90), w=9)
        return U(hoja, guarda, mango)
    return U(una(), espejo_x(una()))


# ------------------------------------------------------------------------------------- fuente ----
ESCALA, X0, Y0, AVANCE = 8.4, 80, 760, 1000           # rejilla 0..100 -> 840 unidades; arriba 760, abajo -80


def main():
    nombres = list(ICONOS)
    cps = {n: 0xE000 + i for i, n in enumerate(nombres)}
    fb = FontBuilder(1000, isTTF=False)
    glifos = ['.notdef', 'space'] + ['ic_' + n.lower() for n in nombres]
    fb.setupGlyphOrder(glifos)
    fb.setupCharacterMap({0x20: 'space', **{cp: 'ic_' + n.lower() for n, cp in cps.items()}})
    cs, met = {}, {}
    for g in ['.notdef', 'space']:
        pen = T2CharStringPen(AVANCE if g == 'space' else 500, None)
        cs[g] = pen.getCharString(); met[g] = (AVANCE // 3 if g == 'space' else 500, 0)
    for n in nombres:
        p = ICONOS[n][1]()
        p.convertConicsToQuads()
        p = pathops.simplify(p)
        p.convertConicsToQuads()
        pen = T2CharStringPen(AVANCE, None)
        p.draw(TransformPen(pen, (ESCALA, 0, 0, -ESCALA, X0, Y0)))
        g = 'ic_' + n.lower()
        cs[g] = pen.getCharString()
        bp = BoundsPen(None); p.draw(TransformPen(bp, (ESCALA, 0, 0, -ESCALA, X0, Y0)))
        met[g] = (AVANCE, int(bp.bounds[0]) if bp.bounds else 0)
    fb.setupCFF('LuminimalsIconos-Regular', {'FullName': 'Luminimals Iconos'}, cs, {})
    fb.setupHorizontalMetrics(met)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({'familyName': 'Luminimals Iconos', 'styleName': 'Regular'})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    otf = os.path.join(RAIZ, 'fuentes', 'luminimals_iconos.otf')
    fb.save(otf)

    gd = ['## ICONOS PROPIOS DE LUMINIMALS (generado por herramientas/iconos/crear_fuente_iconos.py: no editar a mano).',
          '## Son letras de fuentes/luminimals_iconos.otf, el respaldo de la letra del juego: van en cualquier texto y toman',
          '## su color y tamano. Uso: const Ic := preload("res://scripts/ic.gd")  ·  label.text = Ic.CHISPA + " %d" % chispas',
          '## En el juego no se usan emojis: si falta un icono, se dibuja en el generador.', '']
    for n in nombres:
        gd.append('const %s := "\\u%04X"%s# %s' % (n, cps[n], ' ' * max(1, 14 - len(n)), ICONOS[n][0]))
    open(os.path.join(RAIZ, 'scripts', 'ic.gd'), 'w', encoding='utf-8', newline='\n').write('\n'.join(gd) + '\n')

    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(otf, 72); fl = ImageFont.load_default()
    cols = 8; filas = (len(nombres) + cols - 1) // cols
    im = Image.new('RGB', (cols * 150, filas * 130), (30, 11, 74)); d = ImageDraw.Draw(im)
    for i, n in enumerate(nombres):
        x, y = (i % cols) * 150, (i // cols) * 130
        d.text((x + 39, y + 10), chr(cps[n]), font=f, fill=(255, 226, 122))
        d.text((x + 8, y + 108), n.lower(), font=fl, fill=(200, 200, 230))
    im.save(os.path.join(os.path.dirname(__file__), 'muestra.png'))
    print(len(nombres), 'iconos ->', otf)


if __name__ == '__main__':
    main()
