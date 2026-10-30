"""Confere com a geometria REAL do AutoCAD que nenhum eletroduto (spline) cruza ou passa
por cima de um bloco de risquinhos (traços / linha-base) ou de um texto (nº, bitola, letra,
rótulos de tomada/interruptor). O traço de ligação pode nascer sobre o PRÓPRIO eletroduto.
Textos: a caixa real (GetBoundingBox, com 1 cm de folga) vira um retângulo temporário que
é testado contra a spline e apagado em seguida.
"""
import math

import pythoncom
import win32com.client as w
from win32com.client import VARIANT

from casa_layout import OUT, R, find_doc

FOLGA = 1.0


def _caixa(e):
    mn, mx = e.GetBoundingBox()
    return (mn[0], mn[1], mx[0], mx[1])


def _toca(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def verificar(doc, listar=12):
    ms = doc.ModelSpace
    splines, linhas, textos = [], [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        on, lay = R(lambda: e.ObjectName), R(lambda: e.Layer)
        if lay == "ELETRODUTOS" and on == "AcDbSpline":
            splines.append((e, R(_caixa, e)))
        elif lay == "ELETRODUTOS" and on == "AcDbLine":
            linhas.append((e, R(_caixa, e)))
        elif lay in ("TEXTO ELETRICO", "TEXTO") and on == "AcDbText":
            textos.append((e, R(_caixa, e)))
    problemas = []
    temp = []
    # raminho (traço de ligação): linha com uma ponta na ponta de uma linha-base de grupo
    # linha-base = horizontal com risquinhos verticais atravessando/nascendo nela
    verts = [(l.StartPoint[0], min(l.StartPoint[1], l.EndPoint[1]), max(l.StartPoint[1], l.EndPoint[1]))
             for l, _ in linhas if abs(l.StartPoint[0] - l.EndPoint[0]) < 1e-6]

    def eh_base(l):
        if abs(l.StartPoint[1] - l.EndPoint[1]) > 1e-6:
            return False
        y = l.StartPoint[1]
        x1, x2 = sorted((l.StartPoint[0], l.EndPoint[0]))
        return any(x1 < x < x2 and y0 - 1e-6 <= y <= y1 + 1e-6 for x, y0, y1 in verts)
    bases = [l for l, _ in linhas if eh_base(l)]
    pontas_base = [(b.StartPoint[0], b.StartPoint[1]) for b in bases] + \
                  [(b.EndPoint[0], b.EndPoint[1]) for b in bases]

    def ponta_livre_do_raminho(l):
        a = (l.StartPoint[0], l.StartPoint[1])
        b = (l.EndPoint[0], l.EndPoint[1])
        if any(math.dist(b, q) < 1e-3 for q in pontas_base) and \
                not any(math.dist(a, q) < 1e-3 for q in pontas_base):
            return a
        if any(math.dist(a, q) < 1e-3 for q in pontas_base) and \
                not any(math.dist(b, q) < 1e-3 for q in pontas_base):
            return b
        return None
    try:
        for s, cs in splines:
            for l, cl in linhas:
                if not _toca(cs, cl):
                    continue
                it = list(R(s.IntersectWith, l, 0))
                livre = ponta_livre_do_raminho(l)
                for k in range(0, len(it), 3):
                    q = (it[k], it[k + 1])
                    # raminho nascendo sobre o eletroduto (sua ponta livre): permitido
                    if livre is not None and math.dist(q, livre) < 0.05:
                        continue
                    problemas.append(("risquinho", round(q[0], 1), round(q[1], 1)))
            for t, ct in textos:
                r = (ct[0] - FOLGA, ct[1] - FOLGA, ct[2] + FOLGA, ct[3] + FOLGA)
                if not _toca(cs, r):
                    continue
                pts = [r[0], r[1], r[2], r[1], r[2], r[3], r[0], r[3]]
                pl = R(ms.AddLightWeightPolyline,
                       VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in pts]))
                R(setattr, pl, "Closed", True)
                temp.append(pl)
                it = list(R(s.IntersectWith, pl, 0))
                if it:
                    problemas.append((f"texto '{t.TextString}'", round(it[0], 1), round(it[1], 1)))
    finally:
        for pl in temp:
            R(pl.Delete)
    print(f"  cruzamentos de eletroduto com risquinho/texto (geometria real): {len(problemas)}")
    for p in problemas[:listar]:
        print("   ", p)
    return len(problemas)


if __name__ == "__main__":
    verificar(find_doc(w.GetActiveObject("AutoCAD.Application"), OUT))
