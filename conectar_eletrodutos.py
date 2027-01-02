"""Conexão exata dos eletrodutos nos símbolos (pela geometria REAL de cada bloco).

- luminária (ADCE_LINCT) e interruptores (ADCE_INTS1 simples, ADCE_INTP1 paralelo): borda do círculo, na direção do eletroduto;
- tomada baixa/média (ADCE_TB_2P / ADCE_TM_2P): vértice (ponta) do triângulo;
- tomada alta (ADCE_TA_2PT, ar e chuveiro): saída do eixo da ponta no círculo do símbolo;
- quadro (Adce_QDG-E): borda do retângulo.

Versão DXF: o que no Windows vinha do AutoCAD (GetBoundingBox, IntersectWith, Explode,
FitPoints) aqui é calculado em Python sobre as entidades do DXF:
- curva_real(spline): a curva que o DXF descreve (pontos de controle calculados como o
  AutoCAD faz a partir dos pontos de ajuste), amostrada a cada ~0,01 cm;
- pecas_bloco(insert): o bloco "explodido" em coordenadas do desenho (sem alterar nada).
"""
import math

LAY = "ELETRODUTOS"
N_CIRC = 360            # lados do polígono que representa um círculo (desvio < 0,001 cm)
_DEFS = {}


def _pts_lw(e):
    return [(x, y, b) for x, y, _, _, b in e.get_points("xyseb")]


def geom_bloco(doc, nome):
    if nome not in _DEFS:
        b = doc.blocks.get(nome)
        ox, oy = b.block.dxf.base_point[0], b.block.dxf.base_point[1]
        circ, plin = [], []
        for e in b:
            if e.dxftype() == "CIRCLE":
                circ.append(((e.dxf.center[0] - ox, e.dxf.center[1] - oy), e.dxf.radius))
            elif e.dxftype() == "LWPOLYLINE":
                plin.append([(x - ox, y - oy) for x, y, _ in _pts_lw(e)])
        _DEFS[nome] = (circ, plin)
    return _DEFS[nome]


def info_bloco(doc, e):
    nome = e.dxf.name
    geom_bloco(doc, nome)
    p = e.dxf.insert
    return dict(nome=nome, ins=(p[0], p[1]), sx=e.dxf.get("xscale", 1.0),
                sy=e.dxf.get("yscale", 1.0), rot=math.radians(e.dxf.get("rotation", 0.0)))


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
    if b["nome"] in ("ADCE_LINCT", "ADCE_INTS1", "ADCE_INTP1"):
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


def _poli(e):
    """Pontos de uma LWPOLYLINE com os arcos (bulge) amostrados."""
    vs = _pts_lw(e)
    n = len(vs) if e.closed else len(vs) - 1
    pts = []
    for k in range(n):
        (x1, y1, b), (x2, y2, _) = vs[k], vs[(k + 1) % len(vs)]
        seg = _arco((x1, y1), (x2, y2), b)
        pts += seg if not pts else seg[1:]
    return pts


def _circ_pts(c, r, n=N_CIRC):
    return [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n))
            for k in range(n + 1)]


_CONT = {}


def contorno_local(doc, nome):
    """Contorno EXTERNO real do bloco, em coordenadas do bloco (arcos dos cantos incluídos).
    Luminária/interruptor: só o círculo (as linhas internas não são borda).
    Tomadas: polilinha do triângulo (com bulges) + círculo da tomada alta. QD: retângulo."""
    if nome in _CONT:
        return _CONT[nome]
    b = doc.blocks.get(nome)
    ox, oy = b.block.dxf.base_point[0], b.block.dxf.base_point[1]
    circ, polis = [], []
    for e in b:
        if e.dxftype() == "CIRCLE":
            circ.append(((e.dxf.center[0] - ox, e.dxf.center[1] - oy), e.dxf.radius))
        elif e.dxftype() == "LWPOLYLINE":
            polis.append([(x - ox, y - oy) for x, y in _poli(e)])
    segs = []
    if nome in ("ADCE_LINCT", "ADCE_INTS1", "ADCE_INTP1"):
        polis = []
        circ = [max(circ, key=lambda c: c[1])]
    for c, r in circ:
        pts = _circ_pts(c, r)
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
    if b["nome"] in ("ADCE_LINCT", "ADCE_INTS1", "ADCE_INTP1") or b["nome"].upper() == "ADCE_QDG-E":
        segs = contorno_local(doc, b["nome"])
        xs = [p[0] for s in segs for p in s]
        ys = [p[1] for s in segs for p in s]
        return mundo(b, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    apex = max((p for s in contorno_local(doc, b["nome"]) for p in s), key=lambda p: p[0])
    return mundo(b, apex[0], 0.0 if abs(apex[1]) < 0.05 else apex[1])


# ------------------------------------------------------------------ "explode" e caixas
def pecas_bloco(doc, e):
    """Bloco explodido (sem mexer no desenho): lista de ('circ', centro, raio) e
    ('poli', pontos) em coordenadas do desenho. Hachuras não contam (não são linha)."""
    b = info_bloco(doc, e)
    blk = doc.blocks.get(b["nome"])
    ox, oy = blk.block.dxf.base_point[0], blk.block.dxf.base_point[1]
    out = []
    for x in blk:
        t = x.dxftype()
        if t == "CIRCLE":
            c = mundo(b, x.dxf.center[0] - ox, x.dxf.center[1] - oy)
            out.append(("circ", c, x.dxf.radius * abs(b["sx"])))
        elif t == "LWPOLYLINE":
            out.append(("poli", [mundo(b, px - ox, py - oy) for px, py in _poli(x)]))
        elif t == "LINE":
            out.append(("poli", [mundo(b, x.dxf.start[0] - ox, x.dxf.start[1] - oy),
                                 mundo(b, x.dxf.end[0] - ox, x.dxf.end[1] - oy)]))
    return out


def caixa_bloco(doc, e):
    xs, ys = [], []
    for p in pecas_bloco(doc, e):
        if p[0] == "circ":
            (cx, cy), r = p[1], p[2]
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        else:
            xs += [q[0] for q in p[1]]
            ys += [q[1] for q in p[1]]
    return (min(xs), min(ys), max(xs), max(ys))


def curva_real(sp, dist=0.01):
    """Pontos sobre a spline como o DXF a descreve (pontos de controle)."""
    # monta a B-spline pelos PONTOS DE CONTROLE (o que o AutoCAD desenha). Não usar
    # construction_tool(): conforme a versão do ezdxf ela usa os fit points e dá outra
    # curva (no Windows do Arthur acusava cruzamento com porta que não existe)
    from ezdxf.math import BSpline
    cps = [(p[0], p[1], 0.0) for p in sp.control_points]
    if len(cps) > sp.dxf.degree:
        nos = list(sp.knots) or None
        pesos = list(sp.weights) or None
        try:
            bs = BSpline(cps, order=sp.dxf.degree + 1, knots=nos, weights=pesos)
            return [(v.x, v.y) for v in bs.flattening(dist, segments=32)]
        except Exception:
            pass
    return [(v.x, v.y) for v in sp.construction_tool().flattening(dist, segments=32)]


def fit_points(sp):
    return [(p[0], p[1]) for p in sp.fit_points] or curva_real(sp)


# ------------------------------------------------------------------ interseções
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


def _caixa_pts(pts):
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def _toca(a, b, m=0.0):
    return not (a[2] + m < b[0] or b[2] + m < a[0] or a[3] + m < b[1] or b[3] + m < a[1])


def inter_poli(P, Q):
    """Todos os pontos onde as polilinhas P e Q se cruzam ou se tocam (o IntersectWith)."""
    if len(P) < 2 or len(Q) < 2 or not _toca(_caixa_pts(P), _caixa_pts(Q), 1e-6):
        return []
    out = []
    cq = _caixa_pts(Q)
    for a, b in zip(P, P[1:]):
        if not _toca((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), cq, 1e-6):
            continue
        for c, d in zip(Q, Q[1:]):
            r = _inter(a, b, c, d)
            if r and not any(math.dist(r[0], q) < 1e-6 for q in out):
                out.append(r[0])
    return out


def inter_circ(P, c, r):
    """Pontos onde a polilinha P cruza o círculo (centro c, raio r) — cálculo exato."""
    out = []
    for a, b in zip(P, P[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        fx, fy = a[0] - c[0], a[1] - c[1]
        A = dx * dx + dy * dy
        if A == 0:
            continue
        B = 2 * (fx * dx + fy * dy)
        C = fx * fx + fy * fy - r * r
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        for t in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)):
            if -1e-9 <= t <= 1 + 1e-9:
                q = (a[0] + t * dx, a[1] + t * dy)
                if not any(math.dist(q, o) < 1e-6 for o in out):
                    out.append(q)
    return out


def inter_pecas(P, pecas):
    out = []
    for p in pecas:
        out += inter_circ(P, p[1], p[2]) if p[0] == "circ" else inter_poli(P, p[1])
    return out


def ret_pts(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]), (r[0], r[1])]


def _d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


# ------------------------------------------------------------------ verificações
def _splines(ms):
    return [e for e in ms.query("SPLINE") if e.dxf.layer == LAY]


def verificar_pontas(doc, tol=0.05):
    """Para cada eletroduto (spline): a ponta está NA borda real do símbolo (distância ~0)
    e a linha não entra no símbolo (interseção com o bloco explodido só na própria ponta)."""
    ms = doc.modelspace()
    blocos = []
    for e in ms.query("INSERT"):
        if e.dxf.layer in ("PONTOS ELÉTRICOS", "QUADROS_E_CAIXAS"):
            info = info_bloco(doc, e)
            info["cont"] = contorno(doc, info)
            info["pecas"] = pecas_bloco(doc, e)
            info["cx"] = caixa_bloco(doc, e)
            blocos.append(info)

    def dist_borda(p, b):
        return min(_d_pt_seg(p, c, d) for c, d in b["cont"])

    pior_vao, invasoes, n = 0.0, [], 0
    for s in _splines(ms):
        real = curva_real(s)
        fp = fit_points(s)
        for p in (fp[0], fp[-1]):
            perto = [b for b in blocos if _toca(b["cx"], (p[0], p[1], p[0], p[1]), 2.0)]
            b = min(perto or blocos, key=lambda b: dist_borda(p, b))
            vao = dist_borda(p, b)
            pior_vao = max(pior_vao, vao)
            n += 1
            for q in inter_pecas(real, b["pecas"]):
                if math.dist(q, p) > tol:
                    invasoes.append((b["nome"], round(q[0], 1), round(q[1], 1)))
    print(f"  pontas conferidas: {n}  |  maior vão ponta-borda: {pior_vao:.4f} cm  |  "
          f"invasões (linha entrando no símbolo): {len(invasoes)} {invasoes[:6] if invasoes else ''}")
    return pior_vao, len(invasoes)


def reprojetar_lideres(doc):
    """Início de cada traço de ligação dos risquinhos exatamente sobre o eletroduto."""
    ms = doc.modelspace()
    curvas = [curva_real(s) for s in _splines(ms)]
    linhas = [e for e in ms.query("LINE") if e.dxf.layer == LAY]

    def xy(v):
        return (v[0], v[1])
    horiz = [l for l in linhas if abs(l.dxf.start[1] - l.dxf.end[1]) < 1e-6 and
             math.dist(xy(l.dxf.start), xy(l.dxf.end)) > 8]
    pontas_base = [xy(l.dxf.start) for l in horiz] + [xy(l.dxf.end) for l in horiz]
    n, desloc = 0, [0.0]
    for l in linhas:
        a, b_ = xy(l.dxf.start), xy(l.dxf.end)
        if abs(a[0] - b_[0]) < 1e-6 or abs(a[1] - b_[1]) < 1e-6:
            continue
        if any(math.dist(b_, q) < 1e-3 for q in pontas_base):
            cp, fim, outro = a, "start", b_
        elif any(math.dist(a, q) < 1e-3 for q in pontas_base):
            cp, fim, outro = b_, "end", a
        else:
            continue
        # reta do traço estendida 25 cm além da ponta (o IntersectWith com extensão)
        L = math.dist(cp, outro)
        u = ((cp[0] - outro[0]) / L, (cp[1] - outro[1]) / L)
        reta = [outro, (cp[0] + u[0] * 25, cp[1] + u[1] * 25)]
        melhor = None
        for c in curvas:
            for q in inter_poli(reta, c):
                if melhor is None or math.dist(q, cp) < math.dist(melhor, cp):
                    melhor = q
        if melhor is not None and math.dist(melhor, cp) < 25:
            desloc.append(math.dist(melhor, cp))
            if math.dist(melhor, cp) > 1e-9:
                setattr(l.dxf, fim, (melhor[0], melhor[1], 0))
            n += 1
    print(f"  traços de ligação sobre a curva: {n} (maior ajuste {max(desloc):.3f} cm)")


# ------------------------------------------------------------------ entradas (bocas)
def _rot_dir(b, dx, dy):
    c, s = math.cos(b["rot"]), math.sin(b["rot"])
    return (dx * c - dy * s, dx * s + dy * c)


def portas(doc, b, n_face=3):
    """Entradas REAIS de eletroduto do símbolo: lista de (ponto, direção de saída).

    - luminária / caixa de passagem no teto: 8 bocas fixas, como a caixa octogonal real —
      4 em cruz (0°, 90°, 180°, 270°) e 4 no X entre elas (45°, 135°, 225°, 315°); o
      eletroduto sai RADIAL, reto para fora da boca. Cada boca recebe no máximo 1 eletroduto;
    - QD: 3 entradas na face voltada para o cômodo e 1 em cada ponta (furações de cima/baixo);
    - tomada: o vértice (na alta, a saída do eixo no círculo); interruptor: o ponto do círculo
      oposto à parede — uma entrada só, perpendicular à parede."""
    nome = b["nome"]
    circ, plin = geom_bloco(doc, nome)
    if nome == "ADCE_LINCT":
        (cx, cy), r = max(circ, key=lambda c: c[1])
        out = []
        for k in range(8):
            a = math.radians(45 * k)
            out.append((mundo(b, cx + r * math.cos(a), cy + r * math.sin(a)),
                        _rot_dir(b, math.cos(a), math.sin(a))))
        return out
    if nome.upper() == "ADCE_QDG-E":
        xs = [p[0] for p in plin[0]]
        ys = [p[1] for p in plin[0]]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        # bloco original do AVA3: a linha da face passa um pouco das laterais (aba); as
        # pontas ficam nas laterais do corpo do quadro (pontos abaixo da face)
        corpo = [p[0] for p in plin[0] if p[1] < y1 - 1e-6]
        if corpo:
            x0, x1 = min(corpo), max(corpo)
        ym = (y0 + y1) / 2
        L = x1 - x0
        fr = (0.2, 0.5, 0.8) if n_face == 3 else tuple((k + 0.5) / n_face for k in range(n_face))
        face = [(mundo(b, x0 + L * f, y1), _rot_dir(b, 0, 1)) for f in fr]
        pontas_ = [(mundo(b, x1, ym), _rot_dir(b, 1, 0)), (mundo(b, x0, ym), _rot_dir(b, -1, 0))]
        return face + pontas_
    if nome in ("ADCE_INTS1", "ADCE_INTP1"):
        (cx, cy), r = max(circ, key=lambda c: c[1])
        return [(mundo(b, cx + r, cy), _rot_dir(b, 1, 0))]
    # tomadas: a âncora já é a ponta real (vértice / círculo da alta)
    return [(ancora(doc, b), _rot_dir(b, 1, 0))]
