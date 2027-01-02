"""Etapa 2 da leitura de planta: põe os pontos elétricos em cima da planta do ARQUITETO.

Lê o DXF do arquiteto com o importar_planta.py e grava uma CÓPIA com:
  - luminária (bloco ADCE_LINCT) no centro de cada cômodo, pelo macete das diagonais do
    Arthur (de face interna a face interna; cômodo em L/inclinado: retângulo principal);
  - tomadas (bloco ADCE_TB_2P) espalhadas nas paredes de cada cômodo, na quantidade da
    previsão da NBR 5410, longe das portas (abertura e giro da folha) e fora das divisas
    sem parede;
  - a potência escrita em cada ponto.

O arquivo original do arquiteto NUNCA é alterado: a saída é saida/<nome>_pontos.dxf.
Interruptores e eletrodutos ficam para a etapa 3.

Uso:
    py pontos_na_planta.py planta.dxf
    py pontos_na_planta.py planta.dxf --janela X1 Y1 X2 Y2
"""
import os
import re
import argparse
import math

import ezdxf
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
import normas
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import importar_planta as ip

REF_AVA3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "referencia",
                        "AVA3_RESIDENCIAL_2026_ARTHUR.dxf")
BLOCOS = ["ADCE_LINCT", "ADCE_TB_2P", "ADCE_INTS1", "ADCE_TM-IT1", "ADCE_TM_2P", "ADCE_TA_2PT",
          "Adce_QDG-E", "ADCE_CP-ALV-70x70"]
ESC_QD_CM = 54
ESC_LUZ_CM = 71.144          # escalas do AVA3 (desenho em cm)
ESC_TOMADA_CM = 81
H_TEXTO_LUZ_CM = 5.4
H_POT_TOMADA_CM = 4.03
LAYER_PONTOS = "PONTOS ELÉTRICOS"
LAYER_EXTERNOS = "PONTOS EXTERNOS"
# área externa SEM TETO (área verde, jardim, quintal): luz de jardim no lugar da luminária
# de teto (pedido do Arthur, 10/12/2026). Potência: "uns 70 W" cada (valor do Arthur,
# tirado da vida real) — mudar aqui se ele definir outro.
W_LUZ_JARDIM = 70
ARANDELA_A_CADA_M = 4.0      # arandelas no muro, repartindo em partes iguais
MURO_MIN_ARANDELA_M = 3.0    # muro mais curto que isso fica só com o espeto do canto
BALIZADOR_A_CADA_M = 1.5     # fileira de balizadores marcando o caminho pelo meio
SEM_TETO = ("AREA VERDE", "SEM COBERTURA", "JARDIM", "QUINTAL")
LAYER_TEXTO = "TEXTO ELETRICO"
LAYER_DIAGONAIS = "CONFERENCIA DIAGONAIS"   # não imprime
FOLGA_CANTO_CM = 30          # tomada longe do canto
FOLGA_PORTA_CM = 15          # além da abertura da porta
MAX_W_LAMPADA = 300          # W por luminária: passou disso, mais uma (640 W = 3)
COMPRIDO_M = 7.5             # cômodo com lado maior ≥ 7,5 m e 2,5x mais comprido que largo: 2 luzes
COMPRIDO_RAZAO = 2.5
EXTERNOS = ("VARANDA", "GARAGEM", "QUINTAL", "AREA VERDE", "SEM COBERTURA", "JARDIM", "SACADA")
INT_DO_BATENTE_M = 0.15      # interruptor a 15 cm do batente, do lado do trinco
QUARTOS = ("QUARTO", "SUITE", "DORM")
CIRCULACAO = ("CIRC", "CORREDOR", "HALL", "PASSAGEM")
SOCIAL = ("SALA", "JANTAR", "ESTAR", "CIRC", "CORREDOR", "HALL", "COZINHA", "COPA")


APP_PONTO = "AVA3PONTO"
# TUEs (Arthur, 11/12/2026): chuveiro 5400 W / 220 V em TODO banheiro por padrão; quem
# decide é o contratante — se vier lista (--tues arquivo.json), a lista manda.
W_CHUVEIRO = 5400
H_ROTULO_TUE_CM = 10.5
BANHEIROS = ("BANH", "WC", "LAVABO", "BWC")
QD_COMUM = ("CIRC", "CORREDOR", "HALL", "PASSAGEM")
QD_ACEITA = ("SALA", "ESTAR", "JANTAR", "COZINHA", "COPA")


def marca(ref, **info):
    """Guarda no próprio ponto (XDATA) o que ele é: tipo, cômodo, potência... O programa
    de circuitos (circuitos.py) lê isso para numerar, dar letra e montar o quadro."""
    import json
    ref.set_xdata(APP_PONTO, [(1000, json.dumps(info, ensure_ascii=False))])


def faces_principais(g, m=100.0):
    """As 4 paredes principais do cômodo (face interna): de cada lado (esquerda,
    direita, baixo, cima), a parede reta MAIS COMPRIDA. O vão da porta, a fresta da
    janela, a ponta de parede e o canto chanfrado (trechos curtos) não puxam a diagonal:
    num canto chanfrado a diagonal vai até onde as duas paredes se encontrariam."""
    tol = 0.02 * m
    vert, horiz = {}, {}
    cs = list(g.exterior.coords)
    for (x1, y1), (x2, y2) in zip(cs, cs[1:]):
        if abs(x1 - x2) <= tol and abs(y1 - y2) > tol:
            k = round((x1 + x2) / 2 / tol)
            vert[k] = vert.get(k, 0) + abs(y2 - y1)
        elif abs(y1 - y2) <= tol and abs(x1 - x2) > tol:
            k = round((y1 + y2) / 2 / tol)
            horiz[k] = horiz.get(k, 0) + abs(x2 - x1)
    x0, y0, x1, y1 = g.bounds
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2

    def melhor(d, meio, menor):
        lado = {k: v for k, v in d.items() if (k * tol < meio) == menor}
        return max(lado, key=lado.get) * tol if lado else None
    esq, dir_ = melhor(vert, xm, True), melhor(vert, xm, False)
    baixo, cima = melhor(horiz, ym, True), melhor(horiz, ym, False)
    return (esq if esq is not None else x0, baixo if baixo is not None else y0,
            dir_ if dir_ is not None else x1, cima if cima is not None else y1)


def maior_retangulo(g, m=100.0):
    """Maior retângulo (eixos x/y) que cabe inteiro dentro do cômodo."""
    from shapely.prepared import prep
    from shapely.geometry import box as caixa
    tol = 0.02 * m
    dentro = prep(g.buffer(tol, join_style=2))

    def valores(vs):
        out = []
        for v in sorted(vs):
            if not out or v - out[-1] > tol:
                out.append(v)
        return out
    xs = valores(c[0] for c in g.exterior.coords)
    ys = valores(c[1] for c in g.exterior.coords)
    melhor = None
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            for k, c in enumerate(ys):
                for d in ys[k + 1:]:
                    ar = (b - a) * (d - c)
                    if (not melhor or ar > melhor[0]) and dentro.contains(caixa(a, c, b, d)):
                        melhor = (ar, (a, c, b, d))
    return melhor[1] if melhor else g.bounds


def retangulo_principal(g, m=100.0):
    """Cômodo só com paredes retas em x/y (retângulo ou L): o maior retângulo que cabe
    nele (mesma regra do casa.py, aprovada pelo Arthur). Cômodo com parede inclinada ou
    canto chanfrado: as 4 paredes principais (a diagonal vai até onde as paredes se
    encontrariam)."""
    tol = 0.02 * m
    cs = list(g.exterior.coords)
    inclinado = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(cs, cs[1:])
                    if abs(x1 - x2) > tol and abs(y1 - y2) > tol)
    if inclinado > 0.05 * g.length:
        return faces_principais(g, m)
    # nichos (vão de porta, fresta) fora: senão o maior retângulo os ignora mas a
    # simplificação dos degraus de 1 cm atrapalha
    return maior_retangulo(g.simplify(0.01 * m), m)


def encostar_nas_paredes(ret, paredes, m=100.0, comodo=None):
    """Leva cada lado do retângulo para a coordenada EXATA da face da parede no DXF do
    arquiteto (a geometria do cômodo passa por buffers de 1,5 cm e arredondamentos).
    Lado sem parede (frente da garagem): vai até a PONTA exata das paredes laterais.
    Devolve o retângulo e, para cada lado, quanto ele andou (em mm) e a origem."""
    x0, y0, x1, y1 = ret
    busca = 0.06 * m   # até 6 cm: o cômodo passa por buffers de 1,5 cm (canto inclinado anda mais)
    lados = {}

    def segs(vertical):
        for (p, q) in paredes:
            (px, py), (qx, qy) = p, q
            if vertical and abs(px - qx) < 1e-6 * m:
                yield px, min(py, qy), max(py, qy)
            elif not vertical and abs(py - qy) < 1e-6 * m:
                yield py, min(px, qx), max(px, qx)

    def ajusta(valor, vertical, a, b, baixo):
        """baixo=True: lado esquerdo/de baixo (a parede está em valor ou ANTES dele);
        baixo=False: lado direito/de cima (a parede está em valor ou DEPOIS dele)."""
        fora = lambda c: (valor - c) if baixo else (c - valor)
        # 1) a face da parede que corre junto a esse lado, para fora do retângulo
        cand = []
        for c, lo, hi in segs(vertical):
            sob0, sob1 = max(lo, a), min(hi, b)
            if not (-0.10 * m <= fora(c) <= 0.20 * m and sob1 - sob0 > 0.10 * (b - a)):
                continue
            # é a face que OLHA para o cômodo: 2 cm para dentro é cômodo, 2 cm para fora não
            t = (sob0 + sob1) / 2
            dentro_d = 0.02 * m if baixo else -0.02 * m
            pi = Point(c + dentro_d, t) if vertical else Point(t, c + dentro_d)
            po = Point(c - dentro_d, t) if vertical else Point(t, c - dentro_d)
            if comodo is None or (comodo.contains(pi) and not comodo.contains(po)):
                cand.append(c)
        if cand:
            return min(cand, key=lambda c: abs(fora(c))), "parede"
        # 2) lado aberto (frente da garagem): a ponta exata das paredes que chegam nele
        pontas = []
        for (p, q) in paredes:
            for (px, py) in (p, q):
                c, t = (px, py) if vertical else (py, px)
                if abs(c - valor) <= busca and a - busca <= t <= b + busca:
                    pontas.append(c)
        if pontas:
            return min(pontas, key=lambda c: abs(c - valor)), "ponta de parede"
        # 3) divisa sem parede na linha de uma parede (cozinha/jantar pela mureta)
        cand = [c for c, lo, hi in segs(vertical) if abs(c - valor) <= 0.10 * m]
        if cand:
            return min(cand, key=lambda c: abs(c - valor)), "linha da parede"
        return valor, "sem referência"
    nx0, o0 = ajusta(x0, True, y0, y1, True)
    nx1, o1 = ajusta(x1, True, y0, y1, False)
    ny0, o2 = ajusta(y0, False, x0, x1, True)
    ny1, o3 = ajusta(y1, False, x0, x1, False)
    lados = {"esquerda": (abs(nx0 - x0) / m * 1000, o0), "direita": (abs(nx1 - x1) / m * 1000, o1),
             "baixo": (abs(ny0 - y0) / m * 1000, o2), "cima": (abs(ny1 - y1) / m * 1000, o3)}
    return (nx0, ny0, nx1, ny1), lados


def centro_luz(g, m=100.0):
    """Macete do Arthur: cruzamento das diagonais, de canto a canto das 4 paredes
    principais do cômodo (face interna)."""
    x0, y0, x1, y1 = retangulo_principal(g, m)
    return (x0 + x1) / 2, (y0 + y1) / 2


def entradas_do_comodo(g, nome, comodos, portas, divisas, m):
    """Por onde se entra no cômodo: portas (lado do trinco = ponta da folha fechada) e
    passagens sem porta. Devolve [(segmento do vão, ponto do lado do trinco, vizinho, tipo)].
    vizinho None = a porta dá para fora da casa."""
    def quem(pt):
        for c in comodos:
            gg = c.get("geo_final")
            if gg is not None and gg.contains(pt):
                return c["nome_final"]
        return None
    out = []
    for p in portas:
        (hx, hy), (qx, qy) = p["dobradica"], p["ponta"]
        vao = LineString([(hx, hy), (qx, qy)])
        L = vao.length or 1
        mx, my = (hx + qx) / 2, (hy + qy) / 2
        nx, ny = -(qy - hy) / L, (qx - hx) / L
        lados = []
        for k in (1, -1):
            achou = None
            for dist in (0.15, 0.30, 0.45):
                achou = quem(Point(mx + k * nx * dist * m, my + k * ny * dist * m))
                if achou:
                    break
            lados.append(achou)
        if nome not in lados:
            continue
        viz = lados[1] if lados[0] == nome else lados[0]
        out.append((vao, (qx, qy), viz, "porta"))
    for d in divisas:
        if d.length < 0.3 * m or d.distance(g) > 0.05 * m:
            continue
        if any(d.centroid.distance(v.centroid) < 0.30 * m for v, *_ in out):
            continue                       # é o próprio vão de uma porta (mesmo lugar)
        a, b = d.coords[0], d.coords[-1]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        L = d.length
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        lados = []
        for k in (1, -1):
            achou = None
            for dist in (0.08, 0.15, 0.30):
                achou = quem(Point(mx + k * nx * dist * m, my + k * ny * dist * m))
                if achou:
                    break
            lados.append(achou)
        if nome not in lados:
            continue
        viz = lados[1] if lados[0] == nome else lados[0]
        out.append((d, a, viz, "passagem"))
    return out


def lado_a_lado(ms, px, py, nx, ny, Q, m, na_parede=False):
    """Dois interruptores na mesma porta (ex.: paralelo da luz + k,l,m do jardim, AVA3): UM NA
    FRENTE DO OUTRO, como a tomada com interruptor (Arthur, 12/12/2026) — o da parede encosta
    nela e o outro fica logo à frente, encostado nele. na_parede=True: o novo fica na parede e
    o que já estava ali vai para a frente (o k,l,m do jardim, de onde sai o tracejado)."""
    for e in ms.query("INSERT"):
        if e.dxf.name in ("ADCE_INTS1", "ADCE_INTP1") and \
                math.dist((e.dxf.insert.x, e.dxf.insert.y), (px, py)) < 0.10 * m:
            from conectar_eletrodutos import geom_bloco
            circ_, _ = geom_bloco(ms.doc, e.dxf.name)
            d = 2 * max(r_ for _, r_ in circ_) * abs(e.dxf.xscale)      # diâmetro do círculo
            if na_parede:
                e.dxf.insert = (e.dxf.insert.x + nx * d, e.dxf.insert.y + ny * d)
                return px, py
            return px + nx * d, py + ny * d
    return px, py


def lugar_interruptor(g, vao, Q, tinta, m, direcao=None, assentar=None, raio_max=0.60, livre=False):
    """Onde a mão vai ao entrar: na parede do cômodo, do lado do TRINCO (a folha aberta
    não cobre o interruptor), passando o batente, a 15 cm do vão — na mesma parede da
    porta, nunca dentro do vão da parede. Devolve ponto e normal para dentro do cômodo."""
    (ax_, ay_), (bx_, by_) = vao.coords[0], vao.coords[-1]
    # direção "para fora do vão" a partir do lado do trinco
    if math.hypot(Q[0] - ax_, Q[1] - ay_) < math.hypot(Q[0] - bx_, Q[1] - by_):
        ox, oy = ax_ - bx_, ay_ - by_
    else:
        ox, oy = bx_ - ax_, by_ - ay_
    Lo = math.hypot(ox, oy) or 1
    ux, uy = ox / Lo, oy / Lo
    if direcao is not None:
        ux, uy = direcao
    borda = g.exterior
    cands = []
    n = max(2, int(borda.length / (0.01 * m)))
    for k in range(n):
        s = k * borda.length / n
        q = borda.interpolate(s)
        dq = math.hypot(q.x - Q[0], q.y - Q[1])
        if dq > raio_max * m:
            continue
        ao_longo = (q.x - Q[0]) * ux + (q.y - Q[1]) * uy
        if ao_longo <= 0.05 * m and not livre:
            continue                           # do lado da dobradiça / em cima do vão
        if q.distance(tinta) > 0.04 * m:
            continue                           # não é parede (vão, janela, divisa)
        (_, _), (nx, ny) = ponto_e_direcao(g, s, m)
        torto = abs(nx * ux + ny * uy)
        if torto > 0.3 and not livre:
            continue                           # batente (dentro do vão da parede)
        if livre and dq < 0.08 * m:
            continue
        nota = (abs(ao_longo - INT_DO_BATENTE_M * m) + abs((q.x - Q[0]) * nx + (q.y - Q[1]) * ny)
                + torto * 1.0 * m)             # prefere a parede bem reta, não o recorte
        cands.append((nota, s))
    for nota, s in sorted(cands):
        p, nrm = ponto_e_direcao(g, s, m)
        if assentar is None:
            return p, nrm
        r = assentar(p, nrm)
        if r is not None:
            return r
    return None


def _segmentos_retos(paredes, tol=0.5):
    """Junta pedaços de linha de parede que continuam na mesma reta (o arquiteto às
    vezes quebra a parede em vários LINE) para medir o comprimento real da face."""
    segs = [((a[0], a[1]), (b[0], b[1])) for a, b in paredes if a != b]
    feitos = True
    while feitos:
        feitos = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                (a, b), (c, d) = segs[i], segs[j]
                L1 = LineString([a, b]); L2 = LineString([c, d])
                if L1.distance(L2) > tol:
                    continue
                v1 = (b[0] - a[0], b[1] - a[1]); v2 = (d[0] - c[0], d[1] - c[1])
                cr = abs(v1[0] * v2[1] - v1[1] * v2[0]) / (L1.length * L2.length)
                if cr > 0.01 or LineString([a, b]).distance(Point(c)) > tol \
                        and LineString([a, b]).distance(Point(d)) > tol:
                    continue
                if Point(c).distance(LineString([a, b]).interpolate(LineString([a, b]).project(Point(c)))) > tol:
                    continue
                pts = [a, b, c, d]
                ux, uy = v1[0] / L1.length, v1[1] / L1.length
                pts.sort(key=lambda q: q[0] * ux + q[1] * uy)
                segs[i] = (pts[0], pts[-1]); segs.pop(j); feitos = True
                break
            if feitos:
                break
    return [LineString(sg) for sg in segs]


def no_giro(pt, c, folga, m):
    """c cai no giro da folha? (setor entre a folha fechada e a aberta, raio = largura)."""
    (hx, hy) = pt["dobradica"]
    d = math.hypot(c.x - hx, c.y - hy)
    if d >= pt["largura"] * m + folga:
        return False
    if d < folga:
        return True
    a0 = math.atan2(pt["ponta"][1] - hy, pt["ponta"][0] - hx)
    a1 = math.atan2(pt.get("aberta", pt["ponta"])[1] - hy, pt.get("aberta", pt["ponta"])[0] - hx)
    ac = math.atan2(c.y - hy, c.x - hx)
    abre = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    rel = (ac - a0 + math.pi) % (2 * math.pi) - math.pi
    marg = math.asin(min(1.0, folga / d))
    if abre >= 0:
        return -marg <= rel <= abre + marg
    return abre - marg <= rel <= marg


NAO_MOVEL = ("PARED", "WALL", "ALVEN", "PORT", "DOOR", "JANEL", "PEITOR", "ESQUAD", "ELETR",
             "COTA", "TEXT", "PONTOS", "CONFERENCIA", "HACH", "EIXO") + ip.CHAVES_PISO_EXTERNO


def linhas_de_movel(doc):
    """Linhas retas dos móveis desenhados pelo arquiteto (qualquer layer que não seja
    parede, porta, janela, cota, texto ou elétrica)."""
    out = []
    for e in doc.modelspace():
        lay = ip.sem_acento(e.dxf.layer).upper()
        if any(k in lay for k in NAO_MOVEL):
            continue
        t = e.dxftype()
        if t == "LINE":
            a, b = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
            if a != b:
                out.append(LineString([a, b]))
        elif t == "LWPOLYLINE":
            pts = [(q[0], q[1]) for q in e.get_points()]
            if e.closed and pts:
                pts.append(pts[0])
            out += [LineString([a, b]) for a, b in zip(pts, pts[1:]) if a != b]
    return out


def pegadas_de_movel(moveis, m):
    """Área ocupada pelos móveis (armário inteiro, não só as linhas dos cabides): junta
    as linhas próximas (15 cm) e preenche o miolo."""
    from shapely.geometry import Polygon, MultiPolygon
    if not moveis:
        return Point(0, 0).buffer(0)
    blob = unary_union([l.buffer(0.15 * m, cap_style=2) for l in moveis]).buffer(-0.12 * m)
    partes = [Polygon(pg.exterior) for pg in getattr(blob, "geoms", [blob])
              if pg.geom_type == "Polygon" and not pg.is_empty]
    return unary_union(MultiPolygon(partes)) if partes else Point(0, 0).buffer(0)


def retangulos(doc, m):
    """Móveis e louças desenhados como retângulo simples (polilinha fechada): [(caixa, layer)]."""
    out = []
    for e in doc.modelspace().query("LWPOLYLINE"):
        lay = ip.sem_acento(e.dxf.layer).upper()
        pts = [(q[0], q[1]) for q in e.get_points()]
        if any(k in lay for k in NAO_MOVEL) or not e.closed or len(set(pts)) != 4:
            continue
        p = Polygon(pts)
        if p.is_valid and p.area > 0.97 * p.envelope.area:
            out.append((p.envelope, lay))
    return out


def moveis_de(g, rets, nome, m):
    """O que cada retângulo do cômodo é, pelo tamanho e pela posição (planta sem blocos):
    banheiro: 'box' (box ou banheira) e 'pia' (bancada do lavatório); lavanderia: 'maquina';
    quarto: 'criado' (criado-mudo). Devolve {tipo: [caixas]}."""
    n = ip.sem_acento(nome or "")
    out = {"box": [], "pia": [], "maquina": [], "criado": []}
    for r, _ in rets:
        if r.intersection(g).area < 0.6 * r.area or r.distance(g.exterior) > 0.12 * m:
            continue
        x0, y0, x1, y1 = r.bounds
        a, b = sorted(((x1 - x0) / m, (y1 - y0) / m))
        if any(k in n for k in BANHEIROS):
            if a >= 0.68 and b <= 2.0:
                out["box"].append(r)
            elif 0.40 <= a <= 0.65 and b >= 0.80:
                out["pia"].append(r)
        elif any(k in n for k in ("LAVANDERIA", "SERVICO", "A.S")):
            # com outro retângulo dentro (a cuba) é tanque, não máquina
            cuba = any(o is not r and r.buffer(0.01 * m).contains(o) and o.area < 0.9 * r.area for o, _ in rets)
            if a >= 0.50 and b <= 0.80 and not cuba:
                out["maquina"].append(r)
        elif any(k in n for k in QUARTOS) and 0.30 <= a and b <= 0.65:
            out["criado"].append(r)
    return out


def lugares_da_cozinha(ms, g, rets, tinta, tinta_janelas, m):
    """Tomadas MÉDIAS da cozinha, como na vida real: atrás da geladeira e até 2 acima da bancada,
    longe da cuba e do fogão. Só quando o arquiteto desenhou a bancada como contorno fechado."""
    dentro = [r for r, _ in rets if r.intersection(g).area >= 0.6 * r.area]
    bancs = []
    for e in ms.query("LWPOLYLINE"):
        if not e.closed or any(k in ip.sem_acento(e.dxf.layer).upper() for k in NAO_MOVEL):
            continue
        p = Polygon([(q[0], q[1]) for q in e.get_points()])
        x0, y0, x1, y1 = p.bounds
        if p.is_valid and p.intersection(g).area >= 0.8 * p.area and max(x1 - x0, y1 - y0) >= 1.2 * m \
                and p.distance(g.exterior) < 0.05 * m and p.area < 0.45 * g.area:
            bancs.append(p)
    if not bancs:
        return []
    banc = unary_union(bancs)
    cubas = [r for r in dentro if banc.buffer(0.01 * m).contains(r) and r.area < 0.5 * m * m]
    fogoes = []
    from ezdxf import bbox as _bb
    for e in ms.query("INSERT"):
        if any(k in ip.sem_acento(e.dxf.name).upper() for k in ("FOGAO", "COOK", "STOVE")):
            b = _bb.extents([e])
            q = box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
            if q.intersects(g):
                fogoes.append(q)
    out = []
    for r in dentro:
        x0, y0, x1, y1 = r.bounds
        a, b = sorted(((x1 - x0) / m, (y1 - y0) / m))
        if 0.55 <= a and b <= 0.95 and not r.intersects(banc) and r.distance(g.exterior) < 0.12 * m:
            s = parede_do_movel(g, r, tinta, m)
            if s is not None:
                out.append([s])                           # geladeira
                break
    nb = int(g.exterior.length / (0.05 * m))
    livres = []
    for i in range(nb):
        s = i * g.exterior.length / nb
        q = g.exterior.interpolate(s)
        if banc.distance(q) > 0.05 * m or q.distance(tinta) > 0.04 * m or q.distance(tinta_janelas) < 0.25 * m:
            continue
        (px, py), (nx, ny) = ponto_e_direcao(g, s, m)
        frente = LineString([(px, py), (px + nx * 0.55 * m, py + ny * 0.55 * m)])
        if frente.intersection(banc).length < 0.4 * m:
            continue                                      # ponta da bancada (parede de lado)
        d_ag = min([frente.distance(r) for r in cubas] or [9 * m])
        d_fg = min([frente.distance(r) for r in fogoes] or [9 * m])
        canto = min(q.distance(Point(v)) for v in g.exterior.coords)
        if d_ag >= 0.15 * m and d_fg >= 0.15 * m and canto >= 0.20 * m:
            livres.append((min(d_ag, d_fg, 0.4 * m), s, q))
    if livres:
        p1 = max(livres, key=lambda k: k[0])
        out.append([p1[1]])
        longe = [k for k in livres if k[2].distance(p1[2]) >= 0.6 * m]
        if longe:
            out.append([max(longe, key=lambda k: k[0])[1]])
    return out


def parede_do_movel(g, r, tinta, m, t=0.5):
    """Ponto da borda do cômodo atrás do móvel r (na parede em que ele encosta pelo maior
    comprimento), na fração t desse lado. Devolve a posição ao longo da borda ou None."""
    x0, y0, x1, y1 = r.bounds
    lados = [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    def nota(l_):
        q = Point((l_[0][0] + l_[1][0]) / 2, (l_[0][1] + l_[1][1]) / 2)
        return q.distance(g.exterior) - 0.05 * math.dist(*l_)
    (ax, ay), (bx, by) = min(lados, key=nota)
    s_ = g.exterior.project(Point(ax + (bx - ax) * t, ay + (by - ay) * t))
    q = g.exterior.interpolate(s_)
    if q.distance(tinta) > 0.04 * m or q.distance(r) > 0.15 * m:
        return None
    return s_


def camas_desenhadas(g, moveis, tinta, m):
    """Camas que o arquiteto desenhou no cômodo: par de linhas paralelas de 1,80 a 2,20 m
    (comprimento da cama), a 0,75–1,95 m uma da outra (solteiro a king), sem outra linha
    comprida paralela no meio. Devolve [(cabeceira_meio, eixo_u_para_os_pés, largura)].
    A cabeceira é a ponta encostada na parede."""
    ls = [l for l in moveis if 1.80 * m <= l.length <= 2.20 * m and g.contains(l.centroid)]
    camas = []
    for i, a in enumerate(ls):
        (ax, ay), (bx, by) = a.coords
        ua = ((bx - ax) / a.length, (by - ay) / a.length)
        for b in ls[i + 1:]:
            (cx, cy), (dx, dy) = b.coords
            ub = ((dx - cx) / b.length, (dy - cy) / b.length)
            if abs(ua[0] * ub[1] - ua[1] * ub[0]) > 0.02:
                continue
            larg = a.distance(b) / m
            if not 0.75 <= larg <= 2.02:
                continue
            t1 = (cx - ax) * ua[0] + (cy - ay) * ua[1]
            t2 = (dx - ax) * ua[0] + (dy - ay) * ua[1]
            lo, hi = sorted((t1, t2))
            if min(hi, a.length) - max(lo, 0) < 1.7 * m:
                continue
            meio_a, meio_b = a.interpolate(0.5, normalized=True), b.interpolate(0.5, normalized=True)
            entre = LineString([meio_a, meio_b])
            if any(o is not a and o is not b and o.length > 1.5 * m and o.intersects(entre)
                   and abs(ua[0] * (o.coords[1][1] - o.coords[0][1])
                           - ua[1] * (o.coords[1][0] - o.coords[0][0])) / o.length < 0.02
                   for o in ls):
                continue                               # tem outra cama/linha no meio
            # as duas pontas da cama (meio de cada lado curto)
            p0 = Point((a.coords[0][0] + (b.coords[0][0] if t1 < t2 else b.coords[1][0])) / 2,
                       (a.coords[0][1] + (b.coords[0][1] if t1 < t2 else b.coords[1][1])) / 2)
            p1 = Point((a.coords[1][0] + (b.coords[1][0] if t1 < t2 else b.coords[0][0])) / 2,
                       (a.coords[1][1] + (b.coords[1][1] if t1 < t2 else b.coords[0][1])) / 2)
            if p0.distance(tinta) <= p1.distance(tinta):
                cab, pes = p0, p1
            else:
                cab, pes = p1, p0
            if cab.distance(tinta) > 0.25 * m:
                continue                               # nenhuma ponta encosta em parede
            L = cab.distance(pes) or 1
            camas.append((cab, ((pes.x - cab.x) / L, (pes.y - cab.y) / L), larg))
    # tira repetidas (mesma cama achada por linhas duplicadas)
    unicas = []
    for c in camas:
        if all(c[0].distance(u[0]) > 0.3 * m for u in unicas):
            unicas.append(c)
    return unicas


def interruptor_da_cama(g, camas, porta_q, assentar, m):
    """2º interruptor do three-way ao lado da cama desenhada: em cima do criado-mudo, na
    parede da cabeceira, 25 cm além da lateral da cama. Com duas camas, prefere o meio
    entre elas; senão, o lado mais perto da porta."""
    cands = []
    for cab, (ux, uy), larg in camas:
        vx, vy = -uy, ux                                # ao longo da cabeceira
        for sg in (1, -1):
            d = (larg / 2 + 0.25) * m
            alvo = Point(cab.x + sg * vx * d, cab.y + sg * vy * d)
            entre = any(o is not None and o[0] is not cab and alvo.distance(o[0]) < (o[2] / 2 + 0.6) * m
                        for o in camas)
            nota = alvo.distance(Point(porta_q)) / m - (3.0 if entre else 0)
            cands.append((nota, alvo))
    for _, alvo in sorted(cands, key=lambda t: t[0]):
        sb = g.exterior.project(alvo)
        p, nrm = ponto_e_direcao(g, sb, m)
        if Point(p).distance(alvo) > 0.40 * m:
            continue                                    # não caiu na parede da cabeceira
        r = assentar(p, nrm)
        if r is not None:
            return r
    return None


def cabeceira(g, ents, tinta, tinta_janelas, assentar, m):
    """Quarto: deduz a parede da CABECEIRA da cama e devolve o lugar do 2º interruptor
    do three-way (ao lado da cama, sobre o criado-mudo).
    Parede da cabeceira = parede inteira (sem janela, sem porta/passagem), com pelo menos
    2,2 m (cama de casal 1,58 m + criados-mudos); entre as que servem, a mais comprida e
    mais longe da porta. O interruptor fica a 1,0 m do meio da parede, do lado da porta."""
    poly = g.simplify(0.02 * m)
    cs = list(poly.exterior.coords)
    vaos = unary_union([e[0] for e in ents]) if ents else None
    porta_q = Point(ents[0][1]) if ents else poly.centroid
    melhores = []
    for a, b in zip(cs, cs[1:]):
        aresta = LineString([a, b])
        L = aresta.length
        if L < 2.2 * m:
            continue
        amostras = [aresta.interpolate(t, normalized=True) for t in [i / 20 for i in range(1, 20)]]
        if sum(q.distance(tinta) <= 0.04 * m for q in amostras) < 0.9 * len(amostras):
            continue                                   # não é parede cheia
        if aresta.distance(tinta_janelas) < 0.15 * m:
            continue                                   # tem janela: cama não vai embaixo
        if vaos is not None and aresta.distance(vaos) < 0.30 * m:
            continue                                   # parede da porta / passagem
        nota = L + 0.5 * aresta.centroid.distance(porta_q)
        melhores.append((nota, aresta))
    for _, aresta in sorted(melhores, key=lambda t: -t[0]):
        meio = aresta.interpolate(0.5, normalized=True)
        (ax_, ay_), (bx_, by_) = aresta.coords[0], aresta.coords[-1]
        ux, uy = (bx_ - ax_) / aresta.length, (by_ - ay_) / aresta.length
        lados = sorted((1, -1), key=lambda sg: Point(meio.x + sg * ux * m, meio.y + sg * uy * m)
                       .distance(porta_q))
        for sg in lados:
            for d in (1.00, 0.95, 1.05, 0.90, 1.10):
                alvo = Point(meio.x + sg * ux * d * m, meio.y + sg * uy * d * m)
                sb = g.exterior.project(alvo)
                p, nrm = ponto_e_direcao(g, sb, m)
                r = assentar(p, nrm)
                if r is not None:
                    return r, aresta
    return None, None


def canto_morto(g, moveis, m):
    """Partes do cômodo aonde ninguém chega: vão entre o armário e a parede atrás dele
    (menos de 16 cm). Interruptor ali fica DENTRO do armário (erro do Quarto 2, 22/12/2026)."""
    if moveis is None or moveis.is_empty:
        return Polygon()
    f = 0.08 * m
    livre = g.difference(moveis.buffer(f, join_style=2))
    if livre.is_empty:
        return Polygon()
    maior = max(getattr(livre, "geoms", [livre]), key=lambda q: q.area)
    return g.difference(maior.buffer(f * 1.05, join_style=2))


def assentador(linhas, portas, g, raio, m, segs=(), moveis=None):
    """Encosta o interruptor na FACE da parede (o círculo fica todo fora da parede e
    toca a face) e recusa o lugar se o círculo tocar outra parede ou cair no giro da
    porta. Devolve (ponto de inserção, normal) ou None."""
    def f(p, nrm):
        nx, ny = nrm
        o = (p[0] + nx * 0.04 * m, p[1] + ny * 0.04 * m)
        raio_r = LineString([o, (o[0] - nx * 0.25 * m, o[1] - ny * 0.25 * m)])
        hit = raio_r.intersection(linhas)
        if hit.is_empty:
            return None
        pts = [hit] if hit.geom_type == "Point" else [gg for gg in getattr(hit, "geoms", []) if gg.geom_type == "Point"]
        if not pts:
            return None
        face = min(pts, key=lambda q: q.distance(Point(o)))
        # a face tem de ser parede de verdade: comprida (não a ponta/cabeça da parede,
        # que fica dentro do vão) e o interruptor inteiro em cima dela
        seg = min(segs, key=lambda sg: sg.distance(face)) if segs else None
        if seg is not None:
            if seg.length < 0.25 * m:
                return None
            t = seg.project(face)
            if t < raio + 0.02 * m or t > seg.length - raio - 0.02 * m:
                return None
        c = Point(face.x + nx * raio, face.y + ny * raio)
        if not g.buffer(0.03 * m).contains(c):
            return None
        if c.buffer(raio * 0.98).intersects(linhas):
            return None                                   # entra na parede
        if moveis is not None and not moveis.is_empty and c.distance(moveis) < raio + 0.01 * m:
            return None                                   # atrás de móvel (armário, cama...)
        for pt in portas:
            if no_giro(pt, c, raio + 0.02 * m, m):
                return None                               # no giro da folha da porta
        return (face.x, face.y), (nx, ny)
    return f


def trechos_livres(g, tinta, portas, m, evitar=(), moveis=None, folga_movel=0.25, folga_int=0.25,
                   exato=False):
    """Pedaços da borda do cômodo onde cabe tomada: encostados em parede, longe dos
    cantos e das portas. exato=True: da porta só vale o lado para onde a folha abre, e móvel do
    cômodo vizinho não conta (usado quando as tomadas ficariam amontoadas)."""
    borda = g.exterior
    passo = 0.05 * m
    n = max(2, int(borda.length / passo))
    proibido = [Point(e).buffer(folga_int * m) for e in evitar]   # interruptores já postos
    if moveis is not None and not moveis.is_empty:
        perto = moveis.intersection(g.buffer(0.10 * m))
        if exato:
            dentro_ = g.buffer(-0.03 * m)
            perto = unary_union([q_ for q_ in getattr(perto, "geoms", [perto]) if q_.intersects(dentro_)]
                                or [Polygon()])
        if not perto.is_empty:
            proibido.append(perto.buffer(folga_movel * m))   # móvel junto da parede (armário, cama)
    for p in portas:
        (hx, hy), (qx, qy) = p["dobradica"], p["ponta"]
        r = p["largura"] * m
        if exato:
            ax_, ay_ = p.get("aberta", p["ponta"])
            setor = Polygon([(hx, hy), (qx, qy), (qx + ax_ - hx, qy + ay_ - hy), (ax_, ay_)])
            if setor.is_valid and setor.intersection(g).area > 0.3 * setor.area:
                proibido.append(setor.buffer(FOLGA_PORTA_CM / 100 * m))
        else:
            proibido.append(Point(hx, hy).buffer(r + FOLGA_PORTA_CM / 100 * m))
        proibido.append(LineString([(hx, hy), (qx, qy)]).buffer(FOLGA_PORTA_CM / 100 * m))
    cantos = [Point(c) for c in borda.coords]
    ok = []
    for i in range(n):
        q = borda.interpolate(i * borda.length / n)
        bom = (q.distance(tinta) <= 0.04 * m
               and all(not z.contains(q) for z in proibido)
               and min(q.distance(c) for c in cantos) >= FOLGA_CANTO_CM / 100 * m)
        ok.append((i * borda.length / n, bom))
    # junta em trechos contínuos [ini, fim] (em comprimento ao longo da borda)
    trechos, ini = [], None
    for s, bom in ok + [(borda.length, False)]:
        if bom and ini is None:
            ini = s
        elif not bom and ini is not None:
            trechos.append((ini, s))
            ini = None
    return trechos


def espalhar(g, trechos, qt):
    """qt pontos espalhados por igual no comprimento livre da borda."""
    total = sum(b - a for a, b in trechos)
    if total <= 0 or qt <= 0:
        return []
    pos = []
    for k in range(qt):
        alvo = total * (k + 0.5) / qt
        for a, b in trechos:
            if alvo <= b - a:
                pos.append(a + alvo)
                break
            alvo -= b - a
    return pos


def ponto_e_direcao(g, s, m):
    borda = g.exterior
    q = borda.interpolate(s)
    q2 = borda.interpolate(min(s + 0.02 * m, borda.length))
    q1 = borda.interpolate(max(s - 0.02 * m, 0))
    dx, dy = q2.x - q1.x, q2.y - q1.y
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    if not g.contains(Point(q.x + nx * 0.05 * m, q.y + ny * 0.05 * m)):
        nx, ny = -nx, -ny
    return (q.x, q.y), (nx, ny)


def zonas_de_rota(ms, comodos, viz):
    """Casa com HALL DE ENTRADA: diz a que rota do quadro cada cômodo pertence, pelas PORTAS (as
    pessoas e os eletrodutos andam pelo mesmo caminho): hall = social; corredor ligado ao hall =
    social (a rota passa por ele); garagem e cômodo sem grupo (closet) = o do cômodo da porta.
    Fica gravado em cada ponto; circuitos e eletrodutos usam a mesma divisão."""
    import json
    nomes = [c["nome_final"] for c in comodos if c.get("geo_final") is not None]
    halls = [n for n in nomes if "HALL" in ip.sem_acento(n)]
    if not halls:
        return
    if not any("ENTRADA" in ip.sem_acento(n) for n in halls):
        # hall INTERNO (dos quartos, planta de 750 x 1095): 2 rotas. Íntima = hall e tudo que tem
        # porta para ele (quartos, banheiro); social = sala e o que se abre para ela (cozinha,
        # lavanderia)
        z = {n: "social" for n in nomes}
        for n in nomes:
            s = ip.sem_acento(n)
            if n in halls or any(k in s for k in QUARTOS) or any(
                    e[3] == "porta" and e[2] in halls for e in viz.get(n, [])):
                z[n] = "intimo"
        for e in ms.query("INSERT"):
            if e.has_xdata(APP_PONTO):
                info = json.loads(e.get_xdata(APP_PONTO)[0][1])
                if z.get(info.get("comodo")):
                    marca(e, **dict(info, zona=z[info["comodo"]]))
        for e in list(ms.query("TEXT MTEXT")):
            # a área escrita já foi usada na leitura; na planta elétrica só atrapalha (cópia)
            if re.fullmatch(r"(A ?= ?)?\d+[.,]\d+ ?M[2²]", ip.sem_acento(ip.texto_de(e)).strip()):
                ms.delete_entity(e)
        return
    z = {n: ip.ZONA(n) for n in nomes}
    portas_de = {n: [e[2] for e in viz.get(n, []) if e[3] == "porta" and e[2]] for n in nomes}
    for n in nomes:
        s = ip.sem_acento(n)
        if "HALL" in s and "ENTRADA" in s:
            z[n] = "social"
    for n in nomes:
        if any(k in ip.sem_acento(n) for k in ("CORREDOR", "CIRC")) and \
                any("ENTRADA" in ip.sem_acento(v) for v in portas_de[n]):
            z[n] = "social"
    for n in nomes:
        if (z[n] is None or "GARAG" in ip.sem_acento(n)) and portas_de[n]:
            z[n] = z.get(portas_de[n][0]) or z[n]
    for e in ms.query("INSERT"):
        if e.has_xdata(APP_PONTO):
            info = json.loads(e.get_xdata(APP_PONTO)[0][1])
            if z.get(info.get("comodo")):
                marca(e, **dict(info, zona=z[info["comodo"]]))


def em_cm(caminho):
    """Planta em mm ou em metros: trabalha numa cópia convertida para cm (padrão do AVA3 e
    "Cotas centímetros" do carimbo). O arquivo do arquiteto não é alterado."""
    import tempfile
    from ezdxf.math import Matrix44
    doc = ezdxf.readfile(caminho)
    k = {4: 0.1, 6: 100.0}.get(doc.header.get("$INSUNITS", 0))
    if k is None:
        return caminho
    mat = Matrix44.scale(k, k, k)
    for e in list(doc.modelspace()):
        velho = e.get_measurement() if e.dxftype() == "DIMENSION" else None
        e.transform(mat)
        if isinstance(velho, (int, float)):
            # o número da cota também passa para cm (3100 mm -> 310)
            novo = f"{velho * k:.1f}".rstrip("0").rstrip(".")
            antigo = f"{velho:.0f}"
            if e.dxf.get("text", "") == antigo:
                e.dxf.text = novo
            for v in (doc.blocks.get(e.dxf.geometry) if e.dxf.hasattr("geometry") else None) or []:
                if v.dxftype() == "MTEXT":
                    v.text = v.text.replace(antigo, novo)
                elif v.dxftype() == "TEXT":
                    v.dxf.text = v.dxf.text.replace(antigo, novo)
    doc.header["$INSUNITS"] = 5
    doc.header["$LTSCALE"] = doc.header.get("$LTSCALE", 1.0) * k
    destino = os.path.join(tempfile.mkdtemp(), os.path.basename(caminho))
    doc.saveas(destino)
    print(f"Planta convertida para cm (x {k:g}) numa cópia; o original não muda.")
    return destino


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--janela", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--layer-paredes", action="append")
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--duas-luzes", nargs="*", default=[], metavar="CÔMODO",
                    help="cômodos com 2 luminárias (ex.: SALA COZINHA)")
    ap.add_argument("--tues", metavar="ARQUIVO.json",
                    help="lista de TUEs do contratante (ver casas/ava3_tues.json); sem ela: "
                         "só chuveiro de 5400 W em cada banheiro")
    a = ap.parse_args()
    duas = {ip.sem_acento(n) for n in a.duas_luzes}

    a.dxf = em_cm(a.dxf)
    resultado, extra = ip.montar(a.dxf, a.janela, a.layer_paredes)
    doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin = extra[:9]
    tinta = extra[10]
    segs_parede = _segmentos_retos(paredes)
    moveis = linhas_de_movel(doc)
    moveis_u = pegadas_de_movel(moveis, m)
    # linhas soltas dos móveis viram área fina: coleção só de polígonos (linha + polígono
    # misturados quebram as contas de sobreposição)
    moveis_tudo = unary_union([moveis_u] + [l_.buffer(0.001 * m) for l_ in moveis]) if moveis else moveis_u
    linhas_parede = unary_union([LineString(pp) for pp in paredes if pp[0] != pp[1]])
    tinta_janelas = unary_union([LineString(j) for j in janelas if j[0] != j[1]] or [Point(0, 0)])
    esc = m / 100.0      # desenho em cm -> 1; em m -> 0,01; em mm -> 10

    # blocos ADCE originais do Arthur
    falta = [b for b in BLOCOS if b not in doc.blocks]
    if falta:
        from ezdxf.addons import Importer
        imp = Importer(ezdxf.readfile(REF_AVA3), doc)
        imp.import_blocks(falta)
        imp.finalize()
    if "ADCE_INTP1" not in doc.blocks:
        # interruptor PARALELO (three-way) = o círculo do ADCE_INTS1 preenchido (CLAUDE.md)
        (cx0, cy0), r0 = next(((e.dxf.center[0], e.dxf.center[1]), e.dxf.radius)
                              for e in doc.blocks["ADCE_INTS1"] if e.dxftype() == "CIRCLE")
        bp = doc.blocks.new("ADCE_INTP1")
        bp.add_circle((cx0, cy0), r0)
        h = bp.add_hatch(color=256)
        h.paths.add_edge_path().add_arc((cx0, cy0), r0, 0, 360)
    _blocos_jardim(doc)
    if APP_PONTO not in doc.appids:
        doc.appids.new(APP_PONTO)
    if "ADCE_TM-IT1P" not in doc.blocks and "ADCE_TM-IT1" in doc.blocks:
        # tomada média com interruptor PARALELO = o ADCE_TM-IT1 do Arthur com o círculo
        # do interruptor preenchido (mesma regra do ADCE_INTP1)
        bp = doc.blocks.new("ADCE_TM-IT1P")
        for e in doc.blocks["ADCE_TM-IT1"]:
            if e.dxftype() == "ATTDEF":
                continue
            bp.add_entity(e.copy())
            if e.dxftype() == "CIRCLE":
                h = bp.add_hatch(color=256)
                h.paths.add_edge_path().add_arc(e.dxf.center, e.dxf.radius, 0, 360)
    for nome, cor in ((LAYER_PONTOS, 140), (LAYER_TEXTO, 152), (LAYER_DIAGONAIS, 30),
                      (LAYER_EXTERNOS, 6)):
        if nome not in doc.layers:
            doc.layers.add(nome, color=cor)
    doc.layers.get(LAYER_DIAGONAIS).dxf.plot = 0
    ms = doc.modelspace()
    POTENCIAS = []      # (ponto x, y, normal x, y, texto da potência) — o dono de cada "100w"

    rets_mov = retangulos(doc, m)
    figura = []
    # QD primeiro (Arthur: "no meio da casa, numa parede que não conflita com nada"): o
    # centro de cargas sai da previsão da NBR de cada cômodo + as TUEs da lista; a parede
    # escolhida fica reservada (entra como "móvel") para tomada/interruptor não caírem nela
    pesos = []
    for c in comodos:
        g = c.get("geo_final")
        if g is None:
            continue
        pv = ip.previsao(c["nome_final"], g.area / m ** 2, g.length / m)
        w = (pv["iluminacao_W"] or 0) + sum(pv["tugs"])
        pesos.append((g.centroid.x, g.centroid.y, w))
    for t in _lista_tues(a.tues, comodos):
        c = next((c for c in comodos if c.get("geo_final") is not None and
                  ip.sem_acento(t["comodo"]) in ip.sem_acento(c["nome_final"] or "")), None)
        if c is not None:
            pesos.append((c["geo_final"].centroid.x, c["geo_final"].centroid.y, t["W"]))
    qd = quadro_distribuicao(pesos, comodos, portas, tinta, tinta_janelas, moveis_tudo,
                             linhas_parede, ms, figura, m, esc)
    if qd is not None:
        reserva = Point(qd).buffer(0.45 * m)
        moveis_u = unary_union([moveis_u, reserva])
        moveis_tudo = unary_union([moveis_tudo, reserva])
    # TUEs logo depois (chuveiro, ar, máquina): pegam a parede antes das tomadas comuns, e o
    # lugar delas também fica reservado
    n_tue = tues(a.tues, comodos, portas, tinta, tinta_janelas, moveis_u, linhas_parede, ms,
                 figura, m, esc, rets_mov)
    res_t = [Point(e.dxf.insert.x, e.dxf.insert.y).buffer(0.35 * m) for e in ms.query("INSERT")
             if e.has_xdata(APP_PONTO) and '"tue"' in e.get_xdata(APP_PONTO)[0][1]]
    if res_t:
        moveis_u = unary_union([moveis_u] + res_t)
        moveis_tudo = unary_union([moveis_tudo] + res_t)

    # quantos cômodos se atravessa da porta da rua até cada um (por onde as pessoas chegam)
    da_rua = {}
    viz_ = {c["nome_final"]: entradas_do_comodo(c["geo_final"], c["nome_final"], comodos, portas, ip.USADOS, m)
            for c in comodos if c.get("geo_final") is not None}
    porta_rua = None
    for n_, es_ in viz_.items():
        for e_ in es_:
            if e_[3] == "porta" and "VARANDA" not in ip.sem_acento(n_) and \
                    (e_[2] is None or "VARANDA" in ip.sem_acento(e_[2])):
                da_rua[n_] = 0
                porta_rua = porta_rua or e_[1]
    fila_ = list(da_rua)
    while fila_:
        n_ = fila_.pop(0)
        for e_ in viz_.get(n_, []):
            if e_[2] and e_[2] not in da_rua and e_[2] in viz_ and "VARANDA" not in ip.sem_acento(e_[2]):
                da_rua[e_[2]] = da_rua[n_] + 1
                fila_.append(e_[2])

    def parte_livre(vao_):
        """Maior pedaço da passagem aberta que não está tapado por móvel (bancada, sofá)."""
        r_ = vao_.difference(moveis_tudo.buffer(0.25 * m)) if not moveis_tudo.is_empty else vao_
        return max(getattr(r_, "geoms", [r_]), key=lambda q_: q_.length, default=None)

    juntos = []         # luz comandada do cômodo vizinho (espaço aberto sem parede na passagem)
    conferencia = []
    total_int = [0]
    print(f"{'CÔMODO':<22} LUZ      TOMADAS")
    n_luz = n_tom = 0
    raio_int = max(e.dxf.radius for e in doc.blocks["ADCE_INTS1"]
                   if e.dxftype() == "CIRCLE") * ESC_TOMADA_CM * esc
    for c in comodos:
        g = c.get("geo_final")
        if g is None:
            continue
        pv = ip.previsao(c["nome_final"], g.area / m ** 2, g.length / m)
        if pv["tipo"] == "externo":
            if any(k in ip.sem_acento(c["nome_final"] or "") for k in SEM_TETO):
                na, nb, ne = luzes_de_jardim(c, g, comodos, portas, ip.USADOS, tinta, tinta_janelas,
                                             ms, figura, m, esc)
                print(f"{c['nome_final']:<22} jardim: {na} arandela(s), {nb} balizador(es), "
                      f"{ne} espeto(s) de {W_LUZ_JARDIM} W = {(na + nb + ne) * W_LUZ_JARDIM} W")
                # comando do jardim: interruptor DENTRO de casa, na porta que dá para o jardim
                # (quem sai acende antes de sair). Uma caixa, 3 seções (arandelas/balizadores/
                # espetos) — as letras vão escritas ao lado (etapa dos circuitos).
                por_casa = [e for e in entradas_do_comodo(g, c["nome_final"], comodos, portas,
                                                          ip.USADOS, m)
                            if e[2] and not any(k in ip.sem_acento(e[2]) for k in SEM_TETO)]
                por_casa.sort(key=lambda e: 0 if e[3] == "porta" else 1)
                feito = False
                for vao, Q, viz, tipo in por_casa:
                    c2 = next((o for o in comodos if o.get("nome_final") == viz
                               and o.get("geo_final") is not None), None)
                    if c2 is None:
                        continue
                    g2 = c2["geo_final"]
                    ass2 = assentador(linhas_parede, portas, g2, raio_int, m, segs_parede, moveis_tudo)
                    lugar = (lugar_interruptor(g2, vao, Q, tinta, m, None, ass2)
                             or lugar_interruptor(g2, vao, Q, tinta, m, None, ass2, livre=True)
                             or lugar_interruptor(g2, vao, Q, tinta, m, None, ass2, raio_max=1.20))
                    if lugar is None:
                        continue
                    (px, py), (nx, ny) = lugar
                    px, py = lado_a_lado(ms, px, py, nx, ny, Q, m, na_parede=True)
                    _r = ms.add_blockref("ADCE_INTS1", (px, py), dxfattribs={
                        "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc,
                        "yscale": ESC_TOMADA_CM * esc, "zscale": ESC_TOMADA_CM * esc,
                        "rotation": math.degrees(math.atan2(ny, nx))})
                    marca(_r, tipo="int", comodo=viz, comanda=c["nome_final"], secoes=3)
                    figura.append(("S", px, py, nx, ny, False))
                    total_int[0] += 1
                    print(f"  comando do jardim: interruptor na {viz}, junto da porta")
                    feito = True
                    break
                if not feito:
                    print("  ! não achei parede para o interruptor do jardim — conferir")
            else:
                print(f"{c['nome_final']:<22} -        (área externa: definir com o projetista)")
            continue
        # luminária(s): macete do Arthur. Cômodo marcado com --duas-luzes: divide ao meio
        # no lado maior e faz o X em cada metade (CLAUDE.md)
        ret, lados = encostar_nas_paredes(retangulo_principal(g, m), paredes, m, g)
        rets = [ret]
        x0r, y0r, x1r, y1r = ret
        lado_maior = max(x1r - x0r, y1r - y0r) / m
        lado_menor = max(min(x1r - x0r, y1r - y0r) / m, 0.01)
        # 2 luzes (regra do Arthur, 10/12/2026): W demais para uma lâmpada só, ou cômodo
        # comprido/grande onde uma lâmpada não ilumina tudo
        dois_auto = (pv["iluminacao_W"] > MAX_W_LAMPADA
                     or (lado_maior >= COMPRIDO_M and lado_maior / lado_menor >= COMPRIDO_RAZAO))
        if ip.sem_acento(c["nome_final"] or "") in duas or dois_auto:
            rets = dividir_em_luzes(ret, max(2, math.ceil(pv["iluminacao_W"] / MAX_W_LAMPADA)))
        # a soma tem de dar a potência da NBR: reparte de 10 em 10 W (640 W em 3 = 220 + 210 + 210)
        pots = [10 * (pv["iluminacao_W"] // 10 // len(rets) + (k < pv["iluminacao_W"] // 10 % len(rets)))
                for k in range(len(rets))]
        for rr, pot in zip(rets, pots):
            cx, cy = (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2
            conferencia.append((c["nome_final"], rr, lados, (cx, cy)))
            # as 2 diagonais ficam no DXF numa layer que não imprime, para conferir no AutoCAD
            for (p1, p2) in (((rr[0], rr[1]), (rr[2], rr[3])), ((rr[0], rr[3]), (rr[2], rr[1]))):
                ms.add_line(p1, p2, dxfattribs={"layer": LAYER_DIAGONAIS})
            _r = ms.add_blockref("ADCE_LINCT", (cx, cy), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_LUZ_CM * esc, "yscale": ESC_LUZ_CM * esc,
                "zscale": ESC_LUZ_CM * esc})
            r = 0.25 * ESC_LUZ_CM * esc
            marca(_r, tipo="luz", comodo=c["nome_final"], W=pot)
            ms.add_text(f"{pot}W", height=H_TEXTO_LUZ_CM * esc, dxfattribs={
                "layer": LAYER_TEXTO}).set_placement((cx, cy - r / 2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
            n_luz += 1
            figura.append(("L", cx, cy, f"{pot}W"))
        # interruptores: onde a mão vai ao entrar no cômodo
        ents = entradas_do_comodo(g, c["nome_final"], comodos, portas, ip.USADOS, m)
        nome_s = ip.sem_acento(c["nome_final"] or "")
        if c.get("dividido"):
            # espaço aberto: passagem tapada por bancada não é entrada; entra-se pelo cômodo mais
            # perto da rua, e a mão vai à ponta da divisa mais perto da porta da rua
            livres_e = []
            for e in ents:
                if e[3] == "passagem":
                    pl = parte_livre(e[0])
                    if pl is None or pl.is_empty or pl.length < 0.60 * m:
                        print(f"  ! {c['nome_final']}: bancada/móvel fecha a passagem para {e[2]} — conferir na planta")
                        continue
                    if porta_rua:
                        e = (e[0], min((e[0].coords[0], e[0].coords[-1]),
                                       key=lambda q_: math.dist(q_, porta_rua)), e[2], e[3])
                livres_e.append(e)
            ents = sorted(livres_e, key=lambda e: da_rua.get(e[2], 99)) or ents
            if ents and ents[0][3] == "passagem" and da_rua.get(ents[0][2], 99) < da_rua.get(c["nome_final"], 0):
                pl = parte_livre(ents[0][0])
                pts_p = [Point(pl.coords[0]), Point(pl.coords[-1])]
                if min(q_.distance(tinta) for q_ in pts_p) > 0.40 * m:
                    # passa-se longe de qualquer parede: acende junto com a luz do cômodo vizinho
                    juntos.append((c["nome_final"], ents[0][2]))
        cab = None
        cab_combo = False
        refs_int = []
        camas = []
        if any(k in nome_s for k in CIRCULACAO) and len(ents) >= 2:
            # passagem: liga numa ponta e desliga na outra (three-way nas 2 entradas mais longe)
            # uma ponta é a entrada vinda da sala/jantar (quem chega acende), a outra é a
            # entrada mais longe dela
            soc_c = [e for e in ents if e[2] and any(k in ip.sem_acento(e[2])
                                                     for k in ("SALA", "JANTAR", "ESTAR", "COZINHA"))]
            rua_c = [e for e in ents if e[3] == "porta"
                     and (e[2] is None or "VARANDA" in ip.sem_acento(e[2]))]
            if rua_c:
                # hall de entrada: quem chega da rua acende na PORTA; a outra ponta é a
                # porta/passagem mais longe dela
                a_ = rua_c[0]
                b_ = max((e for e in ents if e is not a_),
                         key=lambda e: (e[3] == "porta", Point(e[1]).distance(Point(a_[1]))))
            elif soc_c:
                a_ = soc_c[0]
                b_ = max((e for e in ents if e is not a_), key=lambda e: Point(e[1]).distance(Point(a_[1])))
            else:
                pares = [(a, b) for i, a in enumerate(ents) for b in ents[i + 1:]]
                a_, b_ = max(pares, key=lambda ab: Point(ab[0][1]).distance(Point(ab[1][1])))
            escolha, bloco = [a_, b_], "ADCE_INTP1"
            # se não couber na entrada mais longe, tenta a seguinte (mais longe primeiro)
            reserva = sorted((e for e in ents if e is not a_ and e is not b_),
                             key=lambda e: -Point(e[1]).distance(Point(a_[1])))
        elif ents:
            # quem chega em casa entra pela porta da rua: o interruptor da sala fica nela
            rua = [e for e in ents if e[3] == "porta" and any(k in nome_s for k in ("SALA", "ESTAR"))
                   and (e[2] is None or any(k in ip.sem_acento(e[2]) for k in EXTERNOS))]
            rua.sort(key=lambda e: 0 if e[2] is None or "VARANDA" in ip.sem_acento(e[2]) else 1)
            def ordem(e):
                n = ip.sem_acento(e[2])
                return min(i for i, k in enumerate(SOCIAL) if k in n)
            soc = sorted([e for e in ents if e[2] and any(k in ip.sem_acento(e[2]) for k in SOCIAL)],
                         key=ordem)
            portas_ = [e for e in ents if e[3] == "porta"]
            if portas_ and not any(k in nome_s for k in SOCIAL):
                # quarto, banheiro...: a mão vai ao interruptor ao passar pela PORTA do cômodo
                soc_p = [e for e in soc if e[3] == "porta"]
                escolha = [(soc_p or portas_)[0]]
            else:
                escolha = [(rua or ents)[0]] if c.get("dividido") else [(rua or soc or portas_ or ents)[0]]
            bloco = "ADCE_INTS1"
            # PORTA PARA ÁREA SEM TETO (Arthur, 12/12/2026, AVA3: cozinha com porta para a área
            # verde): three-way entre a entrada principal e essa porta — quem chega do jardim
            # acende a luz do cômodo ali. É OUTRO interruptor, separado do k,l,m do jardim
            # (os dois ficam lado a lado nessa porta, como no AVA3).
            fora_ = [e for e in ents if e[2] and any(k in ip.sem_acento(e[2]) for k in SEM_TETO)
                     and e is not escolha[0]]
            reserva = []
            if fora_ and not any(k in nome_s for k in QUARTOS):
                escolha = [escolha[0], fora_[0]]
                bloco = "ADCE_INTP1"
                print(f"  {c['nome_final']}: three-way entre a entrada e a porta da área externa")
            if any(k in nome_s for k in QUARTOS) and not any(k in nome_s for k in ("BANH", "WC")):
                # quarto: three-way porta + cabeceira (CLAUDE.md). A cama é deduzida.
                ass_c = assentador(linhas_parede, portas, g, raio_int, m, segs_parede, moveis_tudo)

                def ass_combo(p_, n_, _a=ass_c):
                    # tomada + interruptor paralelo (ADCE_TM-IT1P, decisão do Arthur): o
                    # símbolo vai até 42 cm da parede e não pode cair em cima de móvel/parede
                    r_ = _a(p_, n_)
                    if r_ is None:
                        return None
                    (qx, qy), (ux_, uy_) = r_
                    faixa = LineString([(qx + ux_ * 0.02 * m, qy + uy_ * 0.02 * m),
                                        (qx + ux_ * 0.43 * m, qy + uy_ * 0.43 * m)]).buffer(0.09 * m, cap_style=2)
                    if faixa.intersects(moveis_tudo) or faixa.intersects(linhas_parede):
                        return None
                    return r_
                camas = camas_desenhadas(g, moveis, tinta, m)
                cab_combo = True
                cab = interruptor_da_cama(g, camas, escolha[0][1], ass_combo, m) if camas else None
                criados = moveis_de(g, rets_mov, c["nome_final"], m)["criado"]
                if cab is None and camas and criados:
                    # criado-mudo desenhado: a tomada média (1,30 m) fica ACIMA dele
                    cr_u = unary_union([q_.buffer(0.02 * m) for q_ in criados])
                    outros = [l_ for l_ in moveis if not cr_u.contains(l_)]
                    mv2 = unary_union([l_.buffer(0.04 * m, cap_style=2) for l_ in outros]
                                      + [r_ for r_, _ in rets_mov if not cr_u.contains(r_)])
                    ass2_ = assentador(linhas_parede, portas, g, raio_int, m, segs_parede, mv2)

                    def ass_criado(p_, n_):
                        r_ = ass2_(p_, n_)
                        if r_ is None:
                            return None
                        (qx, qy), (ux_, uy_) = r_
                        fx = LineString([(qx + ux_ * 0.02 * m, qy + uy_ * 0.02 * m),
                                         (qx + ux_ * 0.43 * m, qy + uy_ * 0.43 * m)]).buffer(0.09 * m, cap_style=2)
                        return None if fx.intersects(mv2) or fx.intersects(linhas_parede) else r_
                    cab = interruptor_da_cama(g, camas, escolha[0][1], ass_criado, m)
                if cab is None and camas:
                    cab_combo = False
                    cab = interruptor_da_cama(g, camas, escolha[0][1], ass_c, m)
                if cab is not None:
                    print(f"  {c['nome_final']}: cabeceira lida da cama desenhada "
                          f"({len(camas)} cama(s))")
                else:
                    cab_combo = True
                    cab, _ = cabeceira(g, escolha, tinta, tinta_janelas, ass_combo, m)
                    if cab is None:
                        cab_combo = False
                        cab, _ = cabeceira(g, escolha, tinta, tinta_janelas, ass_c, m)
                if cab is not None:
                    bloco = "ADCE_INTP1"
                else:
                    print(f"  ! {c['nome_final']}: não achei parede livre para a cabeceira — "
                          "interruptor simples só na porta")
        else:
            # sem porta nem passagem (garagem aberta para a rua): entra pelo lado aberto;
            # o interruptor fica na parede lateral, junto da ponta, do lado da casa
            escolha, bloco = [], "ADCE_INTS1"
            borda = g.exterior
            n_am = max(2, int(borda.length / (0.05 * m)))
            abertos = [i for i in range(n_am)
                       if borda.interpolate(i * borda.length / n_am).distance(tinta) > 0.04 * m
                       and borda.interpolate(i * borda.length / n_am).distance(tinta_janelas) > 0.20 * m]
            if abertos:
                pts = [borda.interpolate(i * borda.length / n_am) for i in abertos]
                aberto = LineString([(q.x, q.y) for q in pts]) if len(pts) > 1 else None
                if aberto is not None:
                    casa_c = unary_union([cc["geo_final"] for cc in comodos
                                          if cc.get("geo_final") is not None]).centroid
                    ponta_q = min((pts[0], pts[-1]), key=lambda q: q.distance(casa_c))
                    escolha = [(aberto, (ponta_q.x, ponta_q.y), None, "aberto")]
        n_int = 0
        if juntos and juntos[-1][0] == c["nome_final"]:
            escolha_j, escolha = escolha, []
        else:
            escolha_j = None
        if bloco != "ADCE_INTP1":
            reserva = []
        fila = list(escolha)
        moveis_int = unary_union([moveis_tudo, canto_morto(g, moveis_u, m)])
        while fila:
            vao, Q, viz, tipo = fila.pop(0)
            direcao = None
            if tipo == "aberto":
                # lado aberto: sobe pela parede lateral, para dentro do cômodo
                cg = g.centroid
                (ax_, ay_), (bx_, by_) = vao.coords[0], vao.coords[-1]
                Lv = math.hypot(bx_ - ax_, by_ - ay_) or 1
                nx_, ny_ = -(by_ - ay_) / Lv, (bx_ - ax_) / Lv
                if (cg.x - Q[0]) * nx_ + (cg.y - Q[1]) * ny_ < 0:
                    nx_, ny_ = -nx_, -ny_
                direcao = (nx_, ny_)
            ass = assentador(linhas_parede, portas, g, raio_int, m, segs_parede, moveis_int)
            lugar = lugar_interruptor(g, vao, Q, tinta, m, direcao, ass,
                                      raio_max=1.20 if direcao else 0.60)
            if lugar is None and tipo == "porta" and not reserva:
                # pedacinho de parede (≥ 14 cm) entre o batente e o armário, na linha da porta:
                # serve, como no Quarto 2 do AVA3 do Arthur (o leitor da planta descarta linha
                # de parede tão curta, então aqui ela é lida direto do desenho)
                curtas = [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))
                          for e in ms.query("LINE")
                          if any(k in ip.sem_acento(e.dxf.layer).upper() for k in ("PAREDE", "WALL", "ALVENARIA"))
                          and 0.14 * m <= math.dist(e.dxf.start, e.dxf.end) < 0.40 * m
                          and Point(e.dxf.start.x, e.dxf.start.y).distance(Point(Q)) < 0.6 * m]
                (vx1, vy1), (vx2, vy2) = vao.coords[0], vao.coords[-1]
                for (x1_, y1_), (x2_, y2_) in curtas:
                    L_ = math.hypot(x2_ - x1_, y2_ - y1_)
                    seno = abs((vx2 - vx1) * (y2_ - y1_) - (vy2 - vy1) * (x2_ - x1_)) / (vao.length * L_)
                    perto_q = min(math.dist(Q, (x1_, y1_)), math.dist(Q, (x2_, y2_)))
                    if seno > 0.1 or perto_q > 0.10 * m or L_ < 2 * raio_int + 0.03 * m:
                        continue
                    mx_, my_ = (x1_ + x2_) / 2, (y1_ + y2_) / 2
                    nx_, ny_ = -(y2_ - y1_) / L_, (x2_ - x1_) / L_
                    if (g.centroid.x - mx_) * nx_ + (g.centroid.y - my_) * ny_ < 0:
                        nx_, ny_ = -nx_, -ny_
                    cc_ = Point(mx_ + nx_ * raio_int, my_ + ny_ * raio_int)
                    if (g.contains(cc_) and cc_.distance(moveis_tudo) > raio_int
                            and not cc_.buffer(raio_int * 0.98).intersects(linhas_parede)
                            and not any(no_giro(pt, cc_, raio_int, m) for pt in portas)):
                        lugar = ((mx_, my_), (nx_, ny_))
                        break
            if lugar is None and direcao is None:
                # a parede depois do batente vira (não continua na linha do vão): usa a
                # parede mais perto do trinco, fora do giro da porta
                lugar = lugar_interruptor(g, vao, Q, tinta, m, None, ass, livre=True)
            if lugar is None and direcao is None:
                lugar = lugar_interruptor(g, vao, Q, tinta, m, None, ass, raio_max=1.20)
            if lugar is None and direcao is None:
                # vão sem parede alinhada (passagem larga): vai para a parede lateral,
                # logo depois do vão, entrando no cômodo
                cg = g.centroid
                (ax_, ay_), (bx_, by_) = vao.coords[0], vao.coords[-1]
                Lv = math.hypot(bx_ - ax_, by_ - ay_) or 1
                nx_, ny_ = -(by_ - ay_) / Lv, (bx_ - ax_) / Lv
                if (cg.x - Q[0]) * nx_ + (cg.y - Q[1]) * ny_ < 0:
                    nx_, ny_ = -nx_, -ny_
                lugar = lugar_interruptor(g, vao, Q, tinta, m, (nx_, ny_), ass, raio_max=1.20)
            if lugar is None and tipo == "passagem" and c.get("dividido"):
                lugar = lugar_interruptor(g, vao, Q, tinta, m, None, ass, raio_max=0.60, livre=True)
            if lugar is None and tipo == "passagem":
                # espaço aberto: a parede está na OUTRA ponta da divisa (ou mais adiante nela)
                pontas = [vao.coords[0], vao.coords[-1]]
                for raio_ in (0.60, 1.20):
                    for Q2 in sorted(pontas, key=lambda q_: math.dist(q_, Q)):
                        lugar = lugar or lugar_interruptor(g, vao, Q2, tinta, m, None, ass,
                                                           raio_max=raio_, livre=True)
            if lugar is None and tipo == "aberto":
                # cobertura encostada na casa (lavanderia): parede livre, perto da ponta aberta
                opc_ = []
                nb_ = int(g.exterior.length / (0.02 * m))
                na_par = [g.exterior.interpolate(i_ * g.exterior.length / nb_).distance(tinta) <= 0.04 * m
                          for i_ in range(nb_)]
                for i_ in range(nb_):
                    if not na_par[i_]:
                        continue
                    (px_, py_), nv_ = ponto_e_direcao(g, i_ * g.exterior.length / nb_, m)
                    d_ab = min(abs((i_ - j_ + nb_ // 2) % nb_ - nb_ // 2) for j_ in range(nb_) if not na_par[j_]) * 0.02
                    d_mv = Point(px_ + nv_[0] * raio_int, py_ + nv_[1] * raio_int).distance(moveis_tudo) / m
                    if 0.12 <= d_ab <= 0.40 and d_mv > raio_int / m + 0.02:
                        opc_.append((min(d_mv, 0.25) - abs(d_ab - 0.15), (px_, py_), nv_))
                if opc_:
                    _, p_, nv_ = max(opc_)
                    lugar = (p_, nv_)
            if lugar is None:
                if bloco == "ADCE_INTP1" and reserva:
                    fila.append(reserva.pop(0))
                continue
            (px, py), (nx, ny) = lugar
            px, py = lado_a_lado(ms, px, py, nx, ny, Q, m)
            refs_int.append((bloco, px, py, nx, ny))
            _r = ms.add_blockref(bloco, (px, py), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                "zscale": ESC_TOMADA_CM * esc, "rotation": math.degrees(math.atan2(ny, nx))})
            marca(_r, tipo="int", comodo=c["nome_final"], paralelo=bloco == "ADCE_INTP1")
            figura.append(("S", px, py, nx, ny, bloco == "ADCE_INTP1"))
            n_int += 1
        if cab is not None and bloco == "ADCE_INTP1" and n_int:
            (px, py), (nx, ny) = cab
            _r = ms.add_blockref("ADCE_TM-IT1P" if cab_combo else "ADCE_INTP1", (px, py), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                "zscale": ESC_TOMADA_CM * esc, "rotation": math.degrees(math.atan2(ny, nx))})
            marca(_r, tipo="int", comodo=c["nome_final"], paralelo=True)
            if cab_combo:
                # a tomada da cabeceira conta como a 1ª TUG do quarto (100 W)
                w_cab = pv["tugs"][0] if pv["tugs"] else 100
                marca(_r, tipo="int+tug", comodo=c["nome_final"], paralelo=True, W=w_cab)
                pv = dict(pv, tugs=pv["tugs"][1:])
                tx, ty = px + nx * 0.20 * m - ny * 0.16 * m, py + ny * 0.20 * m + nx * 0.16 * m
                POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w_cab}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                    "layer": LAYER_TEXTO}).set_placement(
                    (tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
                n_tom += 1
                figura.append(("T", px, py, nx, ny, f"{w_cab}w"))
                figura.append(("S", px + nx * 0.29 * m, py + ny * 0.29 * m, nx, ny, True))
            else:
                figura.append(("S", px, py, nx, ny, True))
            n_int += 1
        total_int[0] += n_int
        if escolha and not n_int:
            print(f"  ! {c['nome_final']}: não achei parede para o interruptor — conferir")
        if not escolha and not escolha_j:
            print(f"  ! {c['nome_final']}: sem porta nem passagem achada — interruptor a definir")

        # tomadas médias (1,30 m) onde a vida real pede: acima da máquina de lavar/secar, ao
        # lado do lavatório (acima da bancada) e acima do criado-mudo
        medias = []
        tipos = moveis_de(g, rets_mov, c["nome_final"], m)
        alvos_m = [(r_, (0.5,)) for r_ in tipos["maquina"]]
        alvos_m += [(r_, (0.15, 0.85, 0.25, 0.75, 0.35, 0.65, 0.5)) for r_ in tipos["pia"]]
        if camas and cab is not None:
            alvos_m += [(r_, (0.5,)) for r_ in tipos["criado"]
                        if any(r_.distance(cb[0]) < (cb[2] / 2 + 0.25) * m for cb in camas)]
        if "COZINHA" in nome_s:
            alvos_m += [(None, l_) for l_ in lugares_da_cozinha(ms, g, rets_mov, tinta, tinta_janelas, m)]
        for r_, fracoes in alvos_m:
            if len(medias) >= len(pv["tugs"]):
                break
            opc_m = []
            for t_ in fracoes:
                s_ = t_ if r_ is None else parede_do_movel(g, r_, tinta, m, t_)
                if s_ is None:
                    continue
                (px, py), (nx, ny) = ponto_e_direcao(g, s_, m)
                q = Point(px, py)
                if q.distance(tinta_janelas) < 0.12 * m:
                    continue
                if any(q.distance(Point(f[1], f[2])) < 0.35 * m for f in figura if f[0] in ("T", "S")
                       and g.buffer(0.04 * m).contains(Point(f[1], f[2]))):
                    continue
                d_agua = min([q.distance(bx) for bx in tipos["box"]] or [9 * m])
                if d_agua < 0.60 * m:           # NBR 5410: tomada a 60 cm ou mais do box
                    continue
                opc_m.append((d_agua, s_, px, py, nx, ny))
            if not opc_m:
                continue
            _, s_, px, py, nx, ny = max(opc_m)
            w_m = pv["tugs"][len(medias)]
            _r = ms.add_blockref("ADCE_TM_2P", (px, py), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                "zscale": ESC_TOMADA_CM * esc, "rotation": math.degrees(math.atan2(ny, nx))})
            marca(_r, tipo="tug", comodo=c["nome_final"], W=w_m, media=True)
            dt = 0.278 * ESC_TOMADA_CM * esc + 6 * esc
            POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w_m}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                "layer": LAYER_TEXTO}).set_placement(
                (px + nx * dt, py + ny * dt), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
            n_tom += 1
            figura.append(("T", px, py, nx, ny, f"{w_m}w"))
            medias.append(w_m)
        if medias:
            print(f"  {c['nome_final']}: {len(medias)} tomada(s) média(s) acima de bancada/máquina/criado-mudo")
            pv = dict(pv, tugs=pv["tugs"][len(medias):])

        # tomadas
        ints_aqui = [(f[1], f[2]) for f in figura if f[0] == "S"]
        # móveis do arquiteto: tomada nunca atrás de armário/cama. Em quarto com cama
        # desenhada, as primeiras tomadas vão AO LADO DA CAMA (criado-mudo).
        pegadas_cama = [pg for pg in getattr(moveis_u, "geoms", [moveis_u])
                        if any(pg.buffer(0.05 * m).contains(cb[0]) or pg.distance(cb[0]) < 0.1 * m
                               for cb in camas)] if camas else []
        sem_camas = moveis_u.difference(unary_union(pegadas_cama)) if pegadas_cama else moveis_u
        trechos_sc = trechos_livres(g, tinta, portas, m, ints_aqui, sem_camas)
        borda = g.exterior
        moveis_ret = unary_union([r_ for r_, _ in rets_mov if r_.intersects(g)] or [Point(0, 0).buffer(0)])
        posicoes_cama = []
        for cab_p, (ux, uy), larg in camas:
            vx, vy = -uy, ux
            for sg in (1, -1):
                alvo = Point(cab_p.x + sg * vx * (larg / 2 + 0.25) * m,
                             cab_p.y + sg * vy * (larg / 2 + 0.25) * m)
                sb = borda.project(alvo)
                if borda.interpolate(sb).distance(alvo) > 0.4 * m:
                    continue
                if not any(a <= sb <= b for a, b in trechos_sc):
                    continue
                if any(abs(sb - o) < 0.5 * m for o in posicoes_cama):
                    continue
                if pegadas_cama and borda.interpolate(sb).distance(unary_union(pegadas_cama)) < 0.08 * m:
                    continue
                # esse lado da cama já tem a tomada com interruptor da cabeceira (TM-IT1P):
                # não pôr outra tomada no mesmo ponto (Arthur, 12/12/2026: "5 5" repetido)
                if any(Point(f[1], f[2]).distance(borda.interpolate(sb)) < 0.30 * m
                       for f in figura if f[0] in ("T", "S")):
                    continue
                posicoes_cama.append(sb)
        posicoes_cama = posicoes_cama[:len(pv["tugs"])]
        trechos = trechos_livres(g, tinta, portas, m,
                                 ints_aqui + [tuple(borda.interpolate(sb).coords[0]) for sb in posicoes_cama],
                                 moveis_u)
        if qd is not None and g.buffer(0.05 * m).contains(Point(qd)):
            # cômodo do QD: a parede junto da passagem para a circulação fica sem tomada —
            # por ali entra o tronco mais cheio e o grupo de risquinhos dele
            pass_ = [v for v, _, vz, tp in entradas_do_comodo(g, c["nome_final"], comodos, portas, ip.USADOS, m)
                     if tp != "porta" and any(k in ip.sem_acento(vz or "") for k in QD_COMUM)]
            longe = [(a_, b_) for a_, b_ in trechos
                     if all(borda.interpolate((a_ + b_) / 2).distance(v) > 1.0 * m for v in pass_)]
            if sum(b_ - a_ for a_, b_ in longe) >= 0.35 * m * len(pv["tugs"]):
                trechos = longe
        if sum(b - a for a, b in trechos) < 0.2 * m * (len(pv["tugs"]) - len(posicoes_cama)):
            # cômodo cheio de móveis: aceita a tomada logo abaixo/ao lado do interruptor
            # (caixa 4x2 vizinha) e encostada no móvel, mas nunca atrás dele
            trechos = trechos_livres(g, tinta, portas, m,
                                     [tuple(borda.interpolate(sb).coords[0]) for sb in posicoes_cama],
                                     moveis_u, 0.15, 0.12)
            trechos = [(a, b) for a, b in trechos
                       if all(Point(borda.interpolate((a + b) / 2)).distance(Point(e)) > 0.12 * m
                              for e in ints_aqui)]
        if c["nome_final"] and any(k in ip.sem_acento(c["nome_final"]) for k in ("BANH", "WC", "LAVABO")):
            # banheiro: 1 TUG no meio da maior parede livre (junto ao lavatório: conferir)
            maior = max(trechos, key=lambda t: t[1] - t[0]) if trechos else None
            posicoes = [(maior[0] + maior[1]) / 2] if maior and pv["tugs"] else []
        else:
            posicoes = posicoes_cama + espalhar(g, trechos, len(pv["tugs"]) - len(posicoes_cama))
            pts_ = [borda.interpolate(s) for s in posicoes]
            perto_ = min([p1_.distance(p2_) for i_, p1_ in enumerate(pts_) for p2_ in pts_[i_ + 1:]] or [9 * m])
            pares_ = sum(p1_.distance(p2_) < 0.55 * m for i_, p1_ in enumerate(pts_) for p2_ in pts_[i_ + 1:])
            if perto_ < 0.35 * m or pares_ >= 2:
                # amontoadas: refaz olhando só o lado para onde cada porta abre
                evita = ints_aqui + [(f[1], f[2]) for f in figura if f[0] == "T"]
                tr2 = trechos_livres(g, tinta, portas, m, evita, moveis_u, exato=True)
                novas = espalhar(g, tr2, len(pv["tugs"]))
                pn_ = [borda.interpolate(s) for s in novas]
                if len(novas) == len(pv["tugs"]) and min(
                        [p1_.distance(p2_) for i_, p1_ in enumerate(pn_) for p2_ in pn_[i_ + 1:]] or [0]) > perto_:
                    posicoes = novas
        # nenhuma tomada em cima de móvel (o triângulo inteiro tem de ficar livre)
        livres_t = []
        for s in posicoes:
            (px, py), (nx, ny) = ponto_e_direcao(g, s, m)
            simb = LineString([(px + nx * 0.02 * m, py + ny * 0.02 * m),
                               (px + nx * 0.25 * m, py + ny * 0.25 * m)]).buffer(0.09 * m)
            if moveis_tudo.is_empty or not simb.intersects(moveis_tudo):
                livres_t.append(s)
        posicoes = livres_t
        pq_ = [borda.interpolate(s) for s in posicoes]
        if any(a_.distance(b_) < 0.20 * m for i_, a_ in enumerate(pq_) for b_ in pq_[i_ + 1:]):
            # uma em cima da outra (lavanderia pequena): reparte nos pedaços de parede que sobram
            ocup_ = [Point(f[1], f[2]) for f in figura if f[0] in ("T", "S")
                     and g.buffer(0.04 * m).contains(Point(f[1], f[2]))]
            novas = []
            while len(novas) < len(posicoes):
                melhor_ = None
                for i_ in range(int(borda.length / (0.02 * m))):
                    s = i_ * 0.02 * m
                    (px, py), (nx, ny) = ponto_e_direcao(g, s, m)
                    q = Point(px, py)
                    simb = LineString([(px + nx * 0.03 * m, py + ny * 0.03 * m),
                                       (px + nx * 0.25 * m, py + ny * 0.25 * m)]).buffer(0.09 * m, cap_style=2)
                    if q.distance(tinta) > 0.04 * m or q.distance(tinta_janelas) < 0.12 * m \
                            or simb.intersects(moveis_ret) or not g.buffer(0.03 * m).contains(simb):
                        continue
                    d_ = min([q.distance(o) for o in ocup_] or [9 * m])
                    if d_ >= 0.25 * m and (melhor_ is None or d_ > melhor_[0]):
                        melhor_ = (d_, s, q)
                if melhor_ is None:
                    break
                novas.append(melhor_[1])
                ocup_.append(melhor_[2])
            if len(novas) == len(posicoes):
                posicoes = novas
        for s, w in zip(posicoes, pv["tugs"]):
            (px, py), (nx, ny) = ponto_e_direcao(g, s, m)
            ang = math.degrees(math.atan2(ny, nx))
            _r = ms.add_blockref("ADCE_TB_2P", (px, py), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc,
                "yscale": ESC_TOMADA_CM * esc, "zscale": ESC_TOMADA_CM * esc, "rotation": ang})
            marca(_r, tipo="tug", comodo=c["nome_final"], W=w)
            ponta = 0.278 * ESC_TOMADA_CM * esc
            tx, ty = px + nx * (ponta + 6 * esc), py + ny * (ponta + 6 * esc)
            POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                "layer": LAYER_TEXTO}).set_placement((tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
            n_tom += 1
            figura.append(("T", px, py, nx, ny, f"{w}w"))
        falt = len(pv["tugs"]) - len(posicoes)
        if falt > 0 and any(k in nome_s for k in QUARTOS):
            # 1º: TOMADA MÉDIA em qualquer parede livre do quarto (ex.: entre a
            # porta aberta e a cama, como o Arthur fez no Quarto 2 do AVA3), a mais longe
            # possível das outras tomadas; nunca em cima de cama, armário, porta ou janela
            _dentro = g.buffer(0.04 * m)
            ocupados = [Point(f[1], f[2]) for f in figura if f[0] in ("S", "T")
                        and _dentro.contains(Point(f[1], f[2]))]
            morto = canto_morto(g, moveis_u, m)
            while falt > 0:
                melhor_t = None
                nb = max(2, int(g.exterior.length / (0.02 * m)))
                for k_ in range(nb):
                    (px, py), (nx, ny) = ponto_e_direcao(g, k_ * g.exterior.length / nb, m)
                    q = Point(px, py)
                    if q.distance(tinta) > 0.04 * m or q.distance(tinta_janelas) < 0.25 * m:
                        continue
                    d_oc = min([q.distance(o) for o in ocupados] or [9 * m])
                    if d_oc < 0.30 * m or (melhor_t and d_oc <= melhor_t[0]):
                        continue
                    faixa = LineString([(px + nx * 0.02 * m, py + ny * 0.02 * m),
                                        (px + nx * 0.28 * m, py + ny * 0.28 * m)]).buffer(0.085 * m, cap_style=2)
                    if faixa.intersects(moveis_tudo) or faixa.intersects(linhas_parede) or \
                            faixa.intersection(morto).area > 0.15 * faixa.area or \
                            any(faixa.distance(LineString([pt["dobradica"], pt.get("aberta", pt["ponta"])]))
                                < 0.02 * m or no_giro(pt, Point(px + nx * 0.15 * m, py + ny * 0.15 * m), 0.02 * m, m)
                                for pt in portas):
                        continue
                    melhor_t = (d_oc, px, py, nx, ny)
                if melhor_t is None:
                    break
                _, px, py, nx, ny = melhor_t
                w_m = pv["tugs"][len(posicoes)]
                _r = ms.add_blockref("ADCE_TM_2P", (px, py), dxfattribs={
                    "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                    "zscale": ESC_TOMADA_CM * esc, "rotation": math.degrees(math.atan2(ny, nx))})
                marca(_r, tipo="tug", comodo=c["nome_final"], W=w_m, media=True)
                dt = 0.278 * ESC_TOMADA_CM * esc + 6 * esc
                POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w_m}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                    "layer": LAYER_TEXTO}).set_placement(
                    (px + nx * dt, py + ny * dt), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
                n_tom += 1
                figura.append(("T", px, py, nx, ny, f"{w_m}w"))
                ocupados.append(Point(px, py))
                posicoes = posicoes + [None]
                falt -= 1
        if falt > 0 and any(k in nome_s for k in QUARTOS):
            # quarto sem parede livre (decisão do Arthur): a tomada que falta vira tomada
            # com interruptor paralelo no interruptor da PORTA (ADCE_TM-IT1P)
            for bl, px, py, nx, ny in refs_int:
                if falt <= 0 or bl != "ADCE_INTP1":
                    continue
                faixa = LineString([(px + nx * 0.02 * m, py + ny * 0.02 * m),
                                    (px + nx * 0.43 * m, py + ny * 0.43 * m)]).buffer(0.09 * m, cap_style=2)
                if faixa.intersects(moveis_tudo) or faixa.intersects(linhas_parede) or \
                        any(no_giro(pt, Point(px + nx * 0.3 * m, py + ny * 0.3 * m), 0.1 * m, m)
                            for pt in portas):
                    continue
                for e in ms.query('INSERT[name=="ADCE_INTP1"]'):
                    if abs(e.dxf.insert.x - px) < 1e-6 and abs(e.dxf.insert.y - py) < 1e-6:
                        e.dxf.name = "ADCE_TM-IT1P"
                        w_p = pv["tugs"][len(posicoes)]
                        marca(e, tipo="int+tug", comodo=c["nome_final"], paralelo=True, W=w_p)
                        tx, ty = px + nx * 0.20 * m - ny * 0.16 * m, py + ny * 0.20 * m + nx * 0.16 * m
                        POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w_p}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                            "layer": LAYER_TEXTO}).set_placement(
                            (tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
                        n_tom += 1
                        figura.append(("T", px, py, nx, ny, f"{w_p}w"))
                        posicoes = posicoes + [None]
                        falt -= 1
                        break
        if falt > 0 and camas:
            # ainda falta (decisão do Arthur, 10/12/2026): TOMADA MÉDIA (1,30 m, ADCE_TM_2P)
            # do lado da cama — fica acima do criado-mudo, então móvel baixo não atrapalha;
            # armário continua proibido
            # só os pontos DESTE cômodo: tomada do cômodo vizinho, do outro lado da parede,
            # não atrapalha (caixas costas com costas)
            _dentro = g.buffer(0.04 * m)
            ocupados = [Point(f[1], f[2]) for f in figura if f[0] in ("S", "T")
                        and _dentro.contains(Point(f[1], f[2]))]
            for cab_p, (ux, uy), larg, sg, dd in [(cb[0], cb[1], cb[2], sg_, d_) for cb in camas
                                                  for d_ in (0.25, 0.35, 0.45, 0.55, 0.65, 0.75)
                                                  for sg_ in (1, -1)]:
                if True:
                    if falt <= 0:
                        break
                    vx, vy = -uy, ux
                    alvo = Point(cab_p.x + sg * vx * (larg / 2 + dd) * m,
                                 cab_p.y + sg * vy * (larg / 2 + dd) * m)
                    sb = borda.project(alvo)
                    (px, py), (nx, ny) = ponto_e_direcao(g, sb, m)
                    q = Point(px, py)
                    if q.distance(alvo) > 0.4 * m or q.distance(tinta) > 0.04 * m:
                        continue
                    if any(q.distance(o) < 0.30 * m for o in ocupados):
                        continue
                    faixa = LineString([(px + nx * 0.02 * m, py + ny * 0.02 * m),
                                        (px + nx * 0.30 * m, py + ny * 0.30 * m)]).buffer(0.09 * m, cap_style=2)
                    if faixa.intersects(sem_camas) or faixa.intersects(linhas_parede) or \
                            any(no_giro(pt, Point(px + nx * 0.15 * m, py + ny * 0.15 * m), 0.1 * m, m)
                                for pt in portas):
                        continue
                    w_m = pv["tugs"][len(posicoes)]
                    _r = ms.add_blockref("ADCE_TM_2P", (px, py), dxfattribs={
                        "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                        "zscale": ESC_TOMADA_CM * esc, "rotation": math.degrees(math.atan2(ny, nx))})
                    marca(_r, tipo="tug", comodo=c["nome_final"], W=w_m, media=True)
                    ponta = 0.278 * ESC_TOMADA_CM * esc
                    # texto da potência no lado mais livre (nunca em cima de outro texto)
                    perto_t = [Point(t.dxf.insert.x, t.dxf.insert.y) if not t.dxf.hasattr("align_point")
                               else Point(t.dxf.align_point.x, t.dxf.align_point.y)
                               for t in ms.query(f'TEXT[layer=="{LAYER_TEXTO}"]')
                               if abs(t.dxf.insert.x - px) < m and abs(t.dxf.insert.y - py) < m]
                    opc = [(px + nx * (ponta + 6 * esc) + ox, py + ny * (ponta + 6 * esc) + oy)
                           for ox, oy in ((0, 0), (-ny * 0.2 * m, nx * 0.2 * m),
                                          (ny * 0.2 * m, -nx * 0.2 * m))]
                    tx, ty = max(opc, key=lambda o: min([Point(o).distance(t) for t in perto_t]
                                                        or [1e9]))
                    POTENCIAS.append(((px, py, nx, ny), ms.add_text(f"{w_m}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                        "layer": LAYER_TEXTO}).set_placement(
                        (tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)))
                    n_tom += 1
                    figura.append(("T", px, py, nx, ny, f"{w_m}w"))
                    ocupados.append(q)
                    posicoes = posicoes + [None]
                    falt -= 1
        aviso = (f"  ! {falt} sem lugar livre (paredes ocupadas por móveis — decidir com o "
                 f"Arthur)" if falt > 0 else "")
        postas = medias + list(pv["tugs"][:len(posicoes)])
        print(f"{c['nome_final']:<22} {pv['iluminacao_W']:>4}W   {len(postas)} x "
              f"{'/'.join(str(w) for w in postas)}{aviso}")


    # espaço aberto: a luz deste cômodo acende na mesma entrada do vizinho — outro interruptor a
    # 12 cm do dele, na mesma parede (um eletroduto só para os dois)
    for nome_c, nome_v in juntos:
        cv = next(o for o in comodos if o.get("nome_final") == nome_v and o.get("geo_final") is not None)
        ass = assentador(linhas_parede, portas, cv["geo_final"], raio_int, m, segs_parede, moveis_tudo)
        import json as _json
        feito = False
        for e in list(ms.query('INSERT[name=="ADCE_INTS1"]')) + list(ms.query('INSERT[name=="ADCE_INTP1"]')):
            if feito or not e.has_xdata(APP_PONTO) or \
                    _json.loads(e.get_xdata(APP_PONTO)[0][1]).get("comodo") != nome_v:
                continue
            a_ = math.radians(e.dxf.rotation)
            for d_ in (0.12, -0.12, 0.15, -0.15, 0.20, -0.20):
                r_ = ass((e.dxf.insert.x - math.sin(a_) * d_ * m, e.dxf.insert.y + math.cos(a_) * d_ * m),
                         (math.cos(a_), math.sin(a_)))
                if r_ is None or any(math.dist(r_[0], (f[1], f[2])) < 0.10 * m for f in figura if f[0] == "S"):
                    continue
                (px, py), (nx, ny) = r_
                _r = ms.add_blockref("ADCE_INTS1", (px, py), dxfattribs={
                    "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc, "yscale": ESC_TOMADA_CM * esc,
                    "zscale": ESC_TOMADA_CM * esc, "rotation": e.dxf.rotation})
                marca(_r, tipo="int", comodo=nome_v, comanda=nome_c)
                figura.append(("S", px, py, nx, ny, False))
                total_int[0] += 1
                print(f"  {nome_c}: sem parede na passagem — interruptor junto do da {nome_v}")
                feito = True
                break
        if not feito:
            print(f"  ! {nome_c}: não achei lugar para o interruptor — conferir")

    # POTÊNCIA DO LADO DE FORA (Arthur, 12/12/2026: "5 5" / "100w 100w" embolados): o
    # texto de potência que ficou ENTRE o seu ponto e um ponto vizinho vai para o outro lado
    # do próprio símbolo (espelhado na linha da normal dele)
    simb = [f for f in figura if f[0] in ("T", "S")]
    for (ox, oy, onx, ony), t in POTENCIAS:
        tp = Point(t.dxf.align_point.x, t.dxf.align_point.y)
        # vizinhos de LADO (fora do eixo do próprio símbolo: a bolinha do interruptor da
        # tomada com interruptor fica no eixo e não conta)
        viz = [f for f in simb if Point(f[1], f[2]).distance(Point(ox, oy)) < 0.6 * m
               and abs(-(f[1] - ox) * ony + (f[2] - oy) * onx) > 0.08 * m]
        if not viz:
            continue
        dx, dy = tp.x - ox, tp.y - oy
        lat = -dx * ony + dy * onx          # lado do texto (perpendicular à normal do ponto)
        if abs(lat) < 0.03 * m:
            continue                        # texto na frente do símbolo, não de lado
        novo = Point(tp.x + 2 * lat * ony, tp.y - 2 * lat * onx)
        perto = min(Point(f[1], f[2]).distance(tp) for f in viz)
        perto_n = min(Point(f[1], f[2]).distance(novo) for f in viz)
        if perto_n > perto + 0.05 * m:
            t.set_placement((novo.x, novo.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    rotulos_tue(ms, m)
    nomes_livres(ms, comodos, portas, rets_mov, m)
    if any(c.get("dividido") for c in comodos):
        # espaço aberto: grava as divisas na cópia para as próximas etapas não recalcularem
        if ip.LAYER_DIVISAS not in doc.layers:
            doc.layers.add(ip.LAYER_DIVISAS, color=30).dxf.plot = 0
        for d_ in ip.USADOS:
            if d_.geom_type == "LineString" and d_.length > 0:
                (ax, ay), (bx, by) = d_.coords[0], d_.coords[-1]
                ux, uy = (bx - ax) / d_.length * 0.02 * m, (by - ay) / d_.length * 0.02 * m
                ms.add_line((ax - ux, ay - uy), (bx + ux, by + uy), dxfattribs={"layer": ip.LAYER_DIVISAS})

    zonas_de_rota(ms, comodos, viz_)

    # conferência: cada canto do X tem de cair na face exata da parede (ou na ponta dela)
    print("\nConferência das diagonais (cada lado do X na face da parede do DXF):")
    ruim = 0
    for nome, ret, lados, (cx, cy) in conferencia:
        x0, y0, x1, y1 = ret
        # o cruzamento das diagonais tem de ser o ponto de inserção da luminária
        d1 = LineString([(x0, y0), (x1, y1)])
        d2 = LineString([(x0, y1), (x1, y0)])
        cruz = d1.intersection(d2)
        erro_cruz = math.hypot(cruz.x - cx, cruz.y - cy) / m * 1000
        txt = ", ".join(f"{k}: {o}" for k, (_, o) in lados.items())
        for k, (v_, o) in lados.items():
            # lado aberto: a referência é a linha da divisa
            i_ = 0 if k in ("esquerda", "direita") else 1
            v_ = ret[{"esquerda": 0, "baixo": 1, "direita": 2, "cima": 3}[k]]
            if o == "sem referência" and any(abs(d_.coords[0][i_] - d_.coords[-1][i_]) < 0.01 * m and
                                             abs(d_.coords[0][i_] - v_) < 0.05 * m for d_ in ip.USADOS):
                lados[k] = (v_, "divisa aberta")
        txt = ", ".join(f"{k}: {o}" for k, (_, o) in lados.items())
        falha = any(o == "sem referência" for _, o in lados.values()) or erro_cruz > 0.5
        ruim += falha
        print(f"  {'!' if falha else 'ok'} {nome:<20} cruzamento x luz: {erro_cruz:.1f} mm | {txt}")
    print(f"  {'tudo certo' if not ruim else str(ruim) + ' cômodo(s) para conferir'}")

    os.makedirs(a.saida, exist_ok=True)
    base = os.path.join(a.saida, os.path.splitext(os.path.basename(a.dxf))[0] + "_pontos")
    doc.saveas(base + ".dxf")
    _png(resultado, extra, figura, base + "_esquema.png")
    # a figura principal é o PRÓPRIO DXF desenhado (os símbolos de verdade do Arthur)
    _png_cad(base + ".dxf", base + ".png", unary_union([cc["geo_final"] for cc in comodos
                                       if cc.get("geo_final") is not None]).bounds, m)
    print(f"\n{n_luz} luminárias, {total_int[0]} interruptores, {n_tom} tomadas, {n_tue} TUE(s)"
          f"{' e o QD' if qd else ''}. Original sem alteração.")
    print(f"Salvo: {base}.dxf, {base}.png (desenho) e {base}_esquema.png")


# ----------------------------------------------------------------------------- TUEs e QD
def _linhas_de(ms, chaves):
    """Linhas (e linhas dos blocos) das layers do arquiteto com essas chaves no nome —
    eletrodomésticos, louças, bancadas."""
    out = []
    for e in ms:
        lay = ip.sem_acento(e.dxf.layer)
        if not any(k in lay for k in chaves):
            continue
        ents = list(e.virtual_entities()) if e.dxftype() == "INSERT" else [e]
        for v in ents:
            try:
                if v.dxftype() == "LINE":
                    out.append([(v.dxf.start.x, v.dxf.start.y), (v.dxf.end.x, v.dxf.end.y)])
                elif v.dxftype() == "LWPOLYLINE":
                    pts_ = [(x, y) for x, y in v.get_points("xy")]
                    if len(pts_) > 1:
                        out.append(pts_ + ([pts_[0]] if v.closed else []))
                elif v.dxftype() in ("CIRCLE", "ARC", "ELLIPSE", "SPLINE", "POLYLINE"):
                    pts_ = [(p_.x, p_.y) for p_ in v.flattening(1.0)] if hasattr(v, "flattening") else []
                    if len(pts_) > 1:
                        out.append(pts_)
            except Exception:
                continue
    return [o for o in out if len(set(o)) > 1]


def _duchas(ms, g, m):
    """Chuveiro desenhado pelo arquiteto dentro do cômodo: bloco da layer de louças,
    comprido e fino (braço de 30 a 80 cm, até 20 cm de largura) com círculo (a ducha).
    Devolve o ponto do braço que encosta na parede."""
    from ezdxf import bbox as _bb
    out = []
    for e in ms.query("INSERT"):
        if "SANIT" not in ip.sem_acento(e.dxf.layer):
            continue
        p0 = Point(e.dxf.insert.x, e.dxf.insert.y)
        if not g.buffer(0.20 * m).contains(p0):
            continue
        try:
            b = _bb.extents([e])
            ents = [v.dxftype() for v in e.virtual_entities()]
        except Exception:
            continue
        lados = sorted((b.size.x, b.size.y))
        if "CIRCLE" in ents and lados[0] <= 0.20 * m and 0.30 * m <= lados[1] <= 0.80 * m:
            cantos = [Point(b.extmin.x, b.extmin.y), Point(b.extmax.x, b.extmax.y),
                      Point(b.extmin.x, b.extmax.y), Point(b.extmax.x, b.extmin.y)]
            out.append(min(cantos, key=lambda q: q.distance(g.exterior)))
    return out


def _ocupados(ms, m):
    """Posições dos pontos já postos (para não pôr nada em cima)."""
    return [Point(e.dxf.insert.x, e.dxf.insert.y) for e in ms.query("INSERT")
            if e.has_xdata(APP_PONTO)]


def _candidatos(g, tinta, portas, m, ocup, moveis, folga_ponto=0.40, margem=0.25):
    """Pontos da parede livres (longe de canto, porta, móvel e de outros pontos), de
    5 em 5 cm, com o comprimento do trecho livre onde cada um está."""
    borda = g.exterior
    out = []
    for a_, b_ in trechos_livres(g, tinta, portas, m, [], moveis):
        if b_ - a_ < 2 * margem * m:
            continue
        s_ = a_ + margem * m
        while s_ <= b_ - margem * m:
            q = borda.interpolate(s_)
            if all(q.distance(o) >= folga_ponto * m for o in ocup):
                out.append((s_, q, b_ - a_, (a_ + b_) / 2))
            s_ += 0.05 * m
    return out


ROTULOS_PEND = []


_ROMANS = []


def _largura_romans(s, h):
    """Largura REAL da ROMANS no AutoCAD do Arthur (mesma conta do casa_layout.largura_romans,
    sem importar o casa_layout, que lê a casa da linha de comando)."""
    try:
        if not _ROMANS:
            from ezdxf.fonts import fonts
            import pathlib
            _ROMANS.append(fonts.make_font("romans.lff", 1.0))
        return _ROMANS[0].text_width(s) * h * 1.35
    except Exception:
        return 0.0


def _caixa_texto(t, m):
    """Retângulo aproximado de um TEXT/MTEXT (sem depender de fonte)."""
    if t.dxftype() == "MTEXT":
        h = t.dxf.char_height
        txt_ = t.plain_text().split("\n")
        w = 0.75 * h * max(len(l_) for l_ in txt_)
        hh = h * 1.3 * len(txt_)
        q = t.dxf.insert
        ap = t.dxf.get("attachment_point", 1)
        cx_ = q.x + w / 2 * (1 - (ap - 1) % 3)
        cy_ = q.y - hh / 2 * (1 - (ap - 1) // 3)   # 1-3 topo, 4-6 meio, 7-9 base
        cy_ = q.y - hh / 2 if ap <= 3 else (q.y if ap <= 6 else q.y + hh / 2)
        cx_ = q.x + w / 2 if (ap - 1) % 3 == 0 else (q.x if (ap - 1) % 3 == 1 else q.x - w / 2)
    else:
        h = t.dxf.height
        w = 0.75 * h * len(t.dxf.text) * t.dxf.get("width", 1)
        hh = h
        hal, val = t.dxf.get("halign", 0), t.dxf.get("valign", 0)
        q = t.dxf.align_point if (hal or val) and t.dxf.hasattr("align_point") else t.dxf.insert
        cx_ = q.x + w / 2 if hal == 0 else (q.x if hal in (1, 4) else q.x - w / 2)
        cy_ = q.y + hh / 2 if val in (0, 1) else (q.y if val == 2 else q.y - hh / 2)
    return LineString([(cx_ - w / 2, cy_ - hh / 2), (cx_ + w / 2, cy_ + hh / 2)]).envelope


def nomes_livres(ms, comodos, portas, rets, m):
    """Planta de fora: nome do cômodo em português (na CÓPIA) e o conjunto nome + medida + área
    do arquiteto vai para o lugar livre mais perto, sem ficar embaixo da luminária. Só mexe em
    cômodo que tem a medida escrita embaixo do nome."""
    from ezdxf import bbox as _bb
    import re
    simbolos = []
    for e in ms.query("INSERT"):
        if e.has_xdata(APP_PONTO):
            b = _bb.extents([e], fast=True)
            simbolos.append(box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y).buffer(0.04 * m))
            if e.dxf.name.startswith("ADCE_INT"):     # lugar da etiqueta "-1- a" (etapa 4)
                a_ = math.radians(e.dxf.rotation)
                simbolos.append(Point(e.dxf.insert.x + math.cos(a_) * 0.22 * m,
                                      e.dxf.insert.y + math.sin(a_) * 0.22 * m).buffer(0.15 * m))
    simbolos += [_caixa_texto(t, m).buffer(0.03 * m) for t in ms.query(f'TEXT[layer=="{LAYER_TEXTO}"]')]
    simbolos += [_caixa_texto(t, m).buffer(0.05 * m) for t in ms.query('TEXT[text=="QD"]')]
    giros = []
    for p in portas:
        (hx, hy), (ax, ay) = p["dobradica"], p.get("aberta", p["ponta"])
        f = LineString([(hx, hy), p["ponta"], (ax, ay)]).convex_hull
        giros.append(f.buffer(0.10 * m) if f.geom_type == "Polygon" else Point(hx, hy).buffer(p["largura"] * m))

    def pos(t):
        usa = (t.dxf.get("halign", 0) or t.dxf.get("valign", 0)) and t.dxf.hasattr("align_point")
        return t.dxf.align_point if usa else t.dxf.insert
    textos = [t for t in ms.query("TEXT") if t.dxf.layer != LAYER_TEXTO]
    if not any(ip.traduzir(t.dxf.text) != t.dxf.text and any(
            c.get("rotulo") and math.dist((pos(t).x, pos(t).y), c["rotulo"]) < 0.1 * m for c in comodos)
            for t in textos):
        return                  # planta já em português: os nomes ficam onde o arquiteto pôs
    feitos = []
    for c in comodos:
        g = c.get("geo_final")
        if g is None or not c.get("rotulo"):
            continue
        rx, ry = c["rotulo"]
        dentro = [t for t in textos if g.contains(Point(pos(t).x, pos(t).y))]
        if not dentro:
            continue
        nome = min(dentro, key=lambda t: math.dist((pos(t).x, pos(t).y), (rx, ry)))
        x0, y0 = pos(nome).x, pos(nome).y
        grupo = [t for t in dentro if t is not nome and abs(pos(t).x - x0) < 0.6 * m
                 and 0 < y0 - pos(t).y < 0.9 * m and re.search(r"\d", t.dxf.text)]
        if not grupo and ip.traduzir(nome.dxf.text) == nome.dxf.text:
            continue
        nome.dxf.text = c["nome_final"]
        # padrão do AVA3: layer TEXTO, ROMANS, cor 20, altura 18
        doc_ = ms.doc
        if "TEXTO" not in doc_.layers:
            doc_.layers.add("TEXTO", color=20)
        if "ROMANS" not in doc_.styles:
            doc_.styles.add("ROMANS", font="romans.shx")
        nome.dxf.layer, nome.dxf.style, nome.dxf.color = "TEXTO", "ROMANS", 20
        nome.dxf.height, nome.dxf.width = 0.18 * m, 1.0
        # sem poluição visual: na cópia elétrica fica só o nome, como no AVA3 (as medidas
        # continuam no arquivo do arquiteto)
        for t in grupo:
            textos.remove(t)
            ms.delete_entity(t)
        grupo = []
        util = g.buffer(-0.05 * m)
        moveis = [r for r, _ in rets if r.intersects(g)]
        melhor = None
        gx0, gy0, gx1, gy1 = g.bounds
        passo = 0.05 * m
        caixas = []
        for t in [nome] + grupo:
            b = _caixa_texto(t, m).bounds
            w = max(_largura_romans(t.dxf.text, t.dxf.height), (b[2] - b[0]) * 0.9)
            xm = (b[0] + b[2]) / 2
            caixas.append(box(xm - w / 2, b[1], xm + w / 2, b[3]))
        u1 = unary_union(caixas).envelope
        # cômodo pequeno: o conjunto pode encolher (até 60 %) para caber longe da luminária
        for esc_, i, j in ((k_, i_, j_) for k_ in (1.0, 0.8, 0.7, 0.6)
                           for i_ in range(int((gx1 - gx0) / passo)) for j_ in range(int((gy1 - gy0) / passo))):
            if True:
                lx_, ly_ = (u1.bounds[2] - u1.bounds[0]) * esc_ / 2, (u1.bounds[3] - u1.bounds[1]) * esc_ / 2
                u = box(u1.centroid.x - lx_, u1.centroid.y - ly_, u1.centroid.x + lx_, u1.centroid.y + ly_)
                cx, cy = gx0 + i * passo, gy0 + j * passo
                dx, dy = cx - u.centroid.x, cy - u.centroid.y
                n = box(u.bounds[0] + dx, u.bounds[1] + dy, u.bounds[2] + dx, u.bounds[3] + dy)
                if not util.contains(n):
                    continue
                bate = sum(n.intersection(z).area for z in simbolos if z.intersects(n)) + \
                    sum(n.intersection(z).area for z in feitos if z.intersects(n))
                porta_ = sum(n.intersection(z).area for z in giros if z.intersects(n))
                mov = sum(n.boundary.distance(r.boundary) < 1e-9 for r in moveis)
                nota = (round(bate / m ** 2, 3) * 50 + porta_ / m ** 2 * 10 + mov * 0.8
                        + math.hypot(dx, dy) / m + (1 - esc_) * 5)
                if melhor is None or nota < melhor[0]:
                    melhor = (nota, dx, dy, n, esc_)
        if melhor is None:
            continue
        _, dx, dy, n, esc_ = melhor
        for t in [nome] + grupo:
            if esc_ < 1:
                from ezdxf.math import Matrix44
                cu = u1.centroid
                t.transform(Matrix44.translate(-cu.x, -cu.y, 0) @ Matrix44.scale(esc_, esc_, esc_)
                            @ Matrix44.translate(cu.x, cu.y, 0))
            t.translate(dx, dy, 0)
        feitos.append(n.buffer(0.04 * m))


def rotulos_tue(ms, m):
    """Escreve os rótulos das TUEs ("5400W", "Ar 12000 btu") no lado mais livre: depois da
    ponta do símbolo, para dentro do cômodo; desliza para o lado se bater em texto/ponto."""
    from ezdxf import bbox as _bb
    for px, py, nx, ny, ponta, rot_txt, esc, g in ROTULOS_PEND:
        h = H_ROTULO_TUE_CM * esc
        larg = 0.62 * h * len(rot_txt)
        perto = []
        for t in ms.query("TEXT MTEXT"):
            if abs(t.dxf.insert.x - px) < 4 * m and abs(t.dxf.insert.y - py) < 4 * m:
                cx_t = _caixa_texto(t, m)
                if t.dxftype() == "TEXT":
                    # largura REAL da ROMANS (nome do cômodo): a estimativa dava menos
                    wr = _largura_romans(t.dxf.text, t.dxf.height)
                    b0 = cx_t.bounds
                    if wr > b0[2] - b0[0]:
                        cxm = (b0[0] + b0[2]) / 2
                        cx_t = cx_t.union(LineString([(cxm - wr / 2, b0[1]), (cxm + wr / 2, b0[3])]).envelope)
                perto.append(cx_t.buffer(0.05 * m))
        for e in ms.query("INSERT"):
            if e.has_xdata(APP_PONTO) and abs(e.dxf.insert.x - px) < 3 * m and abs(e.dxf.insert.y - py) < 3 * m:
                if abs(e.dxf.insert.x - px) < 1e-6 and abs(e.dxf.insert.y - py) < 1e-6:
                    continue
                try:
                    b = _bb.extents([e], fast=True)
                    perto.append(LineString([(b.extmin.x, b.extmin.y), (b.extmax.x, b.extmax.y)]).envelope)
                except Exception:
                    pass
        ocupado = unary_union(perto) if perto else Point(0, 0).buffer(0)
        opc = []
        for dist in (0.06, 0.20, 0.40, 0.65, 0.90):
            for lat in (0, 0.25, -0.25, 0.45, -0.45, 0.70, -0.70, 0.95, -0.95, 1.25, -1.25):
                cx_ = px + nx * (ponta + dist * m + larg / 2) - ny * lat * m
                cy_ = py + ny * (ponta + dist * m + larg / 2) + nx * lat * m
                caixa = LineString([(cx_ - larg / 2, cy_ - h * 0.6), (cx_ + larg / 2, cy_ + h * 0.6)]).envelope
                # o rótulo fica DENTRO do cômodo da TUE (nunca no cômodo vizinho)
                fora = caixa.area - caixa.intersection(g.buffer(-0.03 * m)).area
                opc.append((fora > 1e-6, caixa.intersection(ocupado).area, abs(lat) + dist, cx_, cy_))
        _, _, _, tx, ty = min(opc)
        ms.add_text(rot_txt, height=h, dxfattribs={"layer": LAYER_TEXTO}) \
            .set_placement((tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)


def _por_tue(g, s_, ms, bloco, rot_txt, info, figura, m, esc):
    (px, py), (nx, ny) = ponto_e_direcao(g, s_, m)
    sc = ESC_TOMADA_CM * esc
    _r = ms.add_blockref(bloco, (px, py), dxfattribs={
        "layer": LAYER_PONTOS, "xscale": sc, "yscale": sc, "zscale": sc,
        "rotation": math.degrees(math.atan2(ny, nx))})
    marca(_r, **info)
    # o rótulo é escrito no FIM (rotulos_tue), quando todos os pontos e textos já existem,
    # para não cair em cima de nada
    ROTULOS_PEND.append((px, py, nx, ny, 0.376 * sc, rot_txt, esc, g))
    figura.append(("T", px, py, nx, ny, rot_txt))
    return px, py


def dividir_em_luzes(ret, n):
    """Reparte o retângulo do cômodo em pelo menos n partes iguais, uma luz no centro de cada. Duas: ao meio
    no lado maior. Três ou mais: em fila ou em grade, o que deixar as partes mais perto do quadrado
    (com n + 1 luzes se a grade ficar melhor: 3 numa sala quase quadrada viram 2 x 2)."""
    x0, y0, x1, y1 = ret
    larg, alt = x1 - x0, y1 - y0
    if n == 2:
        nx, ny = (2, 1) if larg >= alt else (1, 2)
    else:
        def nota(g):
            a, b = larg / g[0], alt / g[1]
            return max(a / b, b / a) + 0.15 * (g[0] * g[1] - n), g
        nx, ny = min(((a, b) for a in range(1, n + 2) for b in range(1, n + 2) if n <= a * b <= n + 1), key=nota)
    dx, dy = larg / nx, alt / ny
    return [(x0 + i * dx, y0 + j * dy, x0 + (i + 1) * dx, y0 + (j + 1) * dy) for j in range(ny) for i in range(nx)]


def _lista_tues(arquivo, comodos):
    """Lista do contratante. Sem lista: chuveiro de 5400 W em todo banheiro (Arthur)."""
    import json
    nomes = [c["nome_final"] for c in comodos if c.get("geo_final") is not None and c["nome_final"]]
    banhs = [n for n in nomes if any(k in ip.sem_acento(n) for k in BANHEIROS)]
    if not arquivo:
        return [{"comodo": n, "tipo": "chuveiro", "W": W_CHUVEIRO, "V": 220} for n in banhs]
    d = json.load(open(arquivo, encoding="utf-8"))
    lista = []
    ch = d.get("chuveiros", "todos")
    if ch == "todos":
        lista += [{"comodo": n, "tipo": "chuveiro", "W": W_CHUVEIRO, "V": 220} for n in banhs]
    elif isinstance(ch, list):
        lista += [{"comodo": n, "tipo": "chuveiro", "W": W_CHUVEIRO, "V": 220} for n in ch]
    for t in d.get("tues", []):
        for _ in range(int(t.get("qtd", 1))):
            t2 = dict(t)
            t2.pop("qtd", None)
            if t2["tipo"] == "ar":
                if "W" not in t2:
                    if t2.get("btu") not in normas.BTU_W:
                        raise SystemExit(f"Ar de {t2.get('btu')} BTU: potência não está na Tab. 06"
                                         " da EDP — informar \"W\" na lista (não invento).")
                    t2["W"] = normas.BTU_W[t2["btu"]]
                t2.setdefault("V", 220)
            elif t2["tipo"] == "chuveiro":
                t2.setdefault("W", W_CHUVEIRO)
                t2.setdefault("V", 220)
            else:
                if "W" not in t2 or "V" not in t2:
                    raise SystemExit(f"TUE {t2}: falta W ou V na lista (não invento).")
            lista.append(t2)
    return lista


def tues(arquivo, comodos, portas, tinta, tinta_janelas, moveis_u, linhas_parede, ms, figura, m, esc,
         rets=()):
    """Põe cada TUE da lista no seu cômodo.
    - Chuveiro (ADCE_TA_2PT, 2,00 m, 220 V): na parede mais LONGE da porta (é onde fica o
      box), longe da tomada e do interruptor.
    - Ar-condicionado (ADCE_TA_2PT, 2,00 m): no meio do maior trecho livre de parede que dá
      para FORA (condensadora), sem janela nem armário; se não houver, qualquer parede.
    - Outras (máquina de lavar 127 V...): tomada média ADCE_TM_2P na parede livre mais longe
      da porta."""
    lista = _lista_tues(arquivo, comodos)
    if not lista:
        return 0
    casa_fechada = unary_union([c["geo_final"] for c in comodos if c.get("geo_final") is not None
                                and not any(k in ip.sem_acento(c["nome_final"] or "") for k in EXTERNOS)])
    louca = unary_union([LineString(l_) for l_ in _linhas_de(ms, ("SANIT", "BANCAD", "DOMEST"))]
                        or [Point(0, 0).buffer(0)])
    print("\nTUEs" + (" (lista do contratante)" if arquivo else " (padrão: chuveiro em todo banheiro)") + ":")
    n = 0
    for t in lista:
        alvo = ip.sem_acento(t["comodo"])
        c = next((c for c in comodos if c.get("geo_final") is not None
                  and ip.sem_acento(c["nome_final"] or "") == alvo), None) or \
            next((c for c in comodos if c.get("geo_final") is not None
                  and alvo in ip.sem_acento(c["nome_final"] or "")), None)
        if c is None:
            print(f"  ! {t['tipo']} {t['W']} W: cômodo '{t['comodo']}' não achado na planta")
            continue
        g = c["geo_final"]
        ocup = _ocupados(ms, m)
        portas_c = [p for p in portas if Point(p["dobradica"]).distance(g) < 0.3 * m]
        def longe_porta(q):
            return min([q.distance(Point(p["dobradica"])) for p in portas_c] or [0])
        escolha = None
        if t["tipo"] == "ar":
            tues_aqui = [Point(e.dxf.insert.x, e.dxf.insert.y) for e in ms.query("INSERT")
                         if e.has_xdata(APP_PONTO) and '"tue"' in e.get_xdata(APP_PONTO)[0][1]
                         and g.buffer(0.1 * m).contains(Point(e.dxf.insert.x, e.dxf.insert.y))]
            # o ar fica alto (2,00 m): pode ficar perto de tomada baixa, desde que os
            # símbolos não se encostem (30 cm)
            cands = [k for k in _candidatos(g, tinta, portas, m, ocup, moveis_u, 0.30)
                     if k[1].distance(tinta_janelas) > 0.30 * m
                     and all(k[1].distance(o) >= 1.5 * m for o in tues_aqui)]
            def fora(k):
                (px, py), (nx, ny) = ponto_e_direcao(g, k[0], m)
                return not casa_fechada.contains(Point(px - nx * 0.40 * m, py - ny * 0.40 * m))

            def rua(k):          # atrás da parede não há cômodo nenhum (nem garagem)
                (px, py), (nx, ny) = ponto_e_direcao(g, k[0], m)
                q_ = Point(px - nx * 0.40 * m, py - ny * 0.40 * m)
                return not any(o["geo_final"].contains(q_) for o in comodos if o.get("geo_final") is not None)
            ext = [k for k in cands if fora(k)]
            if not ext:
                # pedaço curto de parede (ao lado da janela, por exemplo): o aparelho de 85 cm
                # ainda cabe, com folga menor até o móvel
                ext = [k for k in _candidatos(g, tinta, portas, m, ocup, moveis_u, 0.30, 0.05)
                       if fora(k) and rua(k) and k[1].distance(tinta_janelas) > 0.43 * m
                       and all(k[1].distance(o) >= 1.5 * m for o in tues_aqui)]
            pool = ext or cands
            if pool:
                maior = max(k[2] for k in pool)
                # meio do maior trecho livre (o ar fica centralizado na parede)
                escolha = min((k for k in pool if k[2] >= maior - 1e-6), key=lambda k: abs(k[0] - k[3]))
            bloco = "ADCE_TA_2PT"
            rot = f"Ar {t['btu']} btu" if t.get("btu") else f"{t['W']}W"
        elif t["tipo"] == "chuveiro" and _duchas(ms, g, m):
            # o arquiteto desenhou o chuveiro (braço na parede): a TUE vai na MESMA parede,
            # ao lado do braço (25 a 60 cm), sem encostar no desenho dele
            borda = g.exterior
            alvos = [borda.project(d_) for d_ in _duchas(ms, g, m)]
            cands = _candidatos(g, tinta, portas, m, ocup, None, 0.40)
            perto = [k for k in cands for s0 in alvos
                     if 0.25 * m <= abs(k[0] - s0) <= 0.60 * m]
            if perto:
                escolha = min(perto, key=lambda k: min(abs(abs(k[0] - s0) - 0.30 * m) for s0 in alvos))
            bloco = "ADCE_TA_2PT"
            rot = f"{t['W']}W"
        else:
            # chuveiro/máquina: nunca em cima de vaso, pia ou bancada (louças do arquiteto)
            box_ = moveis_de(g, rets, c["nome_final"], m)[
                "box" if t["tipo"] == "chuveiro" else "maquina"] if t["tipo"] in ("chuveiro", "maquina") else []
            s_box = parede_do_movel(g, box_[0], tinta, m) if box_ else None
            if s_box is not None:
                # box/banheira desenhado como retângulo: o chuveiro fica dentro dele
                escolha = (s_box, None, 0, s_box)
            cands = [] if escolha else [k for k in (_candidatos(g, tinta, portas, m, ocup, moveis_u, 0.60) or
                                 _candidatos(g, tinta, portas, m, ocup, None, 0.60))
                     if louca.is_empty or k[1].distance(louca) > 0.40 * m]
            if cands:
                escolha = max(cands, key=lambda k: (round(longe_porta(k[1]) / (0.10 * m)),
                                                    -abs(k[0] - k[3])))
            bloco = "ADCE_TA_2PT" if t["V"] == 220 else "ADCE_TM_2P"
            rot = f"{t['W']}W"
        if escolha is None:
            print(f"  ! {t['tipo']} {t['W']} W em {c['nome_final']}: sem parede livre — conferir")
            continue
        info = {"tipo": "tue", "comodo": c["nome_final"], "W": t["W"], "V": t["V"], "sub": t["tipo"]}
        if t.get("btu"):
            info["btu"] = t["btu"]
        _por_tue(g, escolha[0], ms, bloco, rot, info, figura, m, esc)
        n += 1
        print(f"  {c['nome_final']:<22} {t['tipo']:<9} {t['W']} W / {t['V']} V  ({bloco})")
    return n


def quadro_distribuicao(pesos, comodos, portas, tinta, tinta_janelas, moveis_tudo, linhas_parede,
                        ms, figura, m, esc):
    """QD no CENTRO DE CARGAS (Arthur, 11/12/2026: "no meio da casa, numa parede que não
    conflita com nada"): média das posições de todos os pontos pesada pela potência; o QD
    vai na parede livre mais perto, de preferência na circulação/hall (senão sala, jantar
    ou cozinha). Nunca banheiro, quarto, porta, móvel, janela ou em cima de outro ponto."""
    sx = sum(x * w for x, _, w in pesos)
    sy = sum(y * w for _, y, w in pesos)
    sw = sum(w for _, _, w in pesos)
    if sw == 0:
        return None
    centro = Point(sx / sw, sy / sw)
    ocup = _ocupados(ms, m)
    extras = [LineString(pp_) for pp_ in _linhas_de(ms, ("DOMEST", "SANIT", "BANCAD"))]
    obst = unary_union([moveis_tudo] + extras) if extras else moveis_tudo
    chuv = [Point(e.dxf.insert.x, e.dxf.insert.y) for e in ms.query("INSERT")
            if e.has_xdata(APP_PONTO) and '"chuveiro"' in e.get_xdata(APP_PONTO)[0][1]]
    banh = unary_union([c["geo_final"] for c in comodos if c.get("geo_final") is not None
                        and any(k in ip.sem_acento(c["nome_final"] or "") for k in BANHEIROS)]
                       or [Point(0, 0).buffer(0)])
    quartos = [c["geo_final"] for c in comodos if c.get("geo_final") is not None
               and any(k in ip.sem_acento(c["nome_final"] or "").upper() for k in ("QUARTO", "SUITE", "DORM"))]
    melhor = None
    for c in comodos:
        g = c.get("geo_final")
        nome = ip.sem_acento(c.get("nome_final") or "")
        if g is None:
            continue
        if any(k in nome for k in QD_COMUM):
            pen = 0.0
        elif any(k in nome for k in QD_ACEITA):
            pen = 1.5          # sala/jantar/cozinha só se a circulação estiver bem mais longe
        else:
            continue
        for s_, q, _, _ in _candidatos(g, tinta, portas, m, ocup, obst, 0.35, 0.30):
            if q.distance(tinta_janelas) <= 0.40 * m or any(q.distance(o) < 1.5 * m for o in chuv):
                continue
            (px, py), (nx, ny) = ponto_e_direcao(g, s_, m)
            # a caixa (≈ 42 x 11 cm) inteira dentro do cômodo, sem encostar em móvel/parede
            ux, uy = -ny, nx
            caixa = LineString([(px + nx * 0.07 * m - ux * 0.21 * m, py + ny * 0.07 * m - uy * 0.21 * m),
                                (px + nx * 0.07 * m + ux * 0.21 * m, py + ny * 0.07 * m + uy * 0.21 * m)]
                               ).buffer(0.01 * m)
            if caixa.intersects(linhas_parede) or (not obst.is_empty and
                                                   caixa.buffer(0.10 * m).intersects(obst)):
                continue
            if banh.contains(Point(px - nx * 0.40 * m, py - ny * 0.40 * m)):
                continue                                   # parede molhada (banheiro atrás)
            if any(no_giro(pt, Point(px + nx * 0.08 * m, py + ny * 0.08 * m), 0.25 * m, m) for pt in portas):
                continue
            nota = q.distance(centro) / m + pen
            # COSTAS DO QD NUM QUARTO (22/12/2026): se atrás do QD há parede LIVRE de quarto
            # (sem cama), ali é lugar de tomada — o QD anda para onde atrás há cama/móvel
            for gq in quartos:
                costas = LineString([(px - nx * 0.30 * m - ux * 0.32 * m, py - ny * 0.30 * m - uy * 0.32 * m),
                                     (px - nx * 0.30 * m + ux * 0.32 * m, py - ny * 0.30 * m + uy * 0.32 * m)])
                if costas.intersection(gq).difference(moveis_tudo).length > 0.05 * m:
                    nota += 1.0
                    break
            if melhor is None or nota < melhor[0]:
                melhor = (nota, c["nome_final"], px, py, nx, ny)
    if melhor is None:
        print("\n  ! QD: nenhuma parede livre na circulação/sala/jantar/cozinha — decidir com o Arthur")
        return None
    _, nome_c, px, py, nx, ny = melhor
    sc = ESC_QD_CM * esc
    # QD EMBUTIDO (como no projeto_eletrico.py antigo, ROT_QD): no bloco do Arthur a linha de
    # cima (y = 0,05, a aba) é a face da parede e o +y local aponta para DENTRO do cômodo;
    # o corpo da caixa (y < 0,05) fica dentro da parede
    ins = (px - nx * 0.05 * sc, py - ny * 0.05 * sc)
    if "QUADROS_E_CAIXAS" not in ms.doc.layers:
        ms.doc.layers.add("QUADROS_E_CAIXAS", color=4)
    _r = ms.add_blockref("Adce_QDG-E", ins, dxfattribs={
        "layer": "QUADROS_E_CAIXAS", "xscale": sc, "yscale": sc, "zscale": sc,
        "rotation": math.degrees(math.atan2(ny, nx)) - 90})
    marca(_r, tipo="qd", comodo=nome_c, W=0)
    tx, ty = px + nx * 0.22 * m, py + ny * 0.22 * m
    ms.add_text("QD", height=H_ROTULO_TUE_CM * esc, dxfattribs={"layer": LAYER_TEXTO}) \
        .set_placement((tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    figura.append(("Q", px, py, nx, ny, "QD"))
    print(f"\nQD (Adce_QDG-E, h = 1,50 m): {nome_c}, a {centro.distance(Point(px, py)) / m:.2f} m "
          f"do centro de cargas ({sw:.0f} W no total)")
    return (px, py)


def _blocos_jardim(doc):
    """Os 3 símbolos de jardim do AVA3 do Arthur (layer PONTOS EXTERNOS), copiados da
    geometria dele (cm). Ponto de inserção: arandela = meio da face do muro, abrindo para
    +x; balizador e espeto = centro."""
    if "ARANDELA_EXT" not in doc.blocks:
        b = doc.blocks.new("ARANDELA_EXT")
        b.add_arc((0, 0), 15.63, -90, 90)
        b.add_line((0, -15.63), (0, 15.63))
    if "BALIZADOR_PISO" not in doc.blocks:
        b = doc.blocks.new("BALIZADOR_PISO")
        b.add_circle((0, 0), 6.72)
        b.add_line((-6.72, 0), (6.72, 0))
        b.add_line((0, -6.72), (0, 6.72))
    if "ESPETO_JARDIM" not in doc.blocks:
        b = doc.blocks.new("ESPETO_JARDIM")
        b.add_circle((0, 0), 9.4)
        b.add_circle((3.05, -1.85), 1.87)
        for (x1, y1, x2, y2) in ((4.25, -3.29, 4.85, -2.35), (3.57, -3.65, 4.90, -1.58),
                                 (3.07, -3.72, 4.77, -1.10), (2.65, -3.68, 4.55, -0.74),
                                 (2.28, -3.56, 4.29, -0.45), (1.96, -3.37, 3.99, -0.23),
                                 (1.67, -3.12, 3.64, -0.07), (1.18, -1.80, 2.24, -0.16),
                                 (1.25, -2.38, 2.79, 0.0), (1.43, -2.79, 3.25, 0.01)):
            b.add_line((x1, y1), (x2, y2))


def luzes_de_jardim(c, g, comodos, portas, divisas, tinta, tinta_janelas, ms, figura, m, esc):
    """Área sem teto: arandelas nos muros, espetos nos cantos e balizadores marcando o
    caminho (fileira pelo meio + um na frente de cada porta que dá para a área)."""
    att = {"layer": LAYER_EXTERNOS, "xscale": esc, "yscale": esc, "zscale": esc}
    outros = unary_union([o["geo_final"] for o in comodos
                          if o is not c and o.get("geo_final") is not None])
    poly = g.simplify(0.02 * m)
    cs = list(poly.exterior.coords)[:-1]
    postos = []

    def texto(x, y):
        ms.add_text(f"{W_LUZ_JARDIM}W", height=H_POT_TOMADA_CM * esc,
                    dxfattribs={"layer": LAYER_TEXTO}).set_placement(
            (x, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # 1) arandelas: só em MURO (parede cheia cujo outro lado não é cômodo da casa)
    na = 0
    for i in range(len(cs)):
        a, b = cs[i], cs[(i + 1) % len(cs)]
        aresta = LineString([a, b])
        L = aresta.length / m
        if L < MURO_MIN_ARANDELA_M:
            continue
        ux, uy = (b[0] - a[0]) / (L * m), (b[1] - a[1]) / (L * m)
        nx, ny = -uy, ux
        meio = aresta.interpolate(0.5, normalized=True)
        if not poly.contains(Point(meio.x + nx * 0.1 * m, meio.y + ny * 0.1 * m)):
            nx, ny = -nx, -ny
        fora = Point(meio.x - nx * 0.6 * m, meio.y - ny * 0.6 * m)
        if not outros.is_empty and outros.contains(fora):
            continue                                   # é a parede da casa, não o muro
        amostras = [aresta.interpolate(t / 20, normalized=True) for t in range(1, 20)]
        if sum(q.distance(tinta) <= 0.04 * m for q in amostras) < 0.8 * len(amostras):
            continue
        n = max(1, round(L / ARANDELA_A_CADA_M))
        for k in range(n):
            t = (k + 0.5) / n
            q = aresta.interpolate(t, normalized=True)
            if q.distance(tinta) > 0.04 * m or q.distance(tinta_janelas) < 0.3 * m:
                continue
            _r = ms.add_blockref("ARANDELA_EXT", (q.x, q.y), dxfattribs={
                **att, "rotation": math.degrees(math.atan2(ny, nx))})
            marca(_r, tipo="jardim", sub="arandela", comodo=c["nome_final"], W=W_LUZ_JARDIM)
            texto(q.x + nx * 0.32 * m, q.y + ny * 0.32 * m)
            figura.append(("A", q.x, q.y, nx, ny))
            postos.append(Point(q.x, q.y))
            na += 1

    # 2) espetos: um em cada canto convexo do jardim, 40 cm para dentro
    ne = 0

    def casa_dos_dois_lados(a, b):
        """A aresta a-b é parede da CASA (do outro lado tem cômodo)?"""
        ar = LineString([a, b])
        mp = ar.interpolate(0.5, normalized=True)
        L = ar.length or 1
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        if poly.contains(Point(mp.x + nx * 0.1 * m, mp.y + ny * 0.1 * m)):
            nx, ny = -nx, -ny
        return (not outros.is_empty) and outros.buffer(0.3 * m).contains(
            Point(mp.x + nx * 0.4 * m, mp.y + ny * 0.4 * m))
    vaos = unary_union([e[0] for e in entradas_do_comodo(g, c["nome_final"], comodos, portas,
                                                          divisas, m)] or [Point(0, 0).buffer(0)])
    for i in range(len(cs)):
        p0, p1, p2 = cs[i - 1], cs[i], cs[(i + 1) % len(cs)]
        if LineString([p0, p1]).length < 1.0 * m or LineString([p1, p2]).length < 1.0 * m:
            continue
        v1 = ((p0[0] - p1[0]), (p0[1] - p1[1])); v2 = ((p2[0] - p1[0]), (p2[1] - p1[1]))
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        bx, by = v1[0] / l1 + v2[0] / l2, v1[1] / l1 + v2[1] / l2
        lb = math.hypot(bx, by)
        if lb < 1e-6:
            continue
        q = Point(p1[0] + bx / lb * 0.40 * m, p1[1] + by / lb * 0.40 * m)
        if not poly.buffer(-0.15 * m).contains(q):
            continue                                   # canto côncavo (pra dentro)
        if casa_dos_dois_lados(p0, p1) and casa_dos_dois_lados(p1, p2):
            continue                                   # canto entre paredes da casa (poço/recuo)
        if not vaos.is_empty and q.distance(vaos) < 0.8 * m:
            continue                                   # canto de porta: é passagem
        _r = ms.add_blockref("ESPETO_JARDIM", (q.x, q.y), dxfattribs=att)
        marca(_r, tipo="jardim", sub="espeto", comodo=c["nome_final"], W=W_LUZ_JARDIM)
        texto(q.x, q.y - 0.18 * m)
        figura.append(("E", q.x, q.y))
        postos.append(q)
        ne += 1

    # 3) balizadores: caminho pelo meio do maior retângulo + na frente de cada porta
    nb = 0
    x0, y0, x1, y1 = maior_retangulo(g, m)
    deitado = (x1 - x0) >= (y1 - y0)
    comp = ((x1 - x0) if deitado else (y1 - y0)) / m
    qt = max(1, round(comp / BALIZADOR_A_CADA_M))
    passo = comp / qt
    pontos = []
    for k in range(qt):
        d = (k + 0.5) * passo * m
        pontos.append(Point(x0 + d, (y0 + y1) / 2) if deitado else Point((x0 + x1) / 2, y0 + d))
    for vao, Q, viz, tipo in entradas_do_comodo(g, c["nome_final"], comodos, portas, divisas, m):
        mp = vao.interpolate(0.5, normalized=True)
        (ax_, ay_), (bx_, by_) = vao.coords[0], vao.coords[-1]
        Lv = vao.length or 1
        nx, ny = -(by_ - ay_) / Lv, (bx_ - ax_) / Lv
        if not g.contains(Point(mp.x + nx * 0.3 * m, mp.y + ny * 0.3 * m)):
            nx, ny = -nx, -ny
        pontos.append(Point(mp.x + nx * 0.6 * m, mp.y + ny * 0.6 * m))
    for q in pontos:
        if not g.buffer(-0.3 * m).contains(q):
            continue
        if any(q.distance(o) < 0.6 * m for o in postos):
            continue
        _r = ms.add_blockref("BALIZADOR_PISO", (q.x, q.y), dxfattribs=att)
        marca(_r, tipo="jardim", sub="balizador", comodo=c["nome_final"], W=W_LUZ_JARDIM)
        texto(q.x, q.y - 0.14 * m)
        figura.append(("B", q.x, q.y))
        postos.append(q)
        nb += 1
    return na, nb, ne


def _png_cad(dxf, destino, caixa, m, recorte=False):
    """Desenha o DXF gerado como no AutoCAD (fundo branco, linhas pretas, símbolos reais),
    sem a layer de conferência das diagonais. recorte=True: só a caixa pedida, sem vizinhos."""
    import pathlib
    import matplotlib
    from ezdxf.fonts import fonts
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    d = ezdxf.readfile(dxf)
    msp = d.modelspace()
    for s in d.styles:
        # só na imagem: a romans_pt tem Ã, Õ e ø (o AutoCAD usa a romans.shx dele)
        if "ROMANS" in (s.dxf.font or "").upper() and "ARIAL" not in s.dxf.name.upper():
            s.dxf.font = "romans_pt.lff"
    for lay_ in (LAYER_DIAGONAIS, ip.LAYER_DIVISAS):
        for e in list(msp.query(f'*[layer=="{lay_}"]')):
            msp.delete_entity(e)
    fig, ax = plt.subplots(figsize=(14, 14))
    if recorte:
        k_ = 14 / max(caixa[2] - caixa[0], caixa[3] - caixa[1])
        fig.set_size_inches((caixa[2] - caixa[0]) * k_, (caixa[3] - caixa[1]) * k_)
        ax.set_position([0, 0, 1, 1])
        ax.axis("off")
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(d), MatplotlibBackend(ax), config=cfg).draw_layout(msp, finalize=False)
    if caixa:
        x0, y0, x1, y1 = caixa
        ax.set_xlim(x0 - 0.3 * m, x1 + 0.3 * m)
        ax.set_ylim(y0 - 0.3 * m, y1 + 0.3 * m)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    if recorte:
        ax.set_xlim(caixa[0], caixa[2])
        ax.set_ylim(caixa[1], caixa[3])
        fig.savefig(destino, dpi=130)
    else:
        fig.savefig(destino, dpi=130, bbox_inches="tight")
    plt.close(fig)


def _png(resultado, extra, figura, destino):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin = extra[:9]
    fig, ax = plt.subplots(figsize=(12, 12))
    X = lambda x: (x - xmin) / m
    Y = lambda y: (y - ymin) / m
    for p, q in paredes:
        ax.plot([X(p[0]), X(q[0])], [Y(p[1]), Y(q[1])], "k", lw=0.7)
    for p, q in janelas:
        ax.plot([X(p[0]), X(q[0])], [Y(p[1]), Y(q[1])], "b", lw=0.7)
    for c in resultado["comodos"]:
        ax.text(*c["rotulo"], c["nome"], ha="center", va="center", fontsize=7, color="0.4")
    for f in figura:
        if f[0] == "L":
            _, x, y, t = f
            ax.add_patch(plt.Circle((X(x), Y(y)), 0.178, fill=False, color="c", lw=1.2))
            ax.plot([X(x) - 0.178, X(x) + 0.178], [Y(y)] * 2, "c", lw=0.8)
            ax.text(X(x), Y(y) - 0.09, t, ha="center", va="center", fontsize=5, color="c")
        elif f[0] == "A":
            _, x, y, nx, ny = f
            ang = math.degrees(math.atan2(ny, nx))
            from matplotlib.patches import Wedge
            ax.add_patch(Wedge((X(x), Y(y)), 0.156, ang - 90, ang + 90, fill=False, color="g", lw=1.2))
        elif f[0] in ("B", "E"):
            _, x, y = f
            r = 0.067 if f[0] == "B" else 0.094
            ax.add_patch(plt.Circle((X(x), Y(y)), r, fill=(f[0] == "E"), color="g", lw=1.2))
        elif f[0] == "S":
            _, x, y, nx, ny, par = f
            ax.add_patch(plt.Circle((X(x) + nx * 0.052, Y(y) + ny * 0.052), 0.052,
                                    fill=par, color="r", lw=1.2))
        else:
            _, x, y, nx, ny, t = f
            L = 0.225
            px, py = X(x), Y(y)
            tri = [(px + nx * 0.07 - ny * 0.085, py + ny * 0.07 + nx * 0.085),
                   (px + nx * 0.07 + ny * 0.085, py + ny * 0.07 - nx * 0.085),
                   (px + nx * L, py + ny * L)]
            ax.add_patch(plt.Polygon(tri, fill=False, color="m", lw=1.2))
            ax.text(px + nx * (L + 0.15), py + ny * (L + 0.15), t, ha="center", va="center",
                    fontsize=5, color="m")
    ax.set_aspect("equal")
    ax.set_title(f"{resultado['origem_dxf']} — luminárias (ciano), interruptores (vermelho), tomadas (magenta), jardim (verde)")
    ax.grid(alpha=0.3)
    fig.savefig(destino, dpi=120, bbox_inches="tight")


if __name__ == "__main__":
    main()
