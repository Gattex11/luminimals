"""Sonidos del PHARADRAX COLT y MAX -> criaturas/propias/pharadrax_{colt,max}.sonidos/ : los del Pup (mismas animaciones, mismos
tiempos) con la voz, las pisadas y el casco MAS GRAVES cuanto mas grande.
Uso: python3 herramientas/sonido/sfx_pharadrax_mayores.py   (desde la raiz del proyecto; despues, nivelar_eventos.py)
"""
import os, shutil, wave
import numpy as np
from scipy.signal import resample

ORI = 'criaturas/propias/pharadrax_pup.sonidos/'
TONO = {'grunido': .82, 'rugido': .80, 'quejido': .84, 'gimoteo': .84, 'pisada': .80, 'golpe_arena': .82, 'casco': .84, 'toc': .84,
        'mordisco': .90, 'peonza': .90}
for forma, GRAVE in (('colt', 1.), ('max', 1.9)):
    DST = 'criaturas/propias/pharadrax_%s.sonidos/' % forma
    os.makedirs(DST, exist_ok=True)
    for f in sorted(os.listdir(ORI)):
        k = next((v for n, v in TONO.items() if f.startswith(n)), 1.) ** GRAVE if f.endswith('.wav') else 1.
        if k == 1.:
            shutil.copy(ORI + f, DST + f)
            continue
        w = wave.open(ORI + f)
        p = w.getparams()
        x = np.frombuffer(w.readframes(p.nframes), np.int16).astype(float).reshape(-1, p.nchannels)
        y = resample(x, int(len(x) / k))
        y *= abs(x).max() / max(abs(y).max(), 1)
        o = wave.open(DST + f, 'wb')
        o.setparams(p._replace(nframes=0))
        o.writeframes(np.clip(y, -32767, 32767).astype(np.int16).tobytes())
        o.close()
    print(len(os.listdir(DST)), 'archivos en', DST)
