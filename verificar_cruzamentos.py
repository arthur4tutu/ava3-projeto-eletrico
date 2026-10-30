"""Confere com a geometria REAL do desenho que nenhum eletroduto (spline) cruza ou passa
por cima de um bloco de risquinhos (traços / linha-base) ou de um texto (nº, bitola, letra,
rótulos de tomada/interruptor). O traço de ligação pode nascer sobre o PRÓPRIO eletroduto.
Textos: a caixa real (com 1 cm de folga) é testada contra a spline.
"""
import math

from casa_layout import caixa_texto
from conectar_eletrodutos import _caixa_pts, _toca, curva_real, inter_poli, ret_pts

FOLGA = 1.0


def verificar(doc, listar=12):
    ms = doc.modelspace()
    splines, linhas, textos = [], [], []
    for e in ms:
        t, lay = e.dxftype(), e.dxf.layer
        if lay == "ELETRODUTOS" and t == "SPLINE":
            c = curva_real(e)
            splines.append((c, _caixa_pts(c)))
        elif lay == "ELETRODUTOS" and t == "LINE":
            p = [(e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])]
            linhas.append((p, _caixa_pts(p)))
        elif lay in ("TEXTO ELETRICO", "TEXTO") and t == "TEXT":
            textos.append((e, caixa_texto(e)))
    problemas = []
    # raminho (traço de ligação): linha com uma ponta na ponta de uma linha-base de grupo
    # linha-base = horizontal com risquinhos verticais atravessando/nascendo nela
    verts = [(l[0][0], min(l[0][1], l[1][1]), max(l[0][1], l[1][1]))
             for l, _ in linhas if abs(l[0][0] - l[1][0]) < 1e-6]

    def eh_base(l):
        if abs(l[0][1] - l[1][1]) > 1e-6:
            return False
        y = l[0][1]
        x1, x2 = sorted((l[0][0], l[1][0]))
        return any(x1 < x < x2 and y0 - 1e-6 <= y <= y1 + 1e-6 for x, y0, y1 in verts)
    bases = [l for l, _ in linhas if eh_base(l)]
    pontas_base = [b[0] for b in bases] + [b[1] for b in bases]

    def ponta_livre_do_raminho(l):
        a, b = l
        if any(math.dist(b, q) < 1e-3 for q in pontas_base) and \
                not any(math.dist(a, q) < 1e-3 for q in pontas_base):
            return a
        if any(math.dist(a, q) < 1e-3 for q in pontas_base) and \
                not any(math.dist(b, q) < 1e-3 for q in pontas_base):
            return b
        return None
    for s, cs in splines:
        for l, cl in linhas:
            if not _toca(cs, cl):
                continue
            livre = ponta_livre_do_raminho(l)
            for q in inter_poli(s, l):
                # raminho nascendo sobre o eletroduto (sua ponta livre): permitido
                if livre is not None and math.dist(q, livre) < 0.05:
                    continue
                problemas.append(("risquinho", round(q[0], 1), round(q[1], 1)))
        for t, ct in textos:
            r = (ct[0] - FOLGA, ct[1] - FOLGA, ct[2] + FOLGA, ct[3] + FOLGA)
            if not _toca(cs, r):
                continue
            it = inter_poli(s, ret_pts(r))
            if it:
                problemas.append((f"texto '{t.dxf.text}'", round(it[0][0], 1), round(it[0][1], 1)))
    # eletroduto x eletroduto (amarelo e azul, todos com todos) e eletroduto x porta
    portas_ = []
    for e in ms:
        if e.dxf.layer == "Portas" and e.dxftype() in ("ARC", "LINE"):
            if e.dxftype() == "LINE":
                portas_.append([(e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])])
            else:
                portas_.append([(v.x, v.y) for v in e.flattening(0.05)])
    n_ee = n_ep = 0
    for i, (s1, c1) in enumerate(splines):
        for s2, c2 in splines[i + 1:]:
            if _toca(c1, c2):
                for q in inter_poli(s1, s2):
                    n_ee += 1
                    problemas.append(("eletroduto x eletroduto", round(q[0], 1), round(q[1], 1)))
        for pt_ in portas_:
            for q in inter_poli(s1, pt_):
                n_ep += 1
                problemas.append(("eletroduto x porta", round(q[0], 1), round(q[1], 1)))
    # texto (nomes, áreas, nº, bitolas) e risquinhos também não ficam sobre porta
    n_tp = 0
    for t, ct in textos:
        for pt_ in portas_:
            if inter_poli(pt_, ret_pts(ct)):
                n_tp += 1
                problemas.append((f"texto '{t.dxf.text}' sobre porta", round(ct[0], 1), round(ct[1], 1)))
                break
    for l, cl in linhas:
        for pt_ in portas_:
            q = inter_poli(l, pt_)
            if q:
                n_tp += 1
                problemas.append(("risquinho sobre porta", round(q[0][0], 1), round(q[0][1], 1)))
                break
    print(f"  eletroduto cruzando eletroduto: {n_ee}  |  eletroduto sobre porta (arco/folha): {n_ep}"
          f"  |  texto/risquinho sobre porta: {n_tp}")
    print(f"  cruzamentos de eletroduto com risquinho/texto/eletroduto/porta (geometria real): "
          f"{len(problemas)}")
    for p in problemas[:listar]:
        print("   ", p)
    return len(problemas)
