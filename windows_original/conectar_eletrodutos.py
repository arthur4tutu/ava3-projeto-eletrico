"""Conexão exata dos eletrodutos nos símbolos (pela geometria REAL de cada bloco).

- luminária (ADCE_LINCT) e interruptor (ADCE_INTS1): borda do círculo, na direção do eletroduto;
- tomada baixa/média (ADCE_TB_2P / ADCE_TM_2P): vértice (ponta) do triângulo;
- tomada alta (ADCE_TA_2PT, ar e chuveiro): saída do eixo da ponta no círculo do símbolo;
- quadro (Adce_QDG-E): borda do retângulo.
Usado pelo fiacao.py ao desenhar; rodando este arquivo direto ele re-encosta as pontas das
splines já desenhadas e re-projeta os traços de ligação dos risquinhos sobre a curva.
"""
import math

import win32com.client as w

from casa_layout import OUT, P, R, find_doc

LAY = "ELETRODUTOS"
_DEFS = {}


def geom_bloco(doc, nome):
    if nome not in _DEFS:
        b = doc.Blocks.Item(nome)
        ox, oy = b.Origin[0], b.Origin[1]
        circ, plin = [], []
        for i in range(b.Count):
            e = b.Item(i)
            if e.ObjectName == "AcDbCircle":
                circ.append(((e.Center[0] - ox, e.Center[1] - oy), e.Radius))
            elif e.ObjectName == "AcDbPolyline":
                c = e.Coordinates
                plin.append([(c[k] - ox, c[k + 1] - oy) for k in range(0, len(c), 2)])
        _DEFS[nome] = (circ, plin)
    return _DEFS[nome]


def info_bloco(doc, e):
    p = e.InsertionPoint
    nome = e.EffectiveName
    geom_bloco(doc, nome)
    return dict(nome=nome, ins=(p[0], p[1]), sx=e.XScaleFactor, sy=e.YScaleFactor, rot=e.Rotation)


def mundo(b, x, y):
    c, s = math.cos(b["rot"]), math.sin(b["rot"])
    x, y = x * b["sx"], y * b["sy"]
    return (b["ins"][0] + x * c - y * s, b["ins"][1] + x * s + y * c)


def conexao(b, alvo):
    """Ponto de conexão no símbolo b para um eletroduto que chega vindo de 'alvo'."""
    circ, plin = _DEFS[b["nome"]]
    if b["nome"].upper() == "ADCE_QDG-E":
        ret = [mundo(b, x, y) for x, y in plin[0]]
        c = (sum(p[0] for p in ret) / len(ret), sum(p[1] for p in ret) / len(ret))
        melhor = None
        for p1, p2 in zip(ret, ret[1:] + ret[:1]):
            d1 = (c[0] - alvo[0], c[1] - alvo[1])
            d2 = (p2[0] - p1[0], p2[1] - p1[1])
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) < 1e-12:
                continue
            t = ((p1[0] - alvo[0]) * d2[1] - (p1[1] - alvo[1]) * d2[0]) / den
            u = ((p1[0] - alvo[0]) * d1[1] - (p1[1] - alvo[1]) * d1[0]) / den
            if 0 <= t <= 1 and 0 <= u <= 1 and (melhor is None or t < melhor[0]):
                melhor = (t, (alvo[0] + d1[0] * t, alvo[1] + d1[1] * t))
        return melhor[1], "borda do QD"
    if b["nome"] in ("ADCE_LINCT", "ADCE_INTS1"):
        (cx, cy), r = max(circ, key=lambda cr: cr[1])
        c = mundo(b, cx, cy)
        r *= abs(b["sx"])
        d = math.dist(c, alvo)
        return (c[0] + (alvo[0] - c[0]) / d * r, c[1] + (alvo[1] - c[1]) / d * r), "círculo"
    xs = [v[0] for v in plin[0]]
    tip_x = max(xs)
    ys = [v[1] for v in plin[0] if abs(v[0] - tip_x) < 1e-9]
    tip_y = sum(ys) / len(ys)
    if b["nome"] == "ADCE_TA_2PT" and circ:
        (cx, cy), r = circ[0]
        tip_x = cx + math.sqrt(max(r * r - (tip_y - cy) ** 2, 0))
        return mundo(b, tip_x, tip_y), "círculo da tomada alta (eixo da ponta)"
    return mundo(b, tip_x, tip_y), "vértice do triângulo"


def _arco(p1, p2, bulge, n=16):
    """Pontos do segmento de polilinha p1->p2 (com bulge = arco)."""
    if abs(bulge) < 1e-9:
        return [p1, p2]
    th = 4 * math.atan(bulge)
    ch = math.dist(p1, p2)
    ux, uy = (p2[0] - p1[0]) / ch, (p2[1] - p1[1]) / ch
    dist = (ch / 2) / math.tan(th / 2)
    cx, cy = (p1[0] + p2[0]) / 2 - uy * dist, (p1[1] + p2[1]) / 2 + ux * dist
    r = math.dist(p1, (cx, cy))
    a0 = math.atan2(p1[1] - cy, p1[0] - cx)
    return [(cx + r * math.cos(a0 + th * k / n), cy + r * math.sin(a0 + th * k / n))
            for k in range(n + 1)]


_CONT = {}


def contorno_local(doc, nome):
    """Contorno EXTERNO real do bloco, em coordenadas do bloco (arcos dos cantos incluídos).
    Luminária/interruptor: só o círculo (as linhas internas não são borda).
    Tomadas: polilinha do triângulo (com bulges) + círculo da tomada alta. QD: retângulo."""
    if nome in _CONT:
        return _CONT[nome]
    b = doc.Blocks.Item(nome)
    ox, oy = b.Origin[0], b.Origin[1]
    circ, polis = [], []
    for i in range(b.Count):
        e = b.Item(i)
        if e.ObjectName == "AcDbCircle":
            circ.append(((e.Center[0] - ox, e.Center[1] - oy), e.Radius))
        elif e.ObjectName == "AcDbPolyline":
            c = e.Coordinates
            vs = [(c[k] - ox, c[k + 1] - oy) for k in range(0, len(c), 2)]
            n = len(vs) if e.Closed else len(vs) - 1
            pts = []
            for k in range(n):
                seg = _arco(vs[k], vs[(k + 1) % len(vs)], e.GetBulge(k))
                pts += seg if not pts else seg[1:]
            polis.append(pts)
    segs = []
    if nome in ("ADCE_LINCT", "ADCE_INTS1"):
        polis = []
        circ = [max(circ, key=lambda c: c[1])]
    for (cx, cy), r in circ:
        pts = [(cx + r * math.cos(2 * math.pi * k / 96), cy + r * math.sin(2 * math.pi * k / 96))
               for k in range(97)]
        segs += list(zip(pts, pts[1:]))
    for pts in polis:
        segs += list(zip(pts, pts[1:]))
    _CONT[nome] = segs
    return segs


def contorno(doc, b):
    """Contorno real do bloco b no desenho (posição + escala + rotação da inserção)."""
    return [(mundo(b, *p), mundo(b, *q)) for p, q in contorno_local(doc, b["nome"])]


def ancora(doc, b):
    """Ponto-alvo do eletroduto: centro do círculo/retângulo; na tomada, a ponta (apex) real."""
    if b["nome"] in ("ADCE_LINCT", "ADCE_INTS1") or b["nome"].upper() == "ADCE_QDG-E":
        segs = contorno_local(doc, b["nome"])
        xs = [p[0] for s in segs for p in s]
        ys = [p[1] for s in segs for p in s]
        return mundo(b, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    _, plin = geom_bloco(doc, b["nome"])
    apex = max((p for s in contorno_local(doc, b["nome"]) for p in s), key=lambda p: p[0])
    return mundo(b, apex[0], 0.0 if abs(apex[1]) < 0.05 else apex[1])


def _inter(a, b, c, d):
    """Ponto de interseção dos segmentos a-b e c-d (ou None) e o parâmetro em a-b."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (a[0] + r[0] * t, a[1] + r[1] * t), t
    return None


def primeiro_toque(curva, segs):
    """Percorre a curva (lista de pontos) e devolve (índice, t, ponto) do 1º toque no contorno."""
    for i, (a, b) in enumerate(zip(curva, curva[1:])):
        melhor = None
        for c, d in segs:
            r = _inter(a, b, c, d)
            if r and (melhor is None or r[1] < melhor[1]):
                melhor = r
        if melhor:
            return i, melhor[1], melhor[0]
    return None


def verificar_pontas(doc, tol=0.05):
    """Para cada eletroduto (spline): a ponta está NA borda real do símbolo (distância ~0)
    e a linha não entra no símbolo (interseção com o bloco explodido só na própria ponta)."""
    ms = doc.ModelSpace
    blocos, curvas = [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.ObjectName == "AcDbBlockReference" and e.Layer in ("PONTOS ELÉTRICOS",
                                                               "QUADROS_E_CAIXAS"):
            info = info_bloco(doc, e)
            info["e"] = e
            info["cont"] = contorno(doc, info)
            blocos.append(info)
        elif e.Layer == LAY and e.ObjectName == "AcDbSpline":
            curvas.append(e)

    def dist_borda(p, b):
        from fiacao import _d_pt_seg
        return min(_d_pt_seg(p, c, d) for c, d in b["cont"])

    pior_vao, invasoes, n = 0.0, [], 0
    explod = {}
    for s in curvas:
        fp = list(s.FitPoints)
        pontas = [(fp[0], fp[1]), (fp[-3], fp[-2])]
        for p in pontas:
            b = min(blocos, key=lambda b: dist_borda(p, b))
            vao = dist_borda(p, b)
            pior_vao = max(pior_vao, vao)
            n += 1
            # invasão: a spline real não pode cruzar o símbolo em outro ponto além da ponta
            if id(b) not in explod:
                pecas = [w.Dispatch(x) for x in R(b["e"].Explode)]
                explod[id(b)] = pecas
            for peca in explod[id(b)]:
                if peca.ObjectName not in ("AcDbCircle", "AcDbPolyline", "AcDbArc", "AcDbLine"):
                    continue
                try:
                    it = list(s.IntersectWith(peca, 0))
                except Exception:
                    continue
                for k in range(0, len(it), 3):
                    q = (it[k], it[k + 1])
                    if math.dist(q, p) > tol:
                        invasoes.append((b["nome"], round(q[0], 1), round(q[1], 1)))
    for pecas in explod.values():          # apaga as cópias explodidas temporárias
        for peca in pecas:
            R(peca.Delete)
    print(f"  pontas conferidas: {n}  |  maior vão ponta-borda: {pior_vao:.4f} cm  |  "
          f"invasões (linha entrando no símbolo): {len(invasoes)} {invasoes[:6] if invasoes else ''}")
    return pior_vao, len(invasoes)


def reprojetar_lideres(doc):
    """Início de cada traço de ligação dos risquinhos exatamente sobre o eletroduto."""
    ms = doc.ModelSpace
    curvas, linhas = [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.Layer != LAY:
            continue
        if e.ObjectName in ("AcDbSpline", "AcDbPolyline"):
            curvas.append(e)
        elif e.ObjectName == "AcDbLine":
            linhas.append(e)
    horiz = [l for l in linhas if abs(l.StartPoint[1] - l.EndPoint[1]) < 1e-6 and l.Length > 8]
    pontas_base = [(l.StartPoint[0], l.StartPoint[1]) for l in horiz] + \
                  [(l.EndPoint[0], l.EndPoint[1]) for l in horiz]
    n, desloc = 0, [0.0]
    for l in linhas:
        a, b_ = (l.StartPoint[0], l.StartPoint[1]), (l.EndPoint[0], l.EndPoint[1])
        if abs(a[0] - b_[0]) < 1e-6 or abs(a[1] - b_[1]) < 1e-6:
            continue
        if any(math.dist(b_, q) < 1e-3 for q in pontas_base):
            cp, fim = a, "StartPoint"
        elif any(math.dist(a, q) < 1e-3 for q in pontas_base):
            cp, fim = b_, "EndPoint"
        else:
            continue
        melhor = None
        for s in curvas:
            try:
                inter = list(l.IntersectWith(s, 1))
            except Exception:
                continue
            for k in range(0, len(inter), 3):
                q = (inter[k], inter[k + 1])
                if melhor is None or math.dist(q, cp) < math.dist(melhor, cp):
                    melhor = q
        if melhor is not None and math.dist(melhor, cp) < 25:
            desloc.append(math.dist(melhor, cp))
            if math.dist(melhor, cp) > 1e-9:
                R(setattr, l, fim, P(*melhor))
            n += 1
    print(f"  traços de ligação sobre a curva: {n} (maior ajuste {max(desloc):.2f} cm)")


def conferir_pontas(doc):
    """Distância de cada ponta de eletroduto ao ponto de conexão exato do símbolo."""
    ms = doc.ModelSpace
    blocos, curvas = [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.ObjectName == "AcDbBlockReference" and e.Layer in ("PONTOS ELÉTRICOS",
                                                               "QUADROS_E_CAIXAS"):
            blocos.append(info_bloco(doc, e))
        elif e.Layer == LAY and e.ObjectName == "AcDbSpline":
            curvas.append(e)
    pior, n = 0.0, 0
    for s in curvas:
        fp = list(s.FitPoints)
        pts = [(fp[k], fp[k + 1]) for k in range(0, len(fp), 3)]
        for idx, viz in ((0, 1), (len(pts) - 1, len(pts) - 2)):
            b = min(blocos, key=lambda b: abs(math.dist(conexao(b, pts[viz])[0], pts[idx])))
            pior = max(pior, math.dist(conexao(b, pts[viz])[0], pts[idx]))
            n += 1
    print(f"  pontas conferidas: {n}  |  maior distância ao símbolo: {pior:.4f} cm")
    return pior


if __name__ == "__main__":
    doc = find_doc(w.GetActiveObject("AutoCAD.Application"), OUT)
    reprojetar_lideres(doc)
    conferir_pontas(doc)
