"""Cota a planta sozinho, no padrão das aulas (Prof. Marcello Dório) e das plantas do Arthur.

    python3 cotas.py planta.dxf --escala 1:50 [--janela x0 y0 x1 y1] [--texto-mm 2]

  - corrente de cotas em cada lado da casa: parede | cômodo | parede ..., de face a face;
  - por fora dela, a cota TOTAL; recuo da fachada vira uma cota só;
  - cômodo que não aparece em nenhum lado ganha cota por dentro (hall, banheiro do meio);
  - estilo "ModeloArthur": traço oblíquo, texto = mm no papel x escala / 1000, JIS, centrado,
    alinhado com a linha, vírgula. Desenho em metros: 0,00. Desenho em centímetros: sem casas.
Grava uma CÓPIA (<nome>_cotas.dxf e .png). Só salva se todas as conferências fecharem.
"""
import argparse
import os
import sys
import tempfile

import ezdxf
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
from shapely.geometry import LineString
from shapely.ops import unary_union

import importar_planta as ip

ESTILO, LAYER = "ModeloArthur", "COTAS"


def preparar(caminho, janela=None):
    """Cópia com a unidade certa e, se tudo estiver numa layer só, porta separada de parede."""
    doc = ezdxf.readfile(caminho)
    ms = doc.modelspace()
    porta = [e for e in ms.query("ARC") if not ip.layer_tem(e.dxf.layer, ip.CHAVES_PAREDE)]
    if janela:
        x1, y1, x2, y2 = janela
        porta = [e for e in porta if x1 <= e.dxf.center.x <= x2 and y1 <= e.dxf.center.y <= y2]
    porta = [e for e in porta if ip.layer_tem(e.dxf.layer, ("PORTA", "DOOR"))] or porta
    aviso = None
    # porta tem de 55 a 125 cm: é ela que diz a unidade, o cabeçalho do arquivo pode mentir. Conta quantos
    # arcos dariam porta em cada unidade
    conta = {cod: sum(0.54 * k <= e.dxf.radius <= 1.26 * k for e in porta) for cod, k in ((6, 1.0), (5, 100.0), (4, 1000.0))}
    dito = doc.header.get("$INSUNITS", 0)
    # ferragem e dobradiça têm arcos menores que a folha: vale a maior unidade que dá porta
    cod = next((c for c in (4, 5, 6) if conta[c]), None)
    if cod and not conta.get(dito):
        nome = {6: "metros", 5: "centímetros", 4: "milímetros"}[cod]
        if dito:
            r = next(e.dxf.radius for e in porta if 0.54 <= e.dxf.radius / {6: 1.0, 5: 100.0, 4: 1000.0}[cod] <= 1.26)
            aviso = f"o arquivo diz outra unidade, mas a porta de raio {r:g} mostra que é em {nome}"
        doc.header["$INSUNITS"] = cod
    uma_layer = not any(ip.layer_tem(e.dxf.layer, ip.CHAVES_PAREDE) for e in ms)
    m = {6: 1.0, 5: 100.0, 4: 1000.0}.get(doc.header.get("$INSUNITS", 0), 100.0)
    leitura = caminho
    if uma_layer or doc.header.get("$INSUNITS", 0) != dito:
        if uma_layer:
            for e in ms:
                folha = False
                if e.dxftype() == "LWPOLYLINE":
                    p = [(q[0], q[1]) for q in e.get_points()]
                    lx, ly = (max(q[i] for q in p) - min(q[i] for q in p) for i in (0, 1))
                    folha = min(lx, ly) <= 0.05 * m and max(lx, ly) <= 1.3 * m
                if e.dxftype() == "ARC" or folha:
                    e.dxf.layer = "PORTA"
                elif e.dxftype() in ("LINE", "LWPOLYLINE"):
                    e.dxf.layer = "PAREDE"
        leitura = os.path.join(tempfile.mkdtemp(), os.path.basename(caminho))
        doc.saveas(leitura)
    return leitura, m, aviso


def faces(paredes, janelas):
    """Coordenadas exatas das faces de parede (linhas verticais -> x, horizontais -> y)."""
    r = ({}, {})
    for a, b in list(paredes) + list(janelas):
        for i in (0, 1):
            if abs(a[i] - b[i]) < 1e-6 * max(1, abs(a[i])):
                v = round(a[i], 6)
                r[i][v] = r[i].get(v, 0) + abs(a[1 - i] - b[1 - i])
    return r                                              # {coordenada: comprimento total de parede nela}


def ler_casa(leitura, janela, m):
    _, ex = ip.montar(leitura, janela)
    paredes, janelas, comodos, fechos = ex[1], ex[2], ex[5], ex[11]
    fs = faces(paredes, janelas)
    origem = [min(p[i] for l in paredes for p in l) for i in (0, 1)]

    def exato(v, eixo):
        perto = [c for c in fs[eixo] if abs(c - v) <= 0.031 * m]
        # a face mais comprida
        return max(perto, key=lambda c: (fs[eixo][c], -abs(c - v))) if perto else \
            origem[eixo] + round((v - origem[eixo]) / (0.01 * m)) * 0.01 * m   # divisa sem parede: ao cm

    def limites(g, eixo):
        """Faces do cômodo sem o rebaixo da porta (vão na espessura da parede)."""
        b = g.bounds
        lo, hi = b[eixo], b[eixo + 2]

        def corte(v):
            q = [(v, b[1] - m), (v, b[3] + m)] if eixo == 0 else [(b[0] - m, v), (b[2] + m, v)]
            return LineString(q).intersection(g).length

        def tem_parede(v):
            """Metade do lado do cômodo tem parede (ou janela) nessa face? No vão da porta não tem."""
            o = 1 - eixo
            tot = sum(max(0, min(max(p[o], q[o]), b[o + 2]) - max(min(p[o], q[o]), b[o]))
                      for p, q in list(paredes) + list(janelas)
                      if abs(p[eixo] - v) < 0.005 * m and abs(q[eixo] - v) < 0.005 * m)
            return tot >= 0.45 * (b[o + 2] - b[o])
        cheio = max(corte(lo + (hi - lo) * n / 20) for n in range(1, 20))
        # largura "de sempre" do cômodo, sem os rebaixos das portas laterais
        normal = sorted(w for w in (corte(lo + (hi - lo) * n / 40) for n in range(1, 40)) if w >= 0.6 * cheio)
        normal = normal[len(normal) // 4]
        r = []
        for ini, s in ((lo, 1), (hi, -1)):
            cand = [exato(ini, eixo)] + sorted((c for c in fs[eixo] if 0 < (c - ini) * s <= 0.31 * m),
                                               key=lambda c: (c - ini) * s)
            bons = [c for c in cand if corte(c + s * 0.03 * m) >= 0.6 * cheio]
            r.append(next((c for c in bons if tem_parede(c)), None)
                     # lado todo de porta (hall estreito): vale onde o cômodo tem a largura cheia
                     or next((c for c in bons if corte(c + s * 0.03 * m) >= 0.97 * normal), None)
                     or (bons[0] if bons else cand[0]))
        return tuple(r)
    salas = []
    for c in comodos:
        g = c.get("geo_final")
        if g is None:
            continue
        g = g.buffer(-0.2 * m, join_style=2).buffer(0.2 * m, join_style=2)   # tira fresta de batente
        if g.geom_type != "Polygon":
            g = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
        if g.is_empty:
            continue
        # varanda/cobertura sem parede: não entra na corrente da casa, é cotada por dentro
        solta = any(q.intersection(g).area >= 0.9 * g.area for q in ip.PISOS)
        salas.append({"nome": c["nome_final"], "geo": g, "solta": solta, "x": limites(g, 0), "y": limites(g, 1)})
    linhas = [LineString(s) for s in list(paredes) + list(janelas) if s[0] != s[1]]
    corpo = unary_union([s["geo"].buffer(0.02 * m, join_style=2) for s in salas if not s["solta"]]
                        + [l.buffer(0.001 * m, cap_style=2) for l in linhas]
                        + [f.buffer(0.001 * m) for f in fechos])
    # miolo das paredes e vão de porta na fachada entram no corpo
    corpo = corpo.buffer(0.62 * m, join_style=2).buffer(-0.62 * m, join_style=2)
    x0, y0 = min(l.bounds[0] for l in linhas), min(l.bounds[1] for l in linhas)
    x1, y1 = max(l.bounds[2] for l in linhas), max(l.bounds[3] for l in linhas)
    return salas, corpo, (x0, y0, x1, y1), exato


def corrente(lado, salas, caixa, exato, m):
    """Pontos da corrente de cotas de um lado: [(posição, ...)] em ordem, e as salas cotadas."""
    h = lado in ("cima", "baixo")                         # corrente horizontal?
    e, p = (0, 1) if h else (1, 0)                        # eixo da corrente / eixo da profundidade
    sent = 1 if lado in ("cima", "direita") else -1
    borda = caixa[p + 2] if sent > 0 else caixa[p]
    chave = "xy"[e], "xy"[p]
    frente = lambda s: abs(borda - s[chave[1]][1 if sent > 0 else 0])
    oposta = caixa[p] if sent > 0 else caixa[p + 2]
    na_outra = lambda s: abs(oposta - s[chave[1]][0 if sent > 0 else 1]) <= 0.45 * m
    usadas, vaos = [], []

    def de_frente(s):
        """Trecho do cômodo encostado nesta fachada (cômodo em L não é cotado inteiro)."""
        g, v = s["geo"], s[chave[1]][1 if sent > 0 else 0] - sent * 0.35 * m
        q = [(g.bounds[0] - m, v), (g.bounds[2] + m, v)] if h else [(v, g.bounds[1] - m), (v, g.bounds[3] + m)]
        t = LineString(q).intersection(g)
        t = max(getattr(t, "geoms", [t]), key=lambda k: k.length)
        a, b = s[chave[0]]
        if t.is_empty:
            return a, b
        c, d = t.bounds[e], t.bounds[e + 2]
        return (a if c - a < 0.05 * m else exato(c, e)), (b if b - d < 0.05 * m else exato(d, e))
    for s in sorted((s for s in salas if not s["solta"]), key=frente):
        a, b = de_frente(s)
        # recuada e já cotada no lado oposto: aqui ela vira uma cota só, a do recuo
        if frente(s) > 0.45 * m and na_outra(s):
            continue
        if any(min(b, d) - max(a, c) > 0.02 * m for c, d in vaos):
            continue                                      # tem outro cômodo na frente dela
        vaos.append((a, b))
        if b - a >= 0.5 * (s[chave[0]][1] - s[chave[0]][0]):
            usadas.append(s)
    pts = {caixa[e], caixa[e + 2]}
    for v in vaos:
        pts.update(v)
    return sorted(pts), usadas


def completar(pts, corpo, lado, caixa, exato, m):
    """Trecho sem cômodo: põe a quina da fachada (recuo), para parede e recuo não se somarem."""
    h = lado in ("cima", "baixo")
    e = 0 if h else 1
    quinas = {exato(c[e], e) for g in getattr(corpo, "geoms", [corpo]) for c in g.simplify(0.01 * m).exterior.coords}
    i = 1 - e

    def fundo(v):
        q = [(v, caixa[1] - m), (v, caixa[3] + m)] if h else [(caixa[0] - m, v), (caixa[2] + m, v)]
        g = LineString(q).intersection(corpo)
        return None if g.is_empty else g.bounds[i + 2] if lado in ("cima", "direita") else g.bounds[i]

    def recuo(q):
        a, b = fundo(q - 0.04 * m), fundo(q + 0.04 * m)
        return a is None or b is None or abs(a - b) >= 0.25 * m
    quinas = {q for q in quinas if recuo(q)}              # rebaixo de porta não é recuo
    novo = list(pts)
    for a, b in zip(pts, pts[1:]):
        if b - a <= 0.31 * m:
            continue
        for q in quinas:
            # só a quina que forma a parede encostada num dos lados do trecho
            if a < q < b and (0.05 * m <= q - a <= 0.31 * m or 0.05 * m <= b - q <= 0.31 * m):
                novo.append(q)
    r = []
    for v in sorted(novo):
        if not r or v - r[-1] > 0.01 * m:
            r.append(v)
    return r


def estilo(doc, m, escala, texto_mm):
    k = m / 1.0                                           # unidades do desenho por metro
    t = texto_mm * escala / 1000 * k                      # fórmula da aula
    f = t / 0.1                                           # os outros tamanhos seguem o 1/50 da aula
    if LAYER not in doc.layers:
        doc.layers.add(LAYER, color=1)
    if "ARIAL_COTA" not in doc.styles:
        doc.styles.add("ARIAL_COTA", font="arial.ttf")
    s = doc.dimstyles.get(ESTILO) if ESTILO in doc.dimstyles else doc.dimstyles.new(ESTILO)
    s.set_arrows(blk="OBLIQUE", blk1="OBLIQUE", blk2="OBLIQUE", ldrblk="NONE")
    d = s.dxf
    d.dimtsz, d.dimasz, d.dimexe, d.dimexo = 0, 0.10 * f, 0.10 * f, 0.0625 * f
    d.dimtxt, d.dimgap, d.dimtxsty = t, 0.09 * f, "ARIAL_COTA"
    d.dimtad, d.dimjust, d.dimtih, d.dimtoh = 3, 0, 0, 0  # JIS, centrado, alinhado
    d.dimatfit, d.dimtmove, d.dimupt = 2, 1, 0            # sai o texto primeiro, com linha de chamada
    d.dimlunit, d.dimdsep, d.dimscale, d.dimlfac = 2, ord(","), 1, 1
    d.dimdec, d.dimzin = (2, 0) if m == 1.0 else (1, 8) if m == 100.0 else (0, 8)
    return t


def cotar(caminho, escala, janela=None, texto_mm=2.0, saida="saida", so_fora=False):
    leitura, m, aviso = preparar(caminho, janela)
    salas, corpo, caixa, exato = ler_casa(leitura, janela, m)
    doc = ezdxf.readfile(caminho)
    doc.header["$INSUNITS"] = {1.0: 6, 100.0: 5, 1000.0: 4}[m]
    ms = doc.modelspace()
    if ms.query("DIMENSION"):
        print("Aviso: a planta já tem cotas; as novas entram na layer COTAS.")
    t = estilo(doc, m, escala, texto_mm)
    d1, d2 = 5.0 * t, 9.0 * t                              # corrente a 10 mm e total a 18 mm no papel
    linhas_cota = []
    textos, erros, feitos = [], [], {(s["nome"], c): False for s in salas for c in "xy"}
    casas = 2 if m == 1.0 else 1 if m == 100.0 else 0

    def uma(h, a, b, linha, oa, ob, dentro=False):
        """h: horizontal; a,b: pontas; linha: posição da linha; oa/ob: de onde sai a linha de chamada."""
        p1, p2 = ((a, oa), (b, ob)) if h else ((oa, a), (ob, b))
        dim = ms.add_linear_dim(base=(a, linha) if h else (linha, a), p1=p1, p2=p2, angle=0 if h else 90,
                                dimstyle=ESTILO,
                                # cota por dentro: vai de parede a parede, sem linha de chamada
                                override={"dimtix": 1, **({"dimse1": 1, "dimse2": 1} if dentro else {})}, dxfattribs={"layer": LAYER})
        dim.render()
        linhas_cota.append((a, linha, b, linha) if h else (linha, a, linha, b))
        txt = f"{b - a:.{casas}f}".replace(".", ",")
        if m == 100.0 and txt.endswith(",0"):
            txt = txt[:-2]
        l = len(txt) * 0.55 * t
        c, o = (a + b) / 2, linha + (1.4 * t if h else -1.4 * t)
        textos.append((txt, (c - l / 2, o - t / 2, c + l / 2, o + t / 2) if h
                       else (o - t / 2, c - l / 2, o + t / 2, c + l / 2)))
        return round(b - a, 6)

    def borda_em(v, h, lado):
        """Fachada (ponto mais de fora do corpo) na posição v da corrente."""
        folga = 0.02 * m
        lin = [LineString([(v + q, caixa[1] - m), (v + q, caixa[3] + m)] if h else
                          [(caixa[0] - m, v + q), (caixa[2] + m, v + q)]) for q in (-folga, folga)]
        i = 1 if h else 0
        vals = []
        for g in lin:
            # a linha de chamada também não passa por cima da cobertura (lavanderia, varanda)
            c = g.intersection(unary_union([corpo] + [s["geo"] for s in salas if s["solta"]]))
            if not c.is_empty:
                vals.append(c.bounds[i + 2] if lado in ("cima", "direita") else c.bounds[i])
        if not vals:
            return caixa[i + 2] if lado in ("cima", "direita") else caixa[i]
        return exato(max(vals) if lado in ("cima", "direita") else min(vals), i)

    rel = []
    for lado in ("cima", "baixo", "esquerda", "direita"):
        h = lado in ("cima", "baixo")
        e, i = (0, 1) if h else (1, 0)
        fora = 1 if lado in ("cima", "direita") else -1
        borda = caixa[i + 2] if fora > 0 else caixa[i]
        pts, usadas = corrente(lado, salas, caixa, exato, m)
        pts = completar(pts, corpo, lado, caixa, exato, m)
        orig = [borda_em(v, h, lado) for v in pts]
        soma = [uma(h, a, b, borda + fora * d1, oa, ob)
                for a, b, oa, ob in zip(pts, pts[1:], orig, orig[1:])]
        total = uma(h, pts[0], pts[-1], borda + fora * d2,
                    *[borda + fora * (d1 + 1.6 * t)] * 2)      # chamada do total começa depois do texto da corrente
        if abs(sum(soma) - total) > 1e-4 * m or abs(total - (caixa[e + 2] - caixa[e])) > 1e-4 * m:
            erros.append(f"{lado}: soma {sum(soma)} x total {total}")
        for s in usadas:
            feitos[(s["nome"], "xy"[e])] = True
        rel.append(f"  {lado:<9}" + " + ".join(f"{v:.{casas}f}".replace(".", ",") for v in soma)
                   + f" = {total:.{casas}f}".replace(".", ","))
    # o mesmo vão (mesmas duas faces) já cotado por outro cômodo não precisa repetir
    for s in salas:
        for c in "xy":
            if any(feitos[(o["nome"], c)] and max(abs(o[c][0] - s[c][0]), abs(o[c][1] - s[c][1])) < 0.01 * m
                   for o in salas):
                feitos[(s["nome"], c)] = True
    # medida que nenhum lado mostrou: cota por dentro do cômodo, num lugar livre
    parede = unary_union([LineString(x) for x in ip.montar(leitura, janela)[1][1] if x[0] != x[1]])
    arcos = unary_union([LineString([(q.x, q.y) for q in a.flattening(0.01 * m)])
                         for a in ezdxf.readfile(leitura).modelspace().query("ARC")] or [LineString([(0, 0), (0, 1e-9)])])
    from ezdxf import bbox
    ocupado = []                                          # nomes e símbolos que já estão no desenho
    for e in ms.query("TEXT MTEXT INSERT"):
        g = bbox.extents([e], fast=True)
        if g.has_data and max(g.size.x, g.size.y) < 4 * m:
            ocupado.append((g.extmin.x, g.extmin.y, g.extmax.x, g.extmax.y))
    quinas = faces(*ip.ler(leitura, janela)[1:3])
    for s in salas:
        for c in "xy":
            if feitos[(s["nome"], c)] or so_fora:
                continue
            h = c == "x"
            a, b = s[c]
            o0, o1 = s["y" if h else "x"]
            melhor = None
            for n in range(1, 40):
                v = o0 + (o1 - o0) * n / 40
                lin = LineString([(a, v), (b, v)] if h else [(v, a), (v, b)])
                if lin.intersection(s["geo"]).length < 0.93 * lin.length:
                    continue                              # ali o cômodo é mais estreito
                meio = (a + b) / 2
                cx = ((meio - 1.4 * t, v, meio + 1.4 * t, v + 2.2 * t) if h
                      else (v - 2.2 * t, meio - 1.4 * t, v, meio + 1.4 * t))
                choque = sum(1 for _, q in textos if cx[0] < q[2] and q[0] < cx[2] and cx[1] < q[3] and q[1] < cx[3])
                # nem o texto novo sobre linha de cota, nem a linha nova sobre texto de cota
                meu = lin.bounds
                bate = lambda p, q: p[0] <= q[2] and q[0] <= p[2] and p[1] <= q[3] and q[1] <= p[3]
                choque += sum(1 for q in linhas_cota if bate(cx, q)) + sum(1 for _, q in textos
                                                                           if bate(meu, (q[0] - 0.3 * t, q[1] - 0.3 * t, q[2] + 0.3 * t, q[3] + 0.3 * t)))
                choque += sum(0.3 * bate(meu, q) + bate(cx, q) for q in ocupado)
                nota = choque * 100 + (30 if lin.buffer(0.8 * t).intersects(arcos) else 0) + abs(n - 20) / 4
                # as duas medidas vão por dentro: esta linha foge do meio, onde vai o texto da outra
                if c == "x" and not feitos[(s["nome"], "y")] and abs(v - (o0 + o1) / 2) < 2.2 * t:
                    nota += 100
                if any(abs(v - f) < 0.5 * t for f in quinas[1 if h else 0]):
                    nota += 15                            # linha de cota não continua uma quina de parede
                if min(v - o0, o1 - v) < 1.9 * t:
                    nota += 20
                if melhor is None or nota < melhor[0]:
                    melhor = (nota, v)
            if melhor is None:
                erros.append(f"{s['nome']}: sem lugar para a cota de {'largura' if h else 'comprimento'}")
                continue
            med = uma(h, a, b, melhor[1], melhor[1], melhor[1], dentro=True)
            feitos[(s["nome"], c)] = True
            rel.append(f"  por dentro {s['nome']}: {med:.{casas}f}".replace(".", ","))
    for i, (ta, a) in enumerate(textos):
        for tb, b in textos[i + 1:]:
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                erros.append(f"texto {ta} em cima de {tb}")
    if m == 100.0:
        rel = [r_.replace(",0", "") for r_ in rel]
    print("\n".join(rel))
    if aviso:
        print("Unidade:", aviso)
    if so_fora:
        print("Só as cotas de fora (planta que vai receber a elétrica).")
        feitos = {}
    else:
        print(f"{len(salas)} cômodos, todos com as duas medidas: {'sim' if all(feitos.values()) else 'NÃO'}")
    print(f"Texto: {texto_mm:g} mm x {escala} / 1000 = {texto_mm * escala / 1000:g} m")
    if erros or not all(feitos.values()):
        sys.exit("NÃO SALVO:\n  " + "\n  ".join(erros or ["cômodo sem cota"]))
    os.makedirs(saida, exist_ok=True)
    base = os.path.join(saida, os.path.splitext(os.path.basename(caminho))[0] + "_cotas")
    doc.saveas(base + ".dxf")
    import pontos_na_planta as pp
    f = d2 + 3 * t
    pp._png_cad(base + ".dxf", base + ".png",
                (caixa[0] - f, caixa[1] - f, caixa[2] + f, caixa[3] + f), m, recorte=True)
    print(f"Salvo: {base}.dxf e .png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--escala", required=True, help="escala da planta, quem informa é o Arthur (ex.: 1:50)")
    ap.add_argument("--janela", nargs=4, type=float)
    ap.add_argument("--texto-mm", type=float, default=2.0)
    ap.add_argument("--so-fora", action="store_true",
                    help="sem cotas por dentro dos cômodos: usar antes do projeto elétrico (menos poluição)")
    ap.add_argument("--saida", default="saida")
    a = ap.parse_args()
    cotar(a.dxf, float(a.escala.replace("/", ":").split(":")[1]), a.janela, a.texto_mm, a.saida, a.so_fora)
