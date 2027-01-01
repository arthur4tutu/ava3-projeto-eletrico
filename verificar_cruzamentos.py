"""Confere com a geometria REAL do desenho que nenhum eletroduto (spline) cruza ou passa
por cima de um bloco de risquinhos (traços / linha-base) ou de um texto (nº, bitola, letra,
rótulos de tomada/interruptor). O traço de ligação pode nascer sobre o PRÓPRIO eletroduto.
Textos: a caixa real (com 1 cm de folga) é testada contra a spline.
"""
import math

from casa_layout import caixa_texto_real as caixa_texto
from conectar_eletrodutos import _caixa_pts, _toca, curva_real, inter_poli, ret_pts

AZUL = 143         # cor do tronco (fiacao.AZUL)
FOLGA = 1.0


def verificar(doc, listar=40):
    ms = doc.modelspace()
    splines, linhas, textos, azul = [], [], [], []
    for e in ms:
        t, lay = e.dxftype(), e.dxf.layer
        if lay == "ELETRODUTOS" and t == "SPLINE":
            c = curva_real(e)
            splines.append((c, _caixa_pts(c)))
            azul.append(e.dxf.color == AZUL)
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
                if livre is not None and math.dist(q, livre) < 0.15:       # até 1,5 mm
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
        # "Portas" no AVA3, "A-DOOR" em planta em inglês...
        if any(k in e.dxf.layer.upper() for k in ("PORTA", "DOOR")) and e.dxftype() in ("ARC", "LINE"):
            if e.dxftype() == "LINE":
                if math.dist(e.dxf.start, e.dxf.end) > 150:
                    continue                     # portão da garagem (vão), não é folha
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
            if azul[i] and len(pt_) > 2:
                continue        # tronco passando pelo vão da porta: só não pode cruzar a folha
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
    # texto sobre texto / texto sobre símbolo (nada sobre nada)
    n_tt = 0
    blocos = []
    for e in ms.query("INSERT"):
        if e.has_xdata("AVA3PONTO"):
            from conectar_eletrodutos import caixa_bloco
            blocos.append(caixa_bloco(e.doc, e))
    for i, (t1, c1) in enumerate(textos):
        for t2, c2 in textos[i + 1:]:
            ox = min(c1[2], c2[2]) - max(c1[0], c2[0])
            oy = min(c1[3], c2[3]) - max(c1[1], c2[1])
            menor = min((c1[2] - c1[0]) * (c1[3] - c1[1]), (c2[2] - c2[0]) * (c2[3] - c2[1])) or 1
            s1, s2 = t1.dxf.text.strip(), t2.dxf.text.strip()
            par_nl = (s1.isdigit() and s2.replace(",", "").isalpha()) or \
                (s2.isdigit() and s1.replace(",", "").isalpha())
            if par_nl and abs(c1[1] - c2[1]) < 3:
                continue          # "2e", "3k,l,m": nº + letra lado a lado no grupo, de propósito
            if ox > 0 and oy > 0 and ox * oy > 0.2 * menor:
                n_tt += 1
                problemas.append((f"texto '{t1.dxf.text}' sobre texto '{t2.dxf.text}'",
                                  round(c1[0], 1), round(c1[1], 1)))
        if t1.dxf.layer == "TEXTO":
            # nome de cômodo sobre risquinho/raminho de grupo
            for l, cl in linhas:
                if _toca(c1, cl) and (inter_poli(l, ret_pts(c1)) or
                                      (c1[0] < l[0][0] < c1[2] and c1[1] < l[0][1] < c1[3])):
                    n_tt += 1
                    problemas.append((f"nome '{t1.dxf.text}' sobre risquinho", round(c1[0], 1), round(c1[1], 1)))
                    break
            for b in blocos:
                if c1[0] < b[2] and b[0] < c1[2] and c1[1] < b[3] and b[1] < c1[3]:
                    n_tt += 1
                    problemas.append((f"nome '{t1.dxf.text}' sobre símbolo", round(c1[0], 1), round(c1[1], 1)))
    print(f"  texto sobre texto/símbolo: {n_tt}")
    print(f"  eletroduto cruzando eletroduto: {n_ee}  |  eletroduto sobre porta (arco/folha): {n_ep}"
          f"  |  texto/risquinho sobre porta: {n_tp}")
    print(f"  cruzamentos de eletroduto com risquinho/texto/eletroduto/porta (geometria real): "
          f"{len(problemas)}")
    for p in problemas[:listar]:
        print("   ", p)
    return len(problemas)
