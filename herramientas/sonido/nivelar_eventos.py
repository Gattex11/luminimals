"""NIVELA el volumen de los ATAQUES de todas las criaturas: que ninguno suene mucho mas fuerte que otro.

Para cada animacion de ataque de cada <criatura>.sonidos/eventos.json mide lo fuerte que suena cada evento
(el tramo de 100 ms mas fuerte de su .wav + el volumen en dB del evento) y desplaza TODOS los volumenes de esa
animacion a la vez para que el mas fuerte quede en OBJETIVO. Se respeta la mezcla dentro del ataque (el trueno
sigue por encima de la pisada), pero un ataque electrico ya no suena 15 dB por encima de uno de agua.
Se puede repetir: siempre deja lo mismo.

Uso: python nivelar_eventos.py   (desde cualquier sitio)
"""
import os, glob, json, wave
import numpy as np

OBJETIVO = -4.0          # dB del sonido mas fuerte de cada ataque (la biblioteca de golpes va en la misma liga)
ATAQUES = ('attack0', 'ataque_pisoton', 'ataque_latido', 'ataque_sobrecarga', 'ataque_mazazo', 'ataque_cuchillas')


def fuerte(ruta):
    """dB del tramo de 100 ms mas fuerte (lo que el oido nota como 'volumen' de un golpe)"""
    with wave.open(ruta) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), '<i2') / 32767
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
        n = int(w.getframerate() * 0.1)
    r = [np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, max(len(x) - n, 1), n // 2)]
    return 20 * np.log10(max(r) + 1e-9)


if __name__ == '__main__':
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for d in sorted(glob.glob(os.path.join(raiz, 'criaturas', 'propias', '*.sonidos'))):
        jf = os.path.join(d, 'eventos.json')
        if not os.path.exists(jf):
            continue
        with open(jf, encoding='utf-8') as f:
            ev = json.load(f)
        cambios = []
        for a in ATAQUES:
            lista = ev.get(a, [])
            medidos = [fuerte(os.path.join(d, e[1] + '.wav')) + (float(e[2]) if len(e) > 2 else 0.0)
                       for e in lista if os.path.exists(os.path.join(d, e[1] + '.wav'))]
            if not medidos:
                continue
            k = round(OBJETIVO - max(medidos), 1)
            if abs(k) < 0.05:
                continue
            for e in lista:
                g = round((float(e[2]) if len(e) > 2 else 0.0) + k, 1)
                if len(e) > 2:
                    e[2] = g
                else:
                    e.append(g)
            cambios.append('%s %+.1f' % (a, k))
        if cambios:
            with open(jf, 'w', encoding='utf-8') as f:
                json.dump(ev, f, indent=1)
        print('%-24s %s' % (os.path.basename(d), ', '.join(cambios) or 'ya nivelado'))
