"""Lê a planta de um arquiteto (DXF) e descobre sozinho os cômodos.

Etapa 1 da "leitura de planta" (Arthur + Claude, 10/12/2026):
  - paredes   : linhas/polilinhas da layer de paredes (PAREDE, WALL, ALVENARIA...)
  - portas    : arcos de abertura da layer de portas (raio de 60 a 120 cm)
  - janelas   : linhas das layers de esquadria/janela/peitoril (fecham o vão da parede)
  - cômodos   : espaços fechados entre as paredes, com o nome escrito pelo arquiteto
  - área e perímetro de cada cômodo (pela face interna das paredes)

Funciona com paredes inclinadas (45°) e planta aberta (cozinha + jantar sem parede).
Nada é alterado no arquivo do arquiteto: ele só é lido.

Uso:
    py importar_planta.py planta.dxf
    py importar_planta.py planta.dxf --janela X1 Y1 X2 Y2    (só uma parte do desenho)
    py importar_planta.py planta.dxf --layer-paredes "MINHA LAYER"

Saída (pasta saida/):
    <nome>_planta.json   cômodos, portas e janelas em METROS, origem no canto da casa
    <nome>_planta.png    figura para conferir o que o programa entendeu
"""
import argparse
import json
import math
import os
import re
import sys
import unicodedata

import ezdxf
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
import normas
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

# palavras que identificam cada coisa no nome da layer (sem acento, maiúsculo)
CHAVES_PAREDE = ("PAREDE", "WALL", "ALVENARIA", "ALV", "A-WALL", "MURO")
CHAVES_PORTA = ("PORTA", "DOOR", "A-DOOR")
CHAVES_JANELA = ("ESQUADRIA", "JANELA", "WINDOW", "PEITORIL", "A-GLAZ", "VIDRO")
# layers que nunca têm parede (móveis, louças, paisagismo...) — usadas ao procurar face de
# parede desenhada na layer errada
CHAVES_NAO_PAREDE = ("MOVE", "MOBIL", "FURN", "SOFA", "ELETRODOM", "SANIT", "LOUCA", "BANCADA",
                     "PAISAG", "TELHADO", "COTA", "DIM", "HATCH", "VEGET", "PISO",
                     "ELETRODUTO", "TUBULACAO", "ELTEX", "ELAUX", "LEGENDA", "CARIMBO",
                     "MOLDURA", "QUADRO")
# contorno fechado de varanda/calçada/deck: dá a forma certa da área aberta que tem nome
CHAVES_PISO_EXTERNO = ("PAVE", "PORCH", "DECK", "PATIO", "VARANDA", "CALCADA")
LAYER_DIVISAS = "CONFERENCIA DIVISAS"   # divisas já decididas, gravadas na cópia (não imprime)
DIVISAS = []
PISOS = []   # contornos lidos (preenchido pelo ler)
CHAVES_TEXTO = ("TEXTO", "TEXT", "NOME", "AMBIENTE", "A-ANNO", "ROOM")

# nomes de cômodo conhecidos (para separar o nome do cômodo de outros textos)
COMODOS_CONHECIDOS = (
    "SALA", "ESTAR", "JANTAR", "COZINHA", "COPA", "QUARTO", "SUITE", "DORM",
    "BANHO", "BANHEIRO", "WC", "LAVABO", "BWC", "CIRC", "CORREDOR", "HALL",
    "SERVICO", "A.S", "LAVANDERIA", "GARAGEM", "VARANDA", "SACADA", "VAR.",
    "VARAN", "QUINTAL", "AREA", "ESCRITORIO", "CLOSET", "DESPENSA", "DEPOSITO",
    "GOURMET", "LAZER", "ESCADA", "TERRACO", "ENTRADA", "VESTIBULO",
)

# planta com nomes em inglês (a 1ª expressão que combinar vale): nome em português
TRADUCAO = (
    (r"(PRIMARY|MASTER|EN-?SUITE).*BATH|ENSUITE", "BANHEIRO SUÍTE"),
    (r"HALF BATH|POWDER", "LAVABO"),
    (r"BATH|RESTROOM|TOILET", "BANHEIRO"),
    (r"(PRIMARY|MASTER) (BED|SUITE)", "SUÍTE"),
    (r"HALLWAY|CORRIDOR|BEDROOM HALL", "CORREDOR"),
    (r"BED ?ROOM *(\d*)", "QUARTO"),
    (r"CLOSET|WARDROBE", "CLOSET"),
    (r"FOYER|ENTRY|ENTRANCE", "HALL DE ENTRADA"),
    (r"LIVING|FAMILY ROOM|GREAT ROOM", "SALA DE ESTAR"),
    (r"DINING", "SALA DE JANTAR"),
    (r"KITCHEN", "COZINHA"),
    (r"LAUNDRY|UTILITY|MUD ?ROOM", "LAVANDERIA"),
    (r"GARAGE\b|CARPORT", "GARAGEM"),
    (r"PORCH|VERANDA|BALCONY|PATIO|DECK", "VARANDA"),
    (r"PANTRY", "DESPENSA"),
    (r"OFFICE|STUDY", "ESCRITÓRIO"),
    (r"BACKYARD|GARDEN|YARD", "JARDIM"),
)

ABERTURA_SEM_PORTA_MAX = 3.50   # m: vão sem porta até isso pode virar divisa (só entre nomes diferentes)
ABERTURA_PONTA_PONTA_MAX = 1.20  # m: vão entre duas pontas de parede (porta sem arco)
AREA_MIN_COMODO = 1.0           # m²: espaço menor que isso não é cômodo
ESPESSURA_MAX_PAREDE = 0.40     # m


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn").upper()


def ZONA(nome):
    n = sem_acento(nome).upper()
    if any(k in n for k in ("QUARTO", "SUITE", "DORM")):
        return "intimo"
    if any(k in n for k in ("BANH", "WC", "LAVABO", "CIRC", "CORRED", "HALL", "COZ", "SERV",
                            "LAVAND", "COPA")):
        return "molhado"
    if any(k in n for k in ("SALA", "JANTAR", "ESTAR", "GARAG", "VARAND", "TV")):
        return "social"
    return None


def traduzir(nome):
    n = sem_acento(nome)
    for exp, pt in TRADUCAO:
        r = re.search(exp, n)
        if r:
            num = r.group(1) if pt == "QUARTO" and r.groups() else ""
            return f"{pt} {num}".strip()
    return nome


def medida_escrita(textos, x, y, m):
    """Área (m²) que o arquiteto escreveu embaixo do nome: "5,24 x 5,08 m" ou "26,6 m²"."""
    achou = {}
    for t in textos:
        dx, dy = abs(t[1] - x) / m, (y - t[2]) / m
        if dx > 0.6 or not 0 < dy < 0.9:
            continue
        s = sem_acento(t[0]).replace(",", ".")
        r = re.fullmatch(r"(\d+\.\d+) ?[X×] ?(\d+\.\d+) ?M?", s)
        if r:
            achou.setdefault("medidas", (dy, float(r.group(1)) * float(r.group(2))))
        r = re.fullmatch(r"(?:A ?= ?|AREA ?[=:] ?)?(\d+(?:\.\d+)?) ?M[2²]", s)
        if r and dy < achou.get("area", (9,))[0]:
            achou["area"] = (dy, float(r.group(1)))
    v = achou.get("medidas") or achou.get("area")
    return v[1] if v else None


def layer_tem(nome, chaves):
    n = sem_acento(nome)
    return any(k in n for k in chaves)


def texto_de(e):
    if e.dxftype() == "MTEXT":
        return e.plain_text().replace("\n", " ").strip()
    return e.dxf.text.strip()


def segmentos(e):
    """Segmentos de reta de uma entidade (LINE, LWPOLYLINE, POLYLINE)."""
    t = e.dxftype()
    if t == "LINE":
        return [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))]
    if t in ("LWPOLYLINE", "POLYLINE"):
        try:
            from ezdxf import path as ezpath
            pts = [(p[0], p[1]) for p in ezpath.make_path(e).flattening(1.0)]
        except Exception:
            return []
        if e.is_closed and pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        return list(zip(pts, pts[1:]))
    return []


def unidade(doc, espessuras):
    """Quantos 'unidades do desenho' valem 1 metro."""
    u = doc.header.get("$INSUNITS", 0)
    tab = {4: 1000.0, 5: 100.0, 6: 1.0}
    if u in tab:
        return tab[u]
    if not espessuras:
        return 100.0
    esp = sorted(espessuras)[len(espessuras) // 2]
    if esp < 1:
        return 1.0      # metros (parede de 0,15)
    if esp < 50:
        return 100.0    # centímetros (parede de 15)
    return 1000.0       # milímetros (parede de 150)


def ler(caminho, janela=None, layer_paredes=None):
    doc = ezdxf.readfile(caminho)
    ms = doc.modelspace()

    def dentro(x, y):
        return janela is None or (janela[0] <= x <= janela[2] and janela[1] <= y <= janela[3])

    paredes, janelas, portas, textos, batentes, vasos, outras = [], [], [], [], [], [], []
    PISOS.clear()
    DIVISAS.clear()
    for e in ms:
        lay = e.dxf.layer
        t = e.dxftype()
        if lay == LAYER_DIVISAS:
            if t == "LINE":
                DIVISAS.append(LineString([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]))
            continue
        if layer_paredes:
            eh_parede = lay in layer_paredes
        else:
            eh_parede = layer_tem(lay, CHAVES_PAREDE)
        if t == "INSERT" and any(k in sem_acento(lay + " " + e.dxf.name)
                                 for k in ("VASO", "BACIA", "SANITARIO")):
            try:
                from ezdxf import bbox as ezbbox
                bb = ezbbox.extents([e])
                if bb.has_data:
                    cx, cy = (bb.extmin.x + bb.extmax.x) / 2, (bb.extmin.y + bb.extmax.y) / 2
                    if dentro(cx, cy) and any(k in sem_acento(e.dxf.name) for k in ("VASO", "BACIA")):
                        vasos.append((cx, cy))
            except Exception:
                pass
            continue
        if t in ("TEXT", "MTEXT"):
            p = e.dxf.insert
            alt = e.dxf.get("char_height" if t == "MTEXT" else "height", 1.0)
            if t == "TEXT" and (e.dxf.get("halign", 0) or e.dxf.get("valign", 0)):
                p = e.dxf.get("align_point", p)       # texto centralizado: o ponto real é esse
            if dentro(p.x, p.y):
                textos.append((texto_de(e), p.x, p.y, lay, alt))
            continue
        if t == "LWPOLYLINE" and e.closed and layer_tem(lay, CHAVES_PISO_EXTERNO):
            pts = [(q[0], q[1]) for q in e.get_points()]
            if len(pts) >= 3 and all(dentro(*q) for q in pts):
                PISOS.append(Polygon(pts).buffer(0))
        if eh_parede:
            for a, b in segmentos(e):
                if dentro(*a) or dentro(*b):
                    paredes.append((a, b))
        elif layer_tem(lay, CHAVES_JANELA):
            for a, b in segmentos(e):
                if dentro(*a) or dentro(*b):
                    janelas.append((a, b))
        elif layer_tem(lay, CHAVES_PORTA):
            if t == "ARC":
                c = e.dxf.center
                if dentro(c.x, c.y):
                    portas.append(e)
            else:
                for a, b in segmentos(e):
                    if dentro(*a) or dentro(*b):
                        batentes.append((a, b))
        elif t == "LINE" and not layer_tem(lay, CHAVES_NAO_PAREDE):
            for a, b in segmentos(e):
                if dentro(*a) or dentro(*b):
                    outras.append((a, b))
    return doc, paredes, janelas, portas, textos, batentes, vasos, outras


def montar(caminho, janela=None, layer_paredes=None):
    USADOS.clear()
    doc, paredes, janelas, arcos, textos, batentes, vasos, outras = ler(caminho, janela, layer_paredes)
    if not paredes:
        sys.exit("Nenhuma parede encontrada. Use --layer-paredes com o nome da layer das paredes.")

    linhas = [LineString(s) for s in paredes if s[0] != s[1]]

    # unidade: pelas "tampas" das paredes (traço curto que fecha a ponta da parede = espessura)
    curtos = sorted(l.length for l in linhas if l.length > 0)
    m = unidade(doc, [c for c in curtos if c < curtos[len(curtos) // 2]] or curtos)
    tol = 0.015 * m                  # 1,5 cm: fecha furinhos entre linhas que quase se tocam
    esp_max = ESPESSURA_MAX_PAREDE * m

    # face de parede desenhada na layer errada (no AVA3, a face interna da parede da
    # cozinha estava na layer TEXTO ELETRICO): linha comprida, paralela a uma parede, a
    # 5–30 cm dela e correndo junto com ela, é a outra face dessa parede
    achadas = _faces_perdidas(linhas, outras, m)
    if achadas:
        linhas += achadas
        paredes += [tuple(l.coords) for l in achadas]

    tinta_paredes = unary_union([l.buffer(tol, cap_style=2) for l in linhas])
    # batente da porta (traços curtos e arquinhos da layer de portas) fecha a fresta entre a
    # parede e a dobradiça; a folha (traço comprido) fica de fora
    pecas_batente = [LineString(b) for b in batentes if b[0] != b[1]
                     and LineString(b).length <= 0.25 * m]
    pecas_batente += [LineString([(q.x, q.y) for q in a.flattening(0.2)]) for a in arcos
                      if a.dxf.radius <= 0.05 * m]
    if pecas_batente:
        tinta_paredes = unary_union([tinta_paredes]
                                    + [b.buffer(tol, cap_style=2) for b in pecas_batente])

    # 1) portas: arco de 55 a 125 cm. O vão fechado é o raio do arco que fica ENCOSTADO na
    #    parede (o outro raio é a folha aberta, que entra no cômodo)
    portas, fechos = [], []
    for a in arcos:
        r = a.dxf.radius / m
        if not 0.55 <= r <= 1.25:
            continue
        c = a.dxf.center
        cand = []
        perto = tinta_paredes.buffer(0.04 * m)
        for q in (a.start_point, a.end_point):
            seg = LineString([(c.x, c.y), (q.x, q.y)])
            # o vão: a ponta encosta no batente e o meio do raio está livre (não corre
            # colado na parede, como a folha aberta encostada)
            # o vão fechado termina no OUTRO batente: passando 6 cm da ponta já é parede.
            # A folha aberta termina no ar (ou encostada de lado numa parede).
            ux, uy = (q.x - c.x) / seg.length, (q.y - c.y) / seg.length
            alem = Point(q.x + ux * 0.06 * m, q.y + uy * 0.06 * m).distance(tinta_paredes) / m
            meio = LineString([seg.interpolate(0.2, normalized=True),
                               seg.interpolate(0.8, normalized=True)])
            colado = meio.intersection(perto).length / meio.length
            cand.append((alem + colado, seg, q))
        cand.sort(key=lambda t: t[0])
        _, seg, q = cand[0]
        qa = cand[1][2]                       # ponta da folha ABERTA (lado do giro)
        fechos.append(seg)
        portas.append({"dobradica": (c.x, c.y), "ponta": (q.x, q.y), "largura": r,
                       "aberta": (qa.x, qa.y)})

    # portão (2 a 7 m): linha comprida da layer de portas com as DUAS pontas na parede
    perto = tinta_paredes.buffer(0.05 * m)
    for a, b in batentes:
        seg = LineString([a, b])
        if 2.0 * m <= seg.length <= 7.0 * m and perto.contains(Point(a)) and perto.contains(Point(b)):
            fechos.append(seg)

    # 2) janelas: as linhas da esquadria fecham o vão na parede
    linhas_janela = [LineString(s) for s in janelas if s[0] != s[1]]

    # 3) passagens sem porta (até 1,20 m) entre duas pontas de parede viram divisa
    passagens = _passagens(linhas, tinta_paredes, m)
    if DIVISAS:
        passagens = [unary_union(DIVISAS)]      # as etapas seguintes usam a mesma divisão

    tinta = unary_union([tinta_paredes]
                        + [f.buffer(tol, cap_style=2) for f in fechos]
                        + [w.buffer(tol, cap_style=2) for w in linhas_janela])

    # 4) contorno da casa: fecha frentes abertas (garagem, varanda) pela "casca" das paredes
    casca = tinta.convex_hull
    livres = []
    for g in getattr(casca.difference(tinta), "geoms", [casca.difference(tinta)]):
        if g.geom_type != "Polygon" or g.area / m ** 2 < AREA_MIN_COMODO:
            continue
        if 2 * g.area / g.length <= esp_max:      # tira de parede, não é cômodo
            continue
        # tira as "tripas" finas (o miolo de uma parede desenhada só com o contorno, que
        # escapa por uma ponta aberta e gruda no cômodo)
        r = 0.6 * esp_max / 2
        aberto = g.buffer(-r, join_style=2).buffer(r, join_style=2)
        for q in getattr(aberto, "geoms", [aberto]):
            if q.geom_type == "Polygon" and q.area / m ** 2 >= AREA_MIN_COMODO:
                livres.append(q.buffer(tol, join_style=2))   # volta à face da parede

    # 6) nome de cada cômodo: texto do arquiteto dentro do espaço
    nomes = _juntar_linhas([t for t in textos
                            if sem_acento(t[0]) and len(t[0]) <= 30
                            and not re.match(r"^(A\s*=|AREA\s*=|\d(?!-CAR|\d* CAR))", sem_acento(t[0]))])
    nomes = [(traduzir(s), x, y) for s, x, y in nomes]
    nomes = [(s, x, y) for s, x, y in nomes if any(k in sem_acento(s) for k in COMODOS_CONHECIDOS)]

    comodos = []
    borda = casca.exterior.buffer(tol * 2)
    for p in livres:
        dentro = [(s, x, y) for s, x, y in nomes if p.contains(Point(x, y))]
        if dentro and all(any(q.contains(Point(x, y)) for q in PISOS) for _, x, y in dentro):
            continue          # varanda/calçada: a forma vem do contorno do piso (abaixo)
        # vaso sanitário num canto sem nome de banheiro = banheiro que o arquiteto não
        # escreveu (ex.: banheiro da suíte do AVA3)
        for vx, vy in vasos:
            if not p.contains(Point(vx, vy)):
                continue
            perto = min(dentro, key=lambda t: math.hypot(t[1] - vx, t[2] - vy), default=None)
            if perto is None or not any(k in sem_acento(perto[0]) for k in ("BANH", "WC", "LAVABO", "BWC")):
                dentro.append(("BANHEIRO", vx, vy))
        if not dentro:
            if p.intersects(borda):
                continue      # sobra entre a casa e o contorno (lado de fora), não é cômodo
            comodos.append({"nome": None, "geo": p})
            continue
        if len(dentro) == 1:
            comodos.append({"nome": dentro[0][0], "geo": p, "rotulo": dentro[0][1:]})
            continue
        # vários nomes no mesmo espaço: primeiro corta nas passagens sem porta (vão entre
        # pontas de parede); o que sobrar junto é planta aberta, cortada reto entre os nomes
        for peca, nms in _cortar_passagens(p, dentro, passagens, m):
            if len(nms) == 1:
                comodos.append({"nome": nms[0][0], "geo": peca, "rotulo": nms[0][1:]})
                continue
            escrita = {(x, y): medida_escrita(textos, x, y, m) for _, x, y in nms}
            # quinas na coordenada EXATA da parede no DXF (o polígono tem folga de 1,5 cm)
            vert = [q for s_ in paredes for q in s_]
            quinas = [min(vert, key=lambda v: math.dist(v, q)) for q in _quinas(peca)]
            for sn, x, y, parte in _dividir(peca, nms, escrita, m, quinas):
                comodos.append({"nome": sn, "geo": parte, "rotulo": (x, y), "dividido": True})

    for q in PISOS:
        g = q.difference(tinta.buffer(tol))
        g = max(getattr(g, "geoms", [g]), key=lambda z: z.area)
        # volta a encostar na face da parede (a folga acima é só para separar os espaços)
        g = g.buffer(tol, join_style=2).intersection(q)
        g = max(getattr(g, "geoms", [g]), key=lambda z: z.area).simplify(0.02 * m)
        dono = [n for n in nomes if g.contains(Point(n[1], n[2]))]
        if len(dono) == 1 and g.area / m ** 2 >= AREA_MIN_COMODO:
            comodos.append({"nome": dono[0][0], "geo": g, "rotulo": dono[0][1:]})

    # 7) origem no canto de baixo à esquerda da casa, tudo em metros
    xmin = min(c["geo"].bounds[0] for c in comodos)
    ymin = min(c["geo"].bounds[1] for c in comodos)

    def M(x, y):
        return [round((x - xmin) / m, 3), round((y - ymin) / m, 3)]

    nomes_usados = {}
    saida = []
    for c in sorted(comodos, key=lambda c: (-c["geo"].centroid.y, c["geo"].centroid.x)):
        g = c["geo"]
        if g.geom_type != "Polygon":
            polys = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"]
            if not polys:
                continue
            g = max(polys, key=lambda q: q.area)
        if g.area / m ** 2 < AREA_MIN_COMODO:
            continue
        nome = c["nome"] or "SEM NOME"
        nomes_usados[nome] = nomes_usados.get(nome, 0) + 1
        if nomes_usados[nome] > 1 or sum(1 for d in comodos if (d["nome"] or "SEM NOME") == nome) > 1:
            nome = f"{nome} {nomes_usados[nome]}"
        c["nome_final"], c["geo_final"] = nome, g
        coords = list(g.simplify(0.5 * m / 100).exterior.coords)[:-1]
        saida.append({
            "nome": nome,
            "poligono": [M(x, y) for x, y in coords],
            "area_m2": round(g.area / m ** 2, 2),
            # perímetro "de parede": fecha as fendas finas (ponta de parede entrando no cômodo)
            "perimetro_m": round(g.buffer(0.3 * m, join_style=2).buffer(-0.3 * m, join_style=2)
                                 .length / m, 2),
            "rotulo": M(*c["rotulo"]) if c.get("rotulo") else M(g.representative_point().x,
                                                                  g.representative_point().y),
            "dividido_sem_parede": bool(c.get("dividido")),
            "area_escrita_m2": medida_escrita(textos, *c["rotulo"], m) if c.get("rotulo") else None,
            "previsao_nbr5410": previsao(nome, g.area / m ** 2, g.length / m),
        })
    # espaço aberto: a linha da divisa também é passagem (por ela se entra no cômodo)
    abertos = [c for c in comodos if c.get("dividido") and c.get("geo_final") is not None]
    for i, a in enumerate(abertos):
        for b in abertos[i + 1:]:
            junto = a["geo_final"].buffer(0.01 * m, join_style=2).intersection(
                b["geo_final"].buffer(0.01 * m, join_style=2))
            for pedaco in getattr(junto, "geoms", [junto]):
                if pedaco.is_empty or pedaco.geom_type != "Polygon":
                    continue
                x0, y0, x1, y1 = pedaco.bounds
                if max(x1 - x0, y1 - y0) < 0.60 * m:
                    continue
                xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
                USADOS.append(LineString([(x0, ym), (x1, ym)] if x1 - x0 > y1 - y0 else [(xm, y0), (xm, y1)]))
    resultado = {
        "origem_dxf": os.path.basename(caminho),
        "unidade_dxf": {1.0: "m", 100.0: "cm", 1000.0: "mm"}.get(m, f"{m}/m"),
        "deslocamento_origem": [round(xmin, 3), round(ymin, 3)],
        "comodos": saida,
        "portas": [{"dobradica": M(*p["dobradica"]), "ponta_fechada": M(*p["ponta"]),
                    "largura": round(p["largura"], 2)} for p in portas],
        "janelas_trechos": len(linhas_janela),
    }
    resultado["divisas_sem_porta"] = [[M(*l.coords[0]), M(*l.coords[-1])] for l in USADOS
                                      if l.geom_type == "LineString" and not l.is_empty]
    return resultado, (doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin, passagens,
                       tinta_paredes, fechos)


def previsao(nome, area, perim):
    """Previsão de cargas da NBR 5410 (regras do curso) para um cômodo."""
    N = normas.PREVISAO
    forte, fraca = N["tug_molhada_W"], N["tug_W"]
    seca = math.ceil(perim / N["tug_perimetro_seca_m"])
    pequeno = area <= N["luz_area_base_m2"]
    n = sem_acento(nome or "")
    if any(k in n for k in ("AREA VERDE", "SEM COBERTURA", "JARDIM", "QUINTAL")):
        return {"tipo": "externo", "iluminacao_W": None, "tugs": [],
                "obs": "área externa: definir com o projetista"}
    luz = N["luz_W_base"]
    if not pequeno:
        luz += N["luz_W_a_cada"] * int((area - N["luz_area_base_m2"]) // N["luz_a_cada_m2"])
    if any(k in n for k in ("BANH", "WC", "LAVABO", "BWC")):
        tugs = [forte]
        obs = "banheiro: 1 TUG de 600 W junto ao lavatório"
    elif any(k in n for k in ("COZINHA", "COPA", "SERVICO", "A.S", "LAVANDERIA", "GOURMET")):
        qt, n600 = math.ceil(perim / N["tug_perimetro_molhada_m"]), N["tug_molhada_qtd_600"]
        tugs = [forte] * min(n600, qt) + [fraca] * max(0, qt - n600)
        obs = "1 TUG a cada 3,5 m de perímetro; 3 primeiras de 600 W"
    elif "GARAGEM" in n:
        # garagem é área molhável (lavar carro): pelo menos 1 TUG de 600 W
        # (decisão do Arthur, 10/12/2026)
        tugs = [forte] + [fraca] * (seca - 1)
        obs = "1 TUG a cada 5 m; garagem é área molhável: 1 de 600 W"
    elif any(k in n for k in ("VARANDA", "SACADA")):
        tugs = [fraca]
        obs = "varanda: no mínimo 1 TUG"
    elif pequeno:
        tugs = [fraca]
        obs = "área até 6 m²: no mínimo 1 TUG"
    else:
        tugs = [fraca] * seca
        obs = "1 TUG a cada 5 m de perímetro"
    return {"tipo": "interno", "iluminacao_W": luz, "tugs": tugs, "obs": obs}


def _faces_perdidas(linhas, outras, m):
    novas = []
    for a, b in outras:
        c = LineString([a, b])
        if c.length < 1.0 * m:
            continue
        ux, uy = (b[0] - a[0]) / c.length, (b[1] - a[1]) / c.length
        for w in linhas:
            if w.length < 0.5 * m:
                continue
            (p, q) = w.coords[0], w.coords[-1]
            wx, wy = (q[0] - p[0]) / w.length, (q[1] - p[1]) / w.length
            if abs(ux * wy - uy * wx) > 0.02:          # não é paralela
                continue
            d = abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux)   # distância entre as retas
            if not 0.05 * m <= d <= 0.30 * m:
                continue
            # correm juntas: a projeção da linha sobre a parede cobre a maior parte dela
            t1 = (a[0] - p[0]) * wx + (a[1] - p[1]) * wy
            t2 = (b[0] - p[0]) * wx + (b[1] - p[1]) * wy
            sob = min(max(t1, t2), w.length) - max(min(t1, t2), 0)
            if sob >= 0.7 * c.length:
                novas.append(c)
                break
    return novas


def _juntar_linhas(textos):
    """Nome escrito em 2 linhas pelo arquiteto ("BANHEIRO" / "SUÍTE") vira um nome só."""
    usados, out = set(), []
    ordem = sorted(range(len(textos)), key=lambda i: -textos[i][2])
    for i in ordem:
        if i in usados:
            continue
        s, x, y, lay, h = textos[i]
        partes, ys = [s], [y]
        atual = (x, y, h)
        for j in ordem:
            if j in usados or j == i:
                continue
            s2, x2, y2, lay2, h2 = textos[j]
            if (abs(h2 - h) < 0.2 * h and abs(x2 - atual[0]) < 2.0 * h
                    and 0 < atual[1] - y2 < 1.9 * h):
                partes.append(s2)
                ys.append(y2)
                usados.add(j)
                atual = (x2, y2, h2)
        usados.add(i)
        out.append((" ".join(partes), x, sum(ys) / len(ys)))
    return out


USADOS = []   # passagens que viraram divisa (para a figura)


def _cortar_passagens(p, nomes, passagens, m):
    """Usa as passagens sem porta só onde elas separam nomes diferentes."""
    pecas = [(p, nomes)]
    for corte in passagens:
        novas = []
        for peca, nms in pecas:
            if len(nms) < 2 or not peca.intersects(corte):
                novas.append((peca, nms))
                continue
            lados = peca.difference(corte.buffer(0.005 * m, cap_style=2))
            partes = [q for q in getattr(lados, "geoms", [lados])
                      if q.geom_type == "Polygon" and q.area / m ** 2 >= AREA_MIN_COMODO]
            grupos = [(q, [n for n in nms if q.contains(Point(n[1], n[2]))]) for q in partes]
            if len(partes) >= 2 and all(g for _, g in grupos) \
                    and sum(len(g) for _, g in grupos) == len(nms):
                novas += [(q.buffer(0.005 * m, join_style=2), g) for q, g in grupos]
                if corte.geom_type == "MultiLineString":
                    USADOS.extend(DIVISAS)
                else:
                    USADOS.append(corte.intersection(peca))
            else:
                novas.append((peca, nms))
        pecas = novas
    return pecas


def _melhor_corte(p, a, b, meio, faz, g1, g2, escrita, m):
    """Onde cortar entre dois grupos de nomes: onde as áreas batem com as que o arquiteto
    escreveu. Sem medida escrita em todos, corta no meio."""
    if not all(escrita.get((n[1], n[2])) for n in g1 + g2):
        return meio
    a1, a2 = (sum(escrita[(n[1], n[2])] for n in g) for g in (g1, g2))
    melhor, passo = (float("inf"), meio), 0.02 * m
    for i in range(1, int((b - a) / passo)):
        c = a + i * passo
        l1, l2 = faz(c)
        erro = abs(p.intersection(l1).area / m ** 2 - a1) / a1 + abs(p.intersection(l2).area / m ** 2 - a2) / a2
        melhor = min(melhor, (erro, c))
    return melhor[1]


def _area_exata(p, a, b, corte, faz, g1, g2, escrita, m):
    """O arquiteto escreveu a área de cada cômodo e as duas batem até 1 %: a divisa é exatamente
    ali (planta de 750 x 1095 do Arthur: cozinha 12,40 m² = 3,35 x 3,70). Senão, devolve None."""
    if not all(escrita.get((n[1], n[2])) for n in g1 + g2):
        return None
    # sem o rebaixo dos vãos de passagem (30 cm em volta não cabem nele); lido 5 mm para dentro da face
    cheio = p.buffer(0.005 * m, join_style=2)
    bx0, by0, bx1, by1 = cheio.bounds
    for k, (v, s) in enumerate(((bx0, 1), (by0, 1), (bx1, -1), (by1, -1))):
        def lado(d):
            q = [(v + s * d, by0), (v + s * d, by1)] if k % 2 == 0 else [(bx0, v + s * d), (bx1, v + s * d)]
            return LineString(q).intersection(cheio).length
        d = next((d for d in (i * 0.005 * m for i in range(1, 63)) if lado(d) >= 0.6 * lado(0.35 * m)), 0)
        if d > 0.005 * m:
            d -= 0.005 * m
            tira = {0: (bx0, by0, bx0 + d, by1), 1: (bx0, by0, bx1, by0 + d),
                    2: (bx1 - d, by0, bx1, by1), 3: (bx0, by1 - d, bx1, by1)}[k]
            cheio = cheio.difference(box(*tira))
    a1, a2 = (sum(escrita[(n[1], n[2])] for n in g) for g in (g1, g2))
    melhor = (float("inf"), corte, 1.0)
    for i in range(-50, 51):
        c = corte + i * 0.001 * m
        if a < c < b:
            e1, e2 = (abs(cheio.intersection(l).area / m ** 2 / w - 1) for l, w in zip(faz(c), (a1, a2)))
            melhor = min(melhor, (max(e1, e2), c, max(e1, e2)))
    return melhor[1] if melhor[2] <= 0.01 else None


def _quinas(p):
    """Quinas onde uma parede termina dentro do espaço aberto (cantos reentrantes)."""
    from shapely.geometry.polygon import orient
    c = list(orient(p.simplify(1e-6), 1.0).exterior.coords)[:-1]
    out = []
    for i, (x, y) in enumerate(c):
        (ax, ay), (bx, by) = c[i - 1], c[(i + 1) % len(c)]
        if (x - ax) * (by - y) - (y - ay) * (bx - x) < 0:
            out.append((x, y))
    return out


def _pela_parede(c, eixo, a, b, quinas, limites, m):
    """Ajuste do Arthur (22/12/2026): a divisa segue a parede. Entre os nomes a e b, vale a linha
    da parede que termina ali, ou a metade do que sobra depois dela até a parede da frente.
    Só troca se ficar a até 40 cm do corte c."""
    alinhado = [q[eixo] for q in quinas]
    metade = [(v + lim) / 2 for v in alinhado for lim in limites]
    cand = [v for v in alinhado + metade if a < v < b and abs(v - c) <= 0.40 * m]
    return min(cand, key=lambda v: abs(v - c), default=c)


def _dividir(p, nomes, escrita=None, m=1.0, quinas=None):
    """Espaço aberto com vários nomes: corta reto (na horizontal ou na vertical) no meio do
    maior vão entre os nomes, e repete em cada lado até sobrar um nome por pedaço."""
    if len(nomes) == 1:
        s, x, y = nomes[0]
        return [(s, x, y, p)]
    quinas = _quinas(p) if quinas is None else quinas      # as do espaço inteiro
    xs = sorted(nomes, key=lambda t: t[1])
    ys = sorted(nomes, key=lambda t: t[2])
    gx = max((b[1] - a[1], i) for i, (a, b) in enumerate(zip(xs, xs[1:])))
    gy = max((b[2] - a[2], i) for i, (a, b) in enumerate(zip(ys, ys[1:])))
    bx0, by0, bx1, by1 = p.bounds
    if gx[0] >= gy[0]:
        i = gx[1]
        g1, g2 = xs[:i + 1], xs[i + 1:]

        def faz(c):
            return box(bx0, by0, c, by1), box(c, by0, bx1, by1)
        a, b, eixo, limites = xs[i][1], xs[i + 1][1], 0, (bx0, bx1)
    else:
        i = gy[1]
        g1, g2 = ys[:i + 1], ys[i + 1:]

        def faz(c):
            return box(bx0, by0, bx1, c), box(bx0, c, bx1, by1)
        a, b, eixo, limites = ys[i][2], ys[i + 1][2], 1, (by0, by1)
    corte = _melhor_corte(p, a, b, (a + b) / 2, faz, g1, g2, escrita or {}, m)
    exata = _area_exata(p, a, b, corte, faz, g1, g2, escrita or {}, m)
    lado1, lado2 = faz(_pela_parede(corte, eixo, a, b, quinas, limites, m) if exata is None else exata)
    out = []
    for lado, g in ((lado1, g1), (lado2, g2)):
        # tira a tirinha de milímetros que sobra ao longo da parede alinhada com o corte
        parte = p.intersection(lado)
        limpa = parte.buffer(-0.02 * m, join_style=2).buffer(0.02 * m, join_style=2)
        parte = limpa if not limpa.is_empty else parte
        if parte.geom_type != "Polygon":
            parte = max(getattr(parte, "geoms", [parte]), key=lambda q: q.area)
        out += _dividir(parte, g, escrita, m, quinas)
    return out


def _passagens(linhas, tinta, m):
    """Vão sem porta: da "tampa" de uma parede (traço curto que fecha a ponta da parede) olha
    para a frente; se bater em outra parede a até 1,20 m, sem nada no meio, o vão vira divisa
    entre os cômodos. Devolve as linhas que fecham esses vãos."""
    esp_max = ESPESSURA_MAX_PAREDE * m
    tampas = [l for l in linhas if 0.05 * m <= l.length <= esp_max]
    cortes = []
    alcance = ABERTURA_SEM_PORTA_MAX * m
    folga = 0.03 * m
    for a in tampas:
        (x1, y1), (x2, y2) = a.coords
        ux, uy = (x2 - x1) / a.length, (y2 - y1) / a.length
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        for nx, ny in ((-uy, ux), (uy, -ux)):
            ini = (mx + nx * folga, my + ny * folga)
            if tinta.contains(Point(ini)):
                continue          # esse lado é o corpo da própria parede
            raio = LineString([ini, (mx + nx * alcance, my + ny * alcance)])
            bate = raio.intersection(tinta)
            if bate.is_empty:
                continue
            pts = [bate] if bate.geom_type == "Point" else [
                Point(c) for g in getattr(bate, "geoms", [bate]) for c in g.coords]
            d = min(Point(ini).distance(q) for q in pts)
            if d < 0.3 * m:
                continue
            # passa um pouco das duas pontas para entrar de vez na parede dos dois lados
            ext = 0.20 * m
            cortes.append(LineString([(mx - nx * ext, my - ny * ext),
                                      (mx + nx * (d + folga + ext), my + ny * (d + folga + ext))]))
    # ponta a ponta: duas pontas de parede próximas (ex.: porta de correr sem arco, vão em
    # diagonal) — liga o meio de uma tampa ao meio da outra
    meios = [(a, a.interpolate(0.5, normalized=True)) for a in tampas]
    for i, (a, ma) in enumerate(meios):
        for b, mb in meios[i + 1:]:
            d = ma.distance(mb)
            if not 0.5 * m <= d <= ABERTURA_PONTA_PONTA_MAX * m:
                continue
            lig = LineString([ma, mb])
            meio = LineString([lig.interpolate(0.08 * m), lig.interpolate(d - 0.08 * m)])
            if meio.intersects(tinta):
                continue
            cortes.append(lig)
    # os cortes mais curtos primeiro: é o vão de verdade
    cortes.sort(key=lambda l: l.length)
    return cortes


def desenhar(resultado, extra, destino):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin = extra[:9]
    fig, ax = plt.subplots(figsize=(12, 12))
    cores = plt.cm.tab20.colors
    for i, c in enumerate(resultado["comodos"]):
        xs = [p[0] for p in c["poligono"]] + [c["poligono"][0][0]]
        ys = [p[1] for p in c["poligono"]] + [c["poligono"][0][1]]
        ax.fill(xs, ys, color=cores[i % 20], alpha=0.45)
        rx, ry = c["rotulo"]
        ax.text(rx, ry, f'{c["nome"]}\n{c["area_m2"]:.2f} m²\nperím. {c["perimetro_m"]:.2f} m'
                + ("\n(dividido sem parede)" if c["dividido_sem_parede"] else ""),
                ha="center", va="center", fontsize=8)
    for a, b in paredes:
        ax.plot([(a[0] - xmin) / m, (b[0] - xmin) / m], [(a[1] - ymin) / m, (b[1] - ymin) / m],
                "k", lw=0.8)
    for a, b in janelas:
        ax.plot([(a[0] - xmin) / m, (b[0] - xmin) / m], [(a[1] - ymin) / m, (b[1] - ymin) / m],
                "b", lw=0.8)
    for p in resultado["portas"]:
        ax.plot([p["dobradica"][0], p["ponta_fechada"][0]], [p["dobradica"][1], p["ponta_fechada"][1]],
                "r", lw=2)
    for a, b in resultado.get("divisas_sem_porta", []):
        ax.plot([a[0], b[0]], [a[1], b[1]], "g--", lw=1.5)
    ax.set_aspect("equal")
    ax.set_title(f'{resultado["origem_dxf"]} — {len(resultado["comodos"])} cômodos, '
                 f'{len(resultado["portas"])} portas (vermelho)')
    ax.grid(alpha=0.3)
    fig.savefig(destino, dpi=110, bbox_inches="tight")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--janela", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--layer-paredes", action="append")
    ap.add_argument("--saida", default="saida")
    a = ap.parse_args()
    resultado, extra = montar(a.dxf, a.janela, a.layer_paredes)
    os.makedirs(a.saida, exist_ok=True)
    base = os.path.join(a.saida, os.path.splitext(os.path.basename(a.dxf))[0] + "_planta")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=1)
    desenhar(resultado, extra, base + ".png")
    print(f"Unidade do desenho: {resultado['unidade_dxf']}")
    print(f"{len(resultado['comodos'])} cômodos, {len(resultado['portas'])} portas:")
    for c in resultado["comodos"]:
        obs = "  (dividido sem parede)" if c["dividido_sem_parede"] else ""
        esc = c.get("area_escrita_m2")
        conf = f"   escrito {esc:6.2f} ({(c['area_m2'] / esc - 1) * 100:+.0f} %)" if esc else ""
        print(f"  {c['nome']:<22} {c['area_m2']:7.2f} m²   perímetro {c['perimetro_m']:6.2f} m{conf}{obs}")
    print("\nPrevisão de cargas (NBR 5410, regras do curso):")
    print(f"  {'CÔMODO':<22} {'ILUM.':>6}  TUGs")
    tot_l = tot_t = 0
    for c in resultado["comodos"]:
        pv = c["previsao_nbr5410"]
        if pv["tipo"] == "externo":
            print(f"  {c['nome']:<22} {'-':>6}  {pv['obs']}")
            continue
        tot_l += pv["iluminacao_W"]
        tot_t += sum(pv["tugs"])
        tugs = ", ".join(f"{w} W" for w in pv["tugs"])
        print(f"  {c['nome']:<22} {pv['iluminacao_W']:>4} W  {len(pv['tugs'])} x ({tugs})")
    print(f"  TOTAL: iluminação {tot_l} W, TUGs {tot_t} W (TUEs ficam com o projetista)")
    print(f"Salvo: {base}.json e {base}.png")


if __name__ == "__main__":
    main()
