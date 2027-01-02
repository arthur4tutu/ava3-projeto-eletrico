"""Etapa 6 — ELETRODUTOS na planta do arquiteto (Arthur + Claude, 11/12/2026).

Lê o <nome>_circuitos.dxf (cada ponto guarda no XDATA "AVA3PONTO" o tipo, o cômodo e o
circuito) e desenha a fiação no padrão do AVA3 (CLAUDE.md, "Fiação / eletrodutos"),
reaproveitando o motor do fiacao.py (curvas, 8 bocas fixas, risquinhos):

  - TRONCO AZUL (spline): sai do QD e vai de luminária em luminária (árvore mais curta a
    partir do QD); em cada bola descem os circuitos do cômodo e o resto segue;
  - RAMAL AMARELO (spline em arco): da luminária do cômodo até cada tomada, interruptor,
    TUE e 2ª luminária do cômodo;
  - JARDIM: AMARELO TRACEJADO (enterrado), da luminária mais perto dentro de casa até o
    jardim e de ponto em ponto;
  - risquinhos em cada trecho (F, N, T, retorno; nº em cima e bitola embaixo), raminho a 65°;
  - no máximo 4 circuitos por eletroduto, e chuveiro em eletroduto próprio (ver condutos);
  - FCA de cada trecho e bitola do eletroduto pela taxa de 40 % -> <nome>_eletrodutos.txt.

Uso:  python3 eletrodutos.py pasta/<nome>_circuitos.dxf --janela X1 Y1 X2 Y2
Saída: <nome>_eletrodutos.dxf, <nome>_eletrodutos.png, <nome>_eletrodutos.txt
"""
import argparse
import json
import math
import os
from itertools import combinations

import ezdxf
from ezdxf import bbox
from ezdxf.path import make_path
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
import normas
import queda
from shapely.geometry import LineString, Point
from shapely.geometry import box as sbox
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

import fiacao as fz
from casa_layout import caixa_texto_real, mover_texto, ponto_texto
import importar_planta as ip
from conectar_eletrodutos import caixa_bloco, info_bloco
from fiacao import AMARELO, AZUL, Fiacao, _cx, _gap, _unit, d_poli, d_poli_ret, sobrepoe

APP = "AVA3PONTO"
I0, FCT, AREA_CABO, fca_de = normas.ate(normas.I0_2C, 10), normas.FCT, normas.AREA_CABO, normas.fca
ELETRODUTO = normas.ELETRODUTO[:6]             # tronco: até 2"
CP, ESC_CP_CM = "ADCE_CP-ALV-70x70", 32.4      # caixa de passagem no piso (escala do AVA3)
JARDIM_SUB = {"arandela": "ARANDELA_EXT", "balizador": "BALIZADOR_PISO", "espeto": "ESPETO_JARDIM"}


def passa(c, fio, fca):
    """I_P < I_D < I_C com I_C = I0 x FCA x FCT (método IFES)."""
    return c["W"] / c["V"] < c["Id"] < I0[fio] * fca * FCT


def bitola_para(c, fca):
    """Menor bitola (a partir da do quadro) que passa com esse FCA; None = fora da tabela."""
    for b in I0:
        if b >= c["fio"] and passa(c, b, fca):
            return b
    return None


def carga_trechos(arestas, circs_hub):
    """Circuitos em cada trecho (pai, filho) = os do filho e de tudo abaixo dele."""
    filhos = {}
    for a, b in arestas:
        filhos.setdefault(a, []).append(b)

    def abaixo(n):
        out = set(circs_hub[n])
        for k in filhos.get(n, []):
            out |= abaixo(k)
        return out
    return {(a, b): sorted(abaixo(b)) for a, b in arestas}


class FiacaoPlanta(Fiacao):
    """O motor do fiacao.py com a geometria lida da planta do arquiteto."""

    max_bocas = {}          # {cômodo: nº máximo de bocas} (--bocas); sem ele, as 8 da caixa
    passar_por = {}         # {frozenset(A, B): meio da porta escolhida pelo projetista}
    vaos = {}               # {frozenset(cômodo A, cômodo B): meio da porta/passagem}
    polir = False            # ligado nas casas com rotas pelas portas (hall de entrada)

    nivel = 0               # o que o livre() exige: 1 = fora das paredes e dentro da casa; 2 = também
    #                         fora de móvel, louça e planta do arquiteto

    def livre(self, ret, *a, **k):
        if not super().livre(ret, *a, **k):
            return False
        if self.nivel and not self.vazio.contains(sbox(*ret)):
            return False
        return self.nivel < 2 or not self.sobre_desenho(ret)

    def sobre_desenho(self, ret):
        return len(self.desenho.query(sbox(*ret), predicate="intersects")) > 0

    def grupo(self, B, clusters, *a, **k):
        """Grupo de risquinhos: num lugar limpo; senão, sobre um móvel; em cima de parede, só se não
        houver mesmo outro lugar (Arthur, 01/01/2027: "entrando na parede / passando da parede")."""
        import contextlib
        import io
        # perto do eletroduto antes de longe: lugar limpo até 60 cm, sobre móvel até 38, e só então mais longe
        # (no jardim, fora da planta mesmo com o raminho comprido: em cima da folhagem não se lê)
        ordem = ((2, 38), (2, 60), (1, 38), (2, 80), (1, 130))
        if k.get("dono") in self.do_jardim:
            ordem = ((2, 38), (2, 80), (2, 130), (1, 130))
        self.raminho_extra = (95, 110, 130) if k.get("dono") in self.do_jardim else ()
        for self.nivel, self.raminho_max in ordem:
            with contextlib.redirect_stdout(io.StringIO()):
                ok = super().grupo(B, clusters, *a, **k)
            if ok:
                break
        self.nivel = 0
        if ok or self.ensaio:
            return ok
        self.na_parede.append([c[0] for c in clusters])
        return super().grupo(B, clusters, *a, **k)

    def __init__(self, doc, linhas, comodos, paredes):
        super().__init__(doc, linhas)
        self.comodos = comodos                       # [(nome, polígono shapely)]
        self.linhas_parede = unary_union([LineString(p) for p in paredes if p[0] != p[1]])
        self.paredes_seg = [p for p in paredes if p[0] != p[1]]
        tudo = unary_union([g for _, g in comodos]).bounds
        self.casa = (tudo[0] - 50, tudo[1] - 50, tudo[2] + 50, tudo[3] + 50)
        # tudo que fica a mais de 20 cm dos cômodos (a parede de fora) é fora da casa
        self.dentro = prep(unary_union([g.buffer(20) for _, g in comodos]))
        self.vazio = prep(unary_union([g.buffer(0.5) for _, g in comodos]))      # sem as paredes
        self.na_parede, self.fixos, self.alturas, self.do_jardim = [], [], {}, set()

    def _portas(self, b):
        # QD da ferramenta: 4 saídas na face + 2 nas pontas = 6 (Arthur, 11/12/2026: escolheu
        # 6 saídas para a iluminação toda ficar em 1,5 mm²)
        if "portas" not in b:
            if b["nome"].upper() == "ADCE_QDG-E":
                from conectar_eletrodutos import _rot_dir, geom_bloco, mundo
                frente = fz.portas(self.doc, b, n_face=4)[:4]
                _, plin = geom_bloco(self.doc, b["nome"])
                ys = [q[1] for q in plin[0]]
                corpo = [q[0] for q in plin[0] if q[1] < max(ys) - 1e-6]
                x0, x1, y0 = min(corpo), max(corpo), min(ys)
                tras = [(mundo(b, x0 + (x1 - x0) * (k + 0.5) / 4, y0), _rot_dir(b, 0, -1))
                        for k in range(4)]
                # + 2 PONTAS (em cima e embaixo do QD): o eletroduto sobe/desce POR DENTRO da
                # parede e entra no teto do cômodo vizinho sem atravessar o quarto de trás
                # (Arthur, 12/12/2026: tronco da circulação passando pela porta do quarto)
                ym = (y0 + max(ys)) / 2
                pontas = [(mundo(b, x0, ym), _rot_dir(b, -1, 0)), (mundo(b, x1, ym), _rot_dir(b, 1, 0))]
                b["portas"] = frente + tras + pontas
            elif b.get("recebe") and not b.get("alimenta"):
                # tomada alimentada pela vizinha da mesma parede: o eletroduto curto chega por
                # um "ombro" do triângulo (canto da base), quase ao longo da parede, um pouco para dentro do cômodo
                from conectar_eletrodutos import _rot_dir, mundo
                b["portas"] = [(mundo(b, 0.121, 0.108), _rot_dir(b, 0.4, 0.9165)),
                               (mundo(b, 0.121, -0.108), _rot_dir(b, 0.4, -0.9165))]
            elif b.get("alimenta"):
                # tomada que alimenta a vizinha: além da ponta, os 2 "ombros" do triângulo
                # (cantos da base), quase ao longo da parede, um pouco para dentro do cômodo — pontos diferentes
                from conectar_eletrodutos import _rot_dir, mundo
                b["portas"] = fz.portas(self.doc, b) + [
                    (mundo(b, 0.121, 0.108), _rot_dir(b, 0.4, 0.9165)),
                    (mundo(b, 0.121, -0.108), _rot_dir(b, 0.4, -0.9165))]
            else:
                b["portas"] = fz.portas(self.doc, b)
        return b["portas"]

    # formas: (a, b) = tangentes de saída/chegada; (a, b, s) = idem + barriga para o lado
    # (s x distância, + esquerda / - direita da corda): a curva pode desviar de porta, texto
    # e outro eletroduto sem sair torta da boca
    FORMAS = Fiacao.FORMAS[:13] + [(a, a, sg * k) for k in (0.12, 0.25, 0.4) for a in (0.3, 0.5)
                                   for sg in (1, -1)] + \
        [(0.5, 0.25, sg * 0.2) for sg in (1, -1)] + [(0.25, 0.5, sg * 0.2) for sg in (1, -1)] + \
        Fiacao.FORMAS[13:] + [(0.7, 0.7, sg * 0.6) for sg in (1, -1)]

    def curva(self, e0, e3, forma, n=40):
        if len(forma) == 2:
            return super().curva(e0, e3, forma, n)
        k = (e0[0], e3[0], forma)
        if k in self._cache:
            return self._cache[k]
        (P0, d0), (P3, d3) = e0, e3
        L = math.dist(P0, P3)
        a, b, sb = forma[:3]
        sb2 = forma[3] if len(forma) > 3 else sb
        ux, uy = (P3[0] - P0[0]) / (L or 1), (P3[1] - P0[1]) / (L or 1)
        nx, ny = -uy, ux
        P1 = (P0[0] + d0[0] * a * L + nx * sb * L, P0[1] + d0[1] * a * L + ny * sb * L)
        P2 = (P3[0] + d3[0] * b * L + nx * sb2 * L, P3[1] + d3[1] * b * L + ny * sb2 * L)

        def B(t):
            u = 1 - t
            return (u ** 3 * P0[0] + 3 * u * u * t * P1[0] + 3 * u * t * t * P2[0] + t ** 3 * P3[0],
                    u ** 3 * P0[1] + 3 * u * u * t * P1[1] + 3 * u * t * t * P2[1] + t ** 3 * P3[1])
        g = dict(fit=[B(j / 8) for j in range(9)], t0=d0, t1=(-d3[0], -d3[1]),
                 amostra=[B(j / n) for j in range(n + 1)], B=B)
        self._cache[k] = g
        return g

    def comodo_de(self, p):
        q = Point(p)
        for nome, g in self.comodos:
            if g.buffer(5).contains(q):
                return nome
        return min(self.comodos, key=lambda c: c[1].distance(q))[0]

    # ---------------------------------------------------------- obstáculos da planta
    def ler_obstaculos(self):
        self.blocos, self.rot_comodo = [], []
        for e in self.ms.query("INSERT"):
            if e.has_xdata(APP):           # só os pontos que a ferramenta pôs (a legenda fica de fora)
                info = info_bloco(self.doc, e)
                info["ret"] = caixa_bloco(self.doc, e)
                if e.dxf.name in JARDIM_SUB.values():       # meia-lua da arandela: a caixa do desenho todo
                    c = bbox.extents([e])
                    info["ret"] = (c.extmin.x, c.extmin.y, c.extmax.x, c.extmax.y)
                info["e"] = e
                self.blocos.append(info)
                self.obst.append(info["ret"])
        self.reservas, self.moveis = [], []
        for e in self.ms.query("TEXT"):
            try:
                r = caixa_texto_real(e)
            except Exception:
                continue
            self.obst.append(r)
            if e.dxf.layer == fz.LAYT:
                self.moveis.append([e, r])      # rótulo de ponto: muda de lugar se precisar
            else:
                # nome do cômodo / rótulo de TUE: o eletroduto foge dele; se ainda assim
                # cruzar, ele anda para o lugar livre mais perto (como no fiacao.py)
                self.reservas.append(r)
                self.moveis.append([e, r])
        # o que o arquiteto desenhou (móveis, louças, plantas...): texto e risquinho preferem fora
        tracos = []
        for e in self.ms:
            ly = e.dxf.layer
            if ly.upper().startswith(("CONFERENCIA", "ELTEX", "ELETRODUTOS", "TEXTO ELETRICO")) or e.has_xdata(APP) \
                    or ly in self.doc.layers and (self.doc.layers.get(ly).is_off() or self.doc.layers.get(ly).is_frozen()):
                continue
            for v in e.virtual_entities() if e.dxftype() == "INSERT" else [e]:
                if v.dxftype() not in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "SPLINE", "ELLIPSE"):
                    continue
                try:
                    pts = [(q.x, q.y) for q in make_path(v).flattening(2.0)]
                except Exception:
                    continue
                if len(pts) > 1 and any(self.casa[0] < x < self.casa[2] and self.casa[1] < y < self.casa[3]
                                        for x, y in pts):
                    tracos.append(LineString(pts))
        self.desenho = STRtree(tracos)
        # paredes: faixa fina em cima de cada linha de parede reta (o raminho do grupo de
        # risquinhos não atravessa parede); parede inclinada entra só na conferência
        self.paredes = []
        for (a, b) in self.paredes_seg:
            if abs(a[0] - b[0]) < 0.5 or abs(a[1] - b[1]) < 0.5:
                self.paredes.append((min(a[0], b[0]) - 0.5, min(a[1], b[1]) - 0.5,
                                     max(a[0], b[0]) + 0.5, max(a[1], b[1]) + 0.5))
        # portas: arco + folha (eletroduto, risquinho e texto não passam por cima)
        self.segs = []
        for e in self.ms:
            if e.dxftype() == "ARC" and 55 <= e.dxf.radius <= 125:
                pts = [(v.x, v.y) for v in e.flattening(1.0)]
                c = (e.dxf.center.x, e.dxf.center.y)
                self.segs += list(zip(pts, pts[1:]))
                self.segs += [(c, pts[0]), (c, pts[-1])]
        # batentes, dobradiças e folha desenhados em linhas na layer das portas: o
        # conferidor olha essas linhas, então o planejamento também desvia delas
        for e in self.ms:
            if e.dxftype() == "LINE" and "PORTA" in e.dxf.layer.upper():
                a_, b_ = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
                if math.dist(a_, b_) > 0.05:
                    self.segs.append((a_, b_))
        self.segs_portas = list(self.segs)
        self.portas_pts = []
        for a, b in self.segs_portas:
            if self.portas_pts and math.dist(self.portas_pts[-1][1][-1], a) < 1e-6:
                self.portas_pts[-1][1].append(b)
            else:
                self.portas_pts.append([None, [a, b]])
        self.portas_pts = [(_cx(pts), pts) for _, pts in self.portas_pts]
        # folha ABERTA de cada porta (a linha desenhada): o tronco pode passar pelo vão e pelo
        # arco, mas não por cima dela
        self.folhas = []
        for e in self.ms:
            if e.dxftype() == "LINE" and any(k in e.dxf.layer.upper() for k in ("PORTA", "DOOR")):
                pts = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
                if 50 <= math.dist(*pts) <= 130:
                    self.folhas.append((_cx(pts), pts))

    # ---------------------------------------------------------- planejamento
    def planejar_planta(self, qd, hubs, arvore, pontos):
        """hubs: {cômodo: bloco da luminária-hub}; arvore: [(pai, filho)] com pai "QD" ou
        cômodo; pontos: {cômodo: [ponto]} (tipo T/S/L, b = bloco)."""
        avisos = []
        b_de = {"QD": qd, **hubs}
        trechos = [dict(b0=b_de[p], b2=b_de[f], pai=p, filho=f, trecho=rot, cs=cs)
                   for p, f, rot, cs in arvore]
        bocas_tronco = {k: 0 for k in hubs}
        for p, f, _, _ in arvore:
            bocas_tronco[f] += 1
            if p != "QD":
                bocas_tronco[p] += 1
        caixas = {}
        for nome, hub in hubs.items():
            caixas[id(hub)] = (hub, list(pontos.get(nome, [])))
            secs = [pt for pt in pontos.get(nome, []) if pt["tipo"] == "L"]
            lst = caixas[id(hub)][1]
            # TOMADAS VIZINHAS NA MESMA PAREDE (Arthur, 12/12/2026: "3 fios indo pro mesmo lugar,
            # não tem necessidade"): a menos de 60 cm uma da outra, a mais longe da luminária
            # sai da mais perto (um eletroduto só da luminária até ali)
            hp = hub["ins"]
            while True:
                tts = [pt for pt in lst if pt["tipo"] == "T" and pt["b"]["nome"] != "ADCE_TA_2PT"]
                pares = [(math.dist(a["p"], c["p"]), a, c) for a in tts for c in tts
                         if a is not c and math.dist(a["p"], c["p"]) < 60
                         and math.dist(a["p"], hp) <= math.dist(c["p"], hp)
                         and a["b"]["nome"] in ("ADCE_TB_2P", "ADCE_TM_2P")
                         and not c.get("filhos") and not a.get("pai_t")]
                if not pares:
                    break
                _, pai_t, filho = min(pares, key=lambda x: x[0])
                lst.remove(filho)
                filho["pai_t"] = True
                filho["b"]["recebe"] = True
                filho["b"].pop("portas", None)
                pai_t["b"]["alimenta"] = True
                pai_t["b"].pop("portas", None)
                caixas.setdefault(id(pai_t["b"]), (pai_t["b"], []))[1].append(filho)
                pai_t.setdefault("filhos", []).append(filho)
            # 3 luzes ou mais: de luminária em luminária pela mais perto, e não todas saindo da 1ª
            feitas = [(hub, None)]
            for sec in sorted(secs, key=lambda q: math.dist(q["p"], hp)):
                b_pai, pai = min(feitas, key=lambda fb: round(math.dist(fb[0]["ins"], sec["p"]), 3))
                if pai is not None:
                    lst.remove(sec)
                    caixas.setdefault(id(b_pai), (b_pai, []))[1].append(sec)
                    pai.setdefault("filhos", []).append(sec)
                feitas.append((sec["b"], sec))
            # cada tomada, TUE e interruptor das luzes do cômodo sai da luminária mais perto dele
            for pt in [q for q in lst if secs and not q.get("filhos") and (q["tipo"] == "T" or (
                    q["tipo"] == "S" and not q.get("colados") and not q.get("comanda")))]:
                for sec in sorted(secs, key=lambda q: math.dist(q["p"], pt["p"])):
                    if math.dist(pt["p"], sec["p"]) + 20 < math.dist(pt["p"], hp) and \
                            len(caixas.get(id(sec["b"]), (0, []))[1]) < 7:
                        lst.remove(pt)
                        caixas.setdefault(id(sec["b"]), (sec["b"], []))[1].append(pt)
                        sec.setdefault("filhos", []).append(pt)
                        break
            linhas_tr = [(b_de[p]["ins"], b_de[f]["ins"]) for p, f, _, _ in arvore if nome in (p, f)]

            def cruza_tronco(sec, pt):
                return any(_cruza_seg(sec["p"], pt["p"], p1, p2) for p1, p2 in linhas_tr)
            while len(lst) + bocas_tronco[nome] > self.max_bocas.get(nome, 8):
                if not secs or all(cruza_tronco(secs[0], pt) for pt in lst if pt["tipo"] != "L"):
                    # sem 2ª luminária: uma tomada passa a sair da tomada vizinha do mesmo
                    # cômodo (ramal tomada -> tomada, pelo canto da base do triângulo)
                    tts = [pt for pt in lst if pt["tipo"] == "T" and pt["b"]["nome"] != "ADCE_TA_2PT"]
                    pares = [(math.dist(a["p"], c["p"]), a, c) for a in tts for c in tts
                             if a is not c and not c.get("filhos") and not a.get("pai_t")]
                    if not pares:
                        avisos.append(f"{nome}: bola central passaria de 8 bocas e não há outra caixa")
                        break
                    _, filho, pai_t = min(pares, key=lambda x: x[0])
                    lst.remove(filho)
                    filho["pai_t"] = True
                    pai_t["b"]["alimenta"] = True
                    pai_t["b"].pop("portas", None)
                    caixas.setdefault(id(pai_t["b"]), (pai_t["b"], []))[1].append(filho)
                    pai_t.setdefault("filhos", []).append(filho)
                    avisos.append(f"{nome}: {len(lst) + 1 + bocas_tronco[nome]} bocas -> uma tomada "
                                  f"sai da tomada vizinha")
                    continue
                sec = secs[0]
                tom = [pt for pt in lst if pt["tipo"] == "T" or
                       (pt["tipo"] == "S" and pt.get("letra") == sec.get("letra"))]
                tom = [pt for pt in tom if not cruza_tronco(sec, pt)]
                if not tom:
                    avisos.append(f"{nome}: bola central passaria de 8 bocas")
                    break
                hp = hub["ins"]
                mv = max(tom, key=lambda pt: math.dist(pt["p"], hp) - math.dist(pt["p"], sec["p"]))
                lst.remove(mv)
                caixas.setdefault(id(sec["b"]), (sec["b"], []))[1].append(mv)
                sec.setdefault("filhos", []).append(mv)
                avisos.append(f"{nome}: bola central passaria de 8 bocas -> um ponto passa a "
                              f"sair da 2ª luminária do cômodo")
        ligs = [dict(tipo="azul", b0=t["b0"], b2=t["b2"], t=t) for t in trechos]
        for _, (bh, pts) in caixas.items():
            for pt in pts:
                ligs.append(dict(tipo="amarelo", b0=bh, b2=pt["b"], pt=pt))
        troncos = [l for l in ligs if l["tipo"] == "azul"]
        ramais = [l for l in ligs if l["tipo"] == "amarelo"]

        def ang(v):
            return math.atan2(v[1], v[0])

        def dif(a, b):
            return (a - b + math.pi) % (2 * math.pi) - math.pi

        uso = {}
        for i, l in enumerate(ligs):
            for lado in ("b0", "b2"):
                uso.setdefault(id(l[lado]), (l[lado], []))[1].append((i, lado))
        opcoes, sem_boca = {}, set()
        self.falhas = 0
        for bid, (b, itens) in uso.items():
            ps = self._portas(b)
            if len(ps) == 1:
                for i, lado in itens:
                    ligs[i]["e" + lado[1]] = ps[0]
                continue
            if len(itens) > len(ps):
                avisos.append(f"{b['nome']} em {self.comodo_de(self._centro(b))}: {len(itens)} "
                              f"eletrodutos para {len(ps)} bocas")
                self.falhas += 1
                for i, lado in itens[len(ps):]:
                    sem_boca.add(i)
                itens = itens[:len(ps)]
            c = self._centro(b)
            alvos = {(i, lado): self._centro(ligs[i]["b2" if lado == "b0" else "b0"])
                     for i, lado in itens}
            itens = sorted(itens, key=lambda it: ang((alvos[it][0] - c[0], alvos[it][1] - c[1])))
            ordem = sorted(range(len(ps)), key=lambda k: ang((ps[k][0][0] - c[0], ps[k][0][1] - c[1])))
            n = len(itens)
            cands = []
            for sub in combinations(ordem, n):
                for r in range(n):
                    dist = [(it, sub[(j + r) % n]) for j, it in enumerate(itens)]
                    custo = sum(dif(ang((alvos[it][0] - ps[k][0][0], alvos[it][1] - ps[k][0][1])),
                                    ang(ps[k][1])) ** 2 for it, k in dist)
                    cands.append((custo, dist))
            cands.sort(key=lambda x: x[0])
            opcoes[bid] = [d for _, d in cands[:10]]
        if sem_boca:
            troncos[:] = [l for i, l in enumerate(ligs) if l in troncos and i not in sem_boca]
            ramais[:] = [l for i, l in enumerate(ligs) if l in ramais and i not in sem_boca]
            for bid in list(opcoes):
                opcoes[bid] = [[(it, k) for it, k in d if it[0] not in sem_boca] for d in opcoes[bid]]

        def aplicar(idx):
            for bid, lst in opcoes.items():
                for (i, lado), k in lst[idx.get(bid, 0)]:
                    ligs[i]["e" + lado[1]] = self._portas(uso[bid][0])[k]

        def proprio(cv, b):
            meio = cv[3:-3]
            if b["nome"] == "ADCE_LINCT":
                c, r = self._centro(b), self._raio(b)
                # os trechos da ponta também contam: num eletroduto comprido eles têm mais de 20 cm e
                # a curva cruzava a bola por dentro sem ser vista
                return any(math.dist(p, c) < r + 0.5 for p in meio) or \
                    any(d_ponto_seg(c, u, v) < r - 1 for k in (cv[:5], cv[-5:]) for u, v in zip(k, k[1:]))
            return d_poli_ret(meio, b["ret"]) < 1.0

        def porta_cruza(cv):
            return any(_gap(_cx(cv), cx) < 1.0 and d_poli(cv, pts) < 1.0 for cx, pts in self.portas_pts)

        def folha_cruza(cv):
            return any(_gap(_cx(cv), cx) < 1.0 and d_poli(cv, pts) < 1.0 for cx, pts in self.folhas)

        def paredes_a_mais(l, cv):
            """Paredes que o tronco atravessa além do necessário (0 se há porta entre os cômodos)."""
            nome = {id(b): n for n, b in hubs.items()}
            a, b = nome.get(id(l["b0"]), "QD"), nome.get(id(l["b2"]), "QD")
            if "QD" in (a, b):
                return 0
            por = self.passar_por.get(frozenset((a, b)))
            if por and min(math.dist(p, por) for p in cv) > 25:
                return 1                        # fora da porta que o projetista escolheu
            hit = LineString(cv).intersection(self.linhas_parede)
            n = 0 if hit.is_empty else len(getattr(hit, "geoms", [hit]))
            return max(0, (n + 1) // 2 - (0 if frozenset((a, b)) in self.vaos else 1))

        def barra(l, cv):
            """O que o eletroduto não pode cruzar: ramal, qualquer linha da porta; tronco (Arthur,
            22/12/2026: "usa as portas para passar os eletrodutos"), só a folha."""
            return folha_cruza(cv) if l["tipo"] == "azul" else porta_cruza(cv)

        def perto_parede(cv):
            m = cv[len(cv) // 2]
            return self.linhas_parede.distance(Point(m)) < 25

        def caixa(cv, f=12):
            xs = [p[0] for p in cv]
            ys = [p[1] for p in cv]
            return (min(xs) - f, min(ys) - f, max(xs) + f, max(ys) + f)

        def toca(a, b):
            return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])

        # PESOS: cruzar (eletroduto, porta, texto) é erro de verdade; encostar é defeito
        CRUZA, PERTO = 8, 1

        def avaliar(l, forma, azuis, amarelos, eu=None):
            g = self.curva(l["e0"], l["e2"], forma)
            cv = g["amostra"]
            cx = caixa(cv)
            viol, motivos, bate = 0, [], []
            ponta = (l["b0"], l["b2"])
            for b in self.blocos:
                if b is l["b0"] or b is l["b2"] or not toca(cx, b["ret"]):
                    continue
                d = d_poli_ret(cv, b["ret"])
                if d < 0.5:
                    viol += CRUZA
                    motivos.append(f"passa por cima do símbolo {b['nome']}")
                elif d < (6 if l["tipo"] == "azul" else 2):
                    viol += PERTO
                    motivos.append(f"perto do símbolo {b['nome']}")
            for a in azuis:
                if a is eu or not toca(cx, a["cx"]):
                    continue
                zonas = [(self._centro(b), self._raio(b) + 4) for b in ponta
                         if b is a["b0"] or b is a["b2"]]
                justas = [(c_, r_ - 3) for c_, r_ in zonas]     # só a própria caixa
                d = d_poli(cv, a["cv"], zonas)
                if d_poli(cv, a["cv"], justas) < 0.5:
                    viol += CRUZA
                    motivos.append(f"cruza o tronco {a['trecho']}")
                    bate.append(a)
                elif d < (10 if l["tipo"] == "azul" else 5):
                    viol += PERTO
                    motivos.append(f"encosta no tronco {a['trecho']}")
                    bate.append(a)
            for y in amarelos:
                if y is eu or not toca(cx, y["cx"]):
                    continue
                zonas = [(self._centro(b), self._raio(b) + 3) for b in ponta
                         if b is y["b0"] or b is y["b2"]]
                d = d_poli(cv, y["cv"], zonas)
                if d_poli(cv, y["cv"], [(c_, r_ - 2) for c_, r_ in zonas]) < 0.5:
                    viol += CRUZA
                    motivos.append("cruza outro ramal")
                elif d < 3:
                    viol += PERTO
                    motivos.append("encosta em outro ramal")
            for r in self.reservas:
                if toca(cx, r):
                    d = d_poli_ret(cv, r)
                    if d < 0.5:
                        # nome de cômodo do arquiteto: o eletroduto segue o caminho dele e o
                        # NOME anda para um lugar livre depois (mover_rotulos) — pesa pouco
                        viol += PERTO
                        motivos.append("passa sobre um texto")
            if self.polir and l["tipo"] == "azul":
                n_p = paredes_a_mais(l, cv)
                if n_p:
                    viol += CRUZA * n_p
                    motivos.append("atravessa parede tendo porta")
            if any(toca(cx, pc) for pc, _ in self.portas_pts) and barra(l, cv):
                # nas casas com rota pelas portas, ramal sobre o ARCO pesa pouco; sobre a folha, muito
                leve = self.polir and l["tipo"] == "amarelo" and not folha_cruza(cv)
                viol += 6 if leve else CRUZA
                motivos.append("passa sobre o arco/folha de uma porta")
            if not self.dentro.contains(LineString(cv)):
                viol += 3 * CRUZA
                motivos.append("sai da casa")
            if proprio(cv, l["b0"]) or proprio(cv, l["b2"]):
                viol += CRUZA
                motivos.append("volta para dentro do próprio símbolo")
            if l["tipo"] == "amarelo" and LineString(cv[1:-1]).crosses(self.linhas_parede):
                viol += 2 * CRUZA
                motivos.append("ramal atravessa parede")
            if l["tipo"] == "azul":             # volta à toa: 1 para cada 15 % a mais que a linha reta
                volta = sum(math.dist(u, v) for u, v in zip(cv, cv[1:])) / (math.dist(cv[0], cv[-1]) or 1) - 1
                if volta > 0.15:
                    viol += PERTO * int(volta / 0.15)
                    motivos.append("dá volta")
            if l["tipo"] == "amarelo" and perto_parede(cv):
                viol += PERTO
                motivos.append("acompanha a parede")
            return viol, motivos, g, bate

        def escolher(l, azuis, amarelos, eu=None):
            melhor = None
            for forma in self.FORMAS:
                viol, motivos, g, bate = avaliar(l, forma, azuis, amarelos, eu)
                if melhor is None or viol < melhor[0]:
                    melhor = (viol, forma, motivos, g, bate)
                if viol == 0:
                    break
            return melhor

        def plano(idx):
            aplicar(idx)
            azuis, amarelos, ruins = [], [], set()
            links = {}
            for grupo_l, destino in ((troncos, azuis), (ramais, amarelos)):
                for l in grupo_l:
                    viol, forma, motivos, g, bate = escolher(l, azuis, amarelos)
                    item = dict(b0=l["b0"], b2=l["b2"], cv=g["amostra"], cx=caixa(g["amostra"]), viol=viol,
                                motivos=motivos, geo=g, bend=forma)
                    if l["tipo"] == "azul":
                        item.update(l["t"])
                    else:
                        item["pt"] = l["pt"]
                    destino.append(item)
                    links[id(item)] = l
            # eletrodutos LADO A LADO (mesmas 2 caixas): troca as bocas de chegada entre eles
            # até não se cruzarem (a ordem das bocas tem de ser a mesma nas duas pontas)
            grupos = {}
            for item in azuis:
                grupos.setdefault((id(item["b0"]), id(item["b2"])), []).append(item)
            from itertools import permutations
            for its in grupos.values():
                if len(its) < 2:
                    continue
                ls = [links[id(i)] for i in its]
                e2s = [l["e2"] for l in ls]
                melhor_p = None
                for perm in permutations(range(len(ls))):
                    for l, k in zip(ls, perm):
                        l["e2"] = e2s[k]
                    tmp = []
                    custo = 0
                    outros = [a for a in azuis if a not in its]
                    for l in ls:
                        v, f_, m_, g, _ = escolher(l, outros + tmp, amarelos)
                        tmp.append(dict(b0=l["b0"], b2=l["b2"], cv=g["amostra"], cx=caixa(g["amostra"]),
                                        trecho="", geo=g, bend=f_, viol=v, motivos=m_))
                        custo += v
                    if melhor_p is None or custo < melhor_p[0]:
                        melhor_p = (custo, perm, tmp)
                _, perm, tmp = melhor_p
                for l, k in zip(ls, perm):
                    l["e2"] = e2s[k]
                for item, t in zip(its, tmp):
                    item.update(cv=t["cv"], cx=t["cx"], geo=t["geo"], bend=t["bend"], viol=t["viol"],
                                motivos=t["motivos"])

            # REFAZ (rip-up and reroute): cada eletroduto com problema é desenhado de novo
            # olhando TODOS os outros (inclusive os que vieram depois dele), até não melhorar
            for _ in range(4):
                mudou = False
                for item in azuis + amarelos:
                    if not item["viol"]:
                        continue
                    l = links[id(item)]
                    viol, forma, motivos, g, bate = escolher(l, azuis, amarelos, eu=item)
                    atual = avaliar(l, item["bend"], azuis, amarelos, eu=item)[0]
                    if viol < atual:
                        item.update(cv=g["amostra"], cx=caixa(g["amostra"]), viol=viol, motivos=motivos,
                                    geo=g, bend=forma)
                        mudou = True
                    else:
                        item["viol"] = atual
                if not mudou:
                    break
            # TROCA DE BOCAS: dois eletrodutos que chegam na MESMA caixa e se cruzam trocam
            # de boca nessa caixa e são redesenhados; fica se o total dos dois melhorar
            todos = azuis + amarelos
            for _ in range(3):
                trocou = False
                for i, A in enumerate(todos):
                    for B_ in todos[i + 1:]:
                        comum = [b for b in (A["b0"], A["b2"]) if b is B_["b0"] or b is B_["b2"]]
                        if not comum or not toca(A["cx"], B_["cx"]):
                            continue
                        b = comum[0]
                        zonas = [(self._centro(b), 0.1)]
                        if d_poli(A["cv"], B_["cv"], zonas) >= 0.5:
                            continue
                        la, lb = links[id(A)], links[id(B_)]
                        ka = "e0" if la["b0"] is b else "e2"
                        kb = "e0" if lb["b0"] is b else "e2"
                        antes = A["viol"] + B_["viol"]
                        la[ka], lb[kb] = lb[kb], la[ka]
                        va = escolher(la, azuis, amarelos, eu=A)
                        vb = escolher(lb, azuis, amarelos, eu=B_)
                        if va[0] + vb[0] < antes:
                            for it, (v, f_, m_, g, _) in ((A, va), (B_, vb)):
                                it.update(cv=g["amostra"], cx=caixa(g["amostra"]), viol=v, motivos=m_,
                                          geo=g, bend=f_)
                            trocou = True
                        else:
                            la[ka], lb[kb] = lb[kb], la[ka]
                if not trocou:
                    break

            # nota final: cada eletroduto contra todos os outros
            total = 0
            for item in azuis + amarelos:
                l = links[id(item)]
                v, m_, _, bate = avaliar(l, item["bend"], azuis, amarelos, eu=item)
                item["viol"], item["motivos"] = v, m_
                total += v
                if v:
                    ruins |= {id(item["b0"]), id(item["b2"])}
                    for a in bate:
                        ruins |= {id(a["b0"]), id(a["b2"])}
            return total, azuis, amarelos, ruins & set(opcoes)

        idx = {}
        total, azuis, amarelos, ruins = plano(idx)
        tentativas = 0
        while total and tentativas < 12:
            melhorou = False
            for bid in sorted(ruins, key=lambda k: self._centro(uso[k][0])):
                for a in range(1, len(opcoes[bid])):
                    if idx.get(bid, 0) == a:
                        continue
                    novo = {**idx, bid: a}
                    tentativas += 1
                    res = plano(novo)
                    if res[0] < total:
                        idx, (total, azuis, amarelos, ruins) = novo, res
                        melhorou = True
                        break
                if melhorou or tentativas >= 12:
                    break
            if not melhorou:
                break
        aplicar(idx)
        if self.polir or any(c["viol"] >= 6 for c in azuis + amarelos):
            # o que ainda cruza porta, eletroduto ou símbolo: procura um desvio com muito mais
            # curvas e com as bocas livres das duas caixas
            extras = [(a, b, s1, s2) for a in (0.2, 0.5, 0.9) for b in (0.2, 0.5, 0.9)
                      for s1 in (0, 0.25, -0.25, 0.5, -0.5, 0.9, -0.9)
                      for s2 in (0, 0.25, -0.25, 0.5, -0.5, 0.9, -0.9)]
            # TRONCO POR UMA PORTA ESCOLHIDA (--ligar A>B@PORTA): o caminho mais curto por ela, com
            # qualquer boca; o ramal que estava na boca escolhida troca de lugar com ele
            nome_h = {id(b): n for n, b in hubs.items()}
            for T in azuis:
                chave = frozenset((nome_h.get(id(T["b0"])), nome_h.get(id(T["b2"]))))
                por = self.passar_por.get(chave)
                if not por:
                    continue
                l = dict(tipo="azul", b0=T["b0"], b2=T["b2"])
                ps0, ps2 = self._portas(l["b0"]), self._portas(l["b2"])
                velho = [min(ps, key=lambda p: math.dist(p[0], T["cv"][k]))
                         for ps, k in ((ps0, 0), (ps2, -1))]
                outros_az = [c for c in azuis if c is not T]
                presas = [c["cv"][k] for c in outros_az for k in (0, -1)]
                cands = []
                for p0 in ps0:
                    for p2 in ps2:
                        if any(math.dist(p[0], u) < 0.5 for p in (p0, p2) for u in presas):
                            continue
                        l["e0"], l["e2"] = p0, p2
                        melhor = None
                        for forma in extras:
                            cv = self.curva(p0, p2, forma)["amostra"]
                            comp = sum(math.dist(u, v) for u, v in zip(cv, cv[1:]))
                            if comp > 1.8 * math.dist(cv[0], cv[-1]) or (melhor and comp / 100 >= melhor[0]) \
                                    or min(math.dist(p, por) for p in cv) > 25 or folha_cruza(cv):
                                continue
                            v, _, g, _ = avaliar(l, forma, outros_az, [])
                            if melhor is None or v + comp / 100 < melhor[0]:
                                melhor = (v + comp / 100, p0, p2, forma, g)
                        if melhor:
                            cands.append(melhor)
                cands.sort(key=lambda c: c[0])
                feito = None
                for nota_, p0, p2, forma, g in cands[:12]:
                    novo = dict(T, cv=g["amostra"], cx=caixa(g["amostra"]), geo=g, bend=forma, viol=0, motivos=[])
                    az2 = [novo if c is T else c for c in azuis]
                    am2, soma = list(amarelos), nota_
                    # ramais que estavam nas bocas novas, e os que o tronco novo cruzaria
                    mexer = [r for r in amarelos if any(math.dist(p[0], r["cv"][k]) < 0.5 for p in (p0, p2) for k in (0, -1))
                             or d_poli(r["cv"], novo["cv"]) < 3]
                    am2 = [r for r in am2 if not any(r is x for x in mexer)]
                    for r in sorted(mexer, key=lambda r: math.dist(r["cv"][0], r["cv"][-1])):
                        lr = dict(tipo="amarelo", b0=r["b0"], b2=r["b2"])
                        usadas = [c["cv"][k] for c in az2 + am2 for k in (0, -1)]
                        op = None
                        for q0 in self._portas(r["b0"]):
                            for q2 in self._portas(r["b2"]):
                                if any(math.dist(q[0], u) < 0.5 for q in (q0, q2) for u in usadas):
                                    continue
                                lr["e0"], lr["e2"] = q0, q2
                                v, f_, m_, g_, _ = escolher(lr, az2, am2)
                                v += 10 * sum(d_poli(g_["amostra"], c["cv"]) < 3 for c in az2 + am2)
                                cp_ = v + sum(math.dist(u, w) for u, w in zip(g_["amostra"], g_["amostra"][1:])) / 100
                                if op is None or cp_ < op[0]:
                                    op = (cp_, dict(r, cv=g_["amostra"], cx=caixa(g_["amostra"]), geo=g_,
                                                    bend=f_, viol=v, motivos=m_))
                        if op is None:
                            soma += 1000
                            am2.append(r)
                        else:
                            soma += op[0]
                            am2.append(op[1])
                    if feito is None or soma < feito[0]:
                        feito = (soma, az2, am2)
                if feito:
                    azuis[:], amarelos[:] = feito[1], feito[2]
            for _ in range(3):
                mudou = False
                for item in azuis + amarelos:
                    l = dict(tipo="azul" if any(item is a for a in azuis) else "amarelo",
                             b0=item["b0"], b2=item["b2"],
                             e0=None, e2=None)
                    usadas = [c["cv"][k] for c in azuis + amarelos if c is not item for k in (0, -1)]
                    p0s = [p for p in self._portas(l["b0"]) if all(math.dist(p[0], u) > 0.5 for u in usadas)]
                    p2s = [p for p in self._portas(l["b2"]) if all(math.dist(p[0], u) > 0.5 for u in usadas)]
                    l["e0"] = min(self._portas(l["b0"]), key=lambda p: math.dist(p[0], item["cv"][0]))
                    l["e2"] = min(self._portas(l["b2"]), key=lambda p: math.dist(p[0], item["cv"][-1]))
                    atual, item["motivos"], _, _ = avaliar(l, item["bend"], azuis, amarelos, eu=item)
                    item["viol"] = atual
                    if atual < 6:
                        continue
                    melhor = None
                    for p0 in p0s:
                        for p2 in p2s:
                            l["e0"], l["e2"] = p0, p2
                            for forma in extras:
                                g = self.curva(p0, p2, forma)
                                # descarta logo a curva que passa em porta ou muito comprida
                                cv = g["amostra"]
                                comp = sum(math.dist(u, v) for u, v in zip(cv, cv[1:]))
                                if comp > 1.8 * math.dist(cv[0], cv[-1]) + 60 or barra(l, cv) or \
                                        not self.dentro.contains(LineString(cv)):
                                    continue
                                if melhor and comp / 100 >= melhor[0]:
                                    continue
                                # nota: encostar (1) vale o mesmo que 1 m de eletroduto a mais
                                v, m_, g, _ = avaliar(l, forma, azuis, amarelos, eu=item)
                                nt = v + comp / 100 + 5 * sum("encosta" in t_ for t_ in m_)
                                if v < atual and (melhor is None or nt < melhor[0]):
                                    # nem cruza, já junto da caixa, outro que chega na mesma caixa
                                    nt += 10 * sum(d_poli(g["amostra"], c["cv"]) < 4 for c in azuis + amarelos
                                                   if c is not item and toca(caixa(g["amostra"]), c["cx"]))
                                if v < atual and (melhor is None or nt < melhor[0]):
                                    melhor = (nt, forma, m_, g, v)
                    if melhor:
                        g = melhor[3]
                        item.update(cv=g["amostra"], cx=caixa(g["amostra"]), viol=melhor[4],
                                    motivos=melhor[2], geo=g, bend=melhor[1])
                        mudou = True
                if not mudou:
                    break
            # dois que ainda se cruzam chegando na MESMA caixa trocam de boca nela, agora com
            # todas as formas de curva; só fica se os dois juntos melhorarem
            def redesenhar(item, p0, p2, az, am):
                l = dict(tipo="azul" if any(item is a for a in azuis) else "amarelo",
                         b0=item["b0"], b2=item["b2"], e0=p0, e2=p2)
                op = None
                for forma in list(self.FORMAS) + extras:
                    g = self.curva(p0, p2, forma)
                    cv = g["amostra"]
                    comp = sum(math.dist(u, v) for u, v in zip(cv, cv[1:]))
                    if comp > 1.8 * math.dist(cv[0], cv[-1]) + 60 or barra(l, cv) or \
                            not self.dentro.contains(LineString(cv)) or (op and comp / 100 >= op[0]):
                        continue
                    # chega pela frente do ponto: nunca por dentro do próprio símbolo; e o ramal que
                    # fica no mesmo cômodo não entra na parede
                    if any(math.dist(q, self._centro(b)) < math.dist(cv[k], self._centro(b)) - 0.5
                           for b, k in ((item["b0"], 0), (item["b2"], -1)) for q in cv):
                        continue
                    if l["tipo"] == "amarelo" and LineString(cv[1:-1]).crosses(self.linhas_parede):
                        comp += 300
                    v, m_, g, _ = avaliar(l, forma, az, am)
                    if op is None or v + comp / 100 < op[0]:
                        op = (v + comp / 100, v, dict(item, cv=g["amostra"], cx=caixa(g["amostra"]),
                                                      geo=g, bend=forma, viol=v, motivos=m_))
                return op

            def bocas_do(item):
                return [min(self._portas(item[b]), key=lambda p: math.dist(p[0], item["cv"][k]))
                        for b, k in (("b0", 0), ("b2", -1))]
            for _ in range(3):
                trocou = False
                todos = azuis + amarelos
                for A, B_ in ((A, B_) for i, A in enumerate(todos) for B_ in todos[i + 1:]):
                    comum = [b for b in (A["b0"], A["b2"]) if b is B_["b0"] or b is B_["b2"]]
                    if not comum or not toca(A["cx"], B_["cx"]) or \
                            d_poli(A["cv"], B_["cv"], [(self._centro(comum[0]), 0.1)]) >= 0.5:
                        continue
                    pa, pb = bocas_do(A), bocas_do(B_)
                    ka, kb = (0 if X["b0"] is comum[0] else 1 for X in (A, B_))
                    pa[ka], pb[kb] = pb[kb], pa[ka]
                    # os dois se cruzam de verdade, mesmo colado na caixa (o avaliar não vê ali)
                    antes = A["viol"] + B_["viol"] + CRUZA
                    melhor = None
                    for (X, px), (Y, py) in (((A, pa), (B_, pb)), ((B_, pb), (A, pa))):
                        az = [c for c in azuis if c is not A and c is not B_]
                        am = [c for c in amarelos if c is not A and c is not B_]
                        rx = redesenhar(X, *px, az, am)
                        if rx is None:
                            continue
                        (az if any(X is c for c in azuis) else am).append(rx[2])
                        ry = redesenhar(Y, *py, az, am)
                        if ry is None or d_poli(rx[2]["cv"], ry[2]["cv"], [(self._centro(comum[0]), 0.1)]) < 0.5:
                            continue
                        if rx[1] + ry[1] < antes and (melhor is None or rx[0] + ry[0] < melhor[0]):
                            melhor = (rx[0] + ry[0], X, rx[2], Y, ry[2])
                    if melhor:
                        _, X, nx, Y, ny = melhor
                        for lista in (azuis, amarelos):
                            lista[:] = [nx if c is X else ny if c is Y else c for c in lista]
                        trocou = True
                        break
                if not trocou:
                    break
        bocas = {}
        for c in azuis + amarelos:
            for b in (c["b0"], c["b2"]):
                if b["nome"] == "ADCE_LINCT":
                    bocas[id(b)] = bocas.get(id(b), 0) + 1
        return azuis, amarelos, bocas, avisos


def mover_rotulos(f, comodos, grupos=()):
    """Rótulo de ponto (nº, potência, '-1- a') cortado por eletroduto vai para o lugar livre
    mais perto (anel de 4 em 4 cm, até 70 cm), no mesmo cômodo, sem encostar em nada."""
    movidos, presos = 0, 0
    lista_presos, origem = [], {}
    for item in f.moveis:
        e, r = item
        encolhido = e.dxf.height < f.alturas.setdefault(e.dxf.handle, e.dxf.height) - 1e-6
        if encolhido:                   # encolheu numa rodada anterior: tenta de novo no tamanho certo
            f.obst.remove(r)
            e.dxf.height = f.alturas[e.dxf.handle]
            r = item[1] = caixa_texto_real(e)
            f.obst.append(r)
        f1 = 1.5
        rf = (r[0] - f1, r[1] - f1, r[2] + f1, r[3] + f1)
        sobre = any(sobrepoe(r, b["ret"], 0) for b in f.blocos) or \
            any(o is not item and sobrepoe(r, o[1], 0) for o in f.moveis) or \
            any(sobrepoe(r, o, 1.5) for o in [*grupos, *f.fixos]) or \
            any(fz.seg_no_ret(a_, b_, r) for _, (a_, b_) in f.grupos_ret)
        nome_ = e.dxf.layer != fz.LAYT
        # nem nome de cômodo nem texto de ponto ficam sobre parede ou do lado de fora do muro
        # (nota do arquiteto fora da casa não é mexida)
        cxr, cyr = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        if not nome_ or any(g.contains(Point(cxr, cyr)) for _, g in comodos):
            sobre = sobre or not f.vazio.contains(sbox(*r))
        if not sobre and not fz.algum_no_ret(f.segs, rf):
            continue
        if not (f.casa[0] <= cxr <= f.casa[2] and f.casa[1] <= cyr <= f.casa[3]):
            continue                    # notas e tabelas da prancha, fora da casa
        f.obst.remove(r)
        x0, y0 = ponto_texto(e)
        dono = next((g for _, g in comodos if g.buffer(5).contains(Point(x0, y0))), None)
        if dono is None and not nome_:       # texto de ponto do lado de fora: volta para o cômodo dele
            dono = min((g for _, g in comodos), key=lambda g: g.distance(Point(cxr, cyr)))
        achou = None
        # de preferência com 3 cm de folga de qualquer outro texto/símbolo (legível na
        # impressão); só se não houver lugar assim, sem folga. Nome de cômodo pequeno que não
        # cabe em lugar nenhum encolhe (até a metade) e procura de novo
        encolhe = e.dxf.layer != fz.LAYT or e.dxf.height > 10         # nome, "Ar 12000 btu", "5400W"
        # (folga, o que evitar, até que distância): nome de cômodo prefere chão livre, sem móvel embaixo;
        # em cima de parede, só se não houver mais nenhum lugar
        passos = ([(3, 2, 110)] if e.dxf.layer != fz.LAYT else []) + [(3, 1, 160), (0, 1, 160)]
        if encolhe:
            passos += [("menor", 0, 0), (3, 1, 160), (0, 1, 160)] * 3
        for folga, f.nivel, ate in passos + [(3, 0, 160), (0, 0, 160)]:
            if folga == "menor":
                e.dxf.height *= 0.8
                r = caixa_texto_real(e)
                continue
            for raio in range(3, ate, 3):
                for k in range(36):
                    a = 2 * math.pi * k / 36
                    dx, dy = raio * math.cos(a), raio * math.sin(a)
                    nr = (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)
                    if dono is not None and not (dono.contains(Point(nr[0], nr[1])) and
                                                 dono.contains(Point(nr[2], nr[3]))):
                        continue
                    if nome_ and any(sobrepoe(nr, w, 0) for w in f.paredes):
                        continue
                    if not f.livre((nr[0] - folga, nr[1] - folga, nr[2] + folga, nr[3] + folga), f.casa):
                        continue
                    if fz.algum_no_ret(f.segs_portas, nr) or \
                            any(fz.seg_no_ret(a_, b_, nr) for _, (a_, b_) in f.grupos_ret):
                        continue
                    achou = (dx, dy, nr)
                    break
                if achou:
                    break
            if achou:
                break
        f.nivel = 0
        item[1] = r
        if achou:
            dx, dy, nr = achou
            origem[id(e)] = r
            mover_texto(e, (x0 + dx, y0 + dy))
            item[1] = nr
            f.obst.append(nr)
            movidos += 1
        else:
            f.obst.append(r)
            presos += 1
            lista_presos.append(f"'{e.dxf.text}' ({x0:.0f}, {y0:.0f})")
    # DE VOLTA PARA PERTO: quando todos já saíram do caminho, sobra lugar mais perto do
    # ponto — a etiqueta que foi para longe volta (senão parece ser de outro símbolo)
    f.nivel = 1                          # sem voltar para cima da parede nem para fora do muro
    for _ in range(3):
        mudou = False
        for item in sorted(f.moveis, key=lambda it: it[0].dxf.height):
            e, r = item
            r0 = origem.get(id(e))
            if r0 is None or r not in f.obst:
                continue
            longe = math.dist(r[:2], r0[:2])
            if longe < 12:
                continue
            f.obst.remove(r)
            cxo, cyo = (r0[0] + r0[2]) / 2, (r0[1] + r0[3]) / 2
            dono = next((g for _, g in comodos if g.buffer(5).contains(Point(cxo, cyo))), None)
            novo = None
            for raio in range(0, int(longe) - 2, 2):
                for k in range(48 if raio else 1):
                    a = 2 * math.pi * k / 48
                    dx, dy = raio * math.cos(a), raio * math.sin(a)
                    nr = (r0[0] + dx, r0[1] + dy, r0[2] + dx, r0[3] + dy)
                    if dono is not None and not (dono.contains(Point(nr[0], nr[1])) and
                                                 dono.contains(Point(nr[2], nr[3]))):
                        continue
                    if e.dxf.layer != fz.LAYT and any(sobrepoe(nr, w, 0) for w in f.paredes):
                        continue
                    if not f.livre((nr[0] - 1.5, nr[1] - 1.5, nr[2] + 1.5, nr[3] + 1.5), f.casa):
                        continue
                    if fz.algum_no_ret(f.segs_portas, nr) or \
                            any(fz.seg_no_ret(a_, b_, nr) for _, (a_, b_) in f.grupos_ret):
                        continue
                    novo = nr
                    break
                if novo:
                    break
            if novo:
                x0, y0 = ponto_texto(e)
                mover_texto(e, (x0 + novo[0] - r[0], y0 + novo[1] - r[1]))
                item[1] = novo
                f.obst.append(novo)
                mudou = True
            else:
                f.obst.append(r)
        if not mudou:
            break
    f.nivel = 0
    print(f"  rótulos de ponto afastados do eletroduto: {movidos}" + (f"  | sem lugar: {presos}" if presos else ""))
    if lista_presos:
        print("    presos (conferir): " + ", ".join(lista_presos))


def textos_fora_dos_moveis(f, pts, comodos):
    """Último passo: nome de cômodo, nº e potência em cima de móvel, louça ou bancada vão para um lugar
    limpo, com tudo já desenhado. O rótulo de TUE ("5400W", "Ar 18000 btu") também volta para perto do
    símbolo dele quando está a mais de 60 cm. Sem lugar limpo, o texto fica onde está."""
    import re
    movidos = []
    for item in sorted(f.moveis, key=lambda it: -it[0].dxf.height):
        e, r = item
        t, nome_ = e.dxf.text.strip(), e.dxf.layer != fz.LAYT
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        if r not in f.obst:
            continue
        if nome_:
            sala = next((g for _, g in comodos if g.contains(Point(cx, cy))), None)
            if sala is None or len(t) > 16:
                continue                            # nota do arquiteto não é mexida, só nome de cômodo
            alvo, ate, tue = (cx, cy), 250, False
        else:
            tue = bool(re.fullmatch(r"\d+W|Ar .*", t)) and e.dxf.height > 6.5
            tipos = ("tue",) if tue else ("luz", "jardim") if re.fullmatch(r"\d+W", t) else \
                ("tug", "int+tug") if re.fullmatch(r"\d+w", t) else \
                ("tug", "int+tug", "tue", "luz", "jardim") if re.fullmatch(r"\d+", t) else ()
            donos = [q for q in pts if q["tipo"] in tipos and (not t.isdigit() or str(q.get("circ")) == t)]
            if not donos:
                continue
            dono = min(donos, key=lambda q: math.dist(q["p"], (cx, cy)))
            sala = next((g for n, g in comodos if n == dono["comodo"]), None)
            if sala is None or dono["tipo"] == "jardim":
                continue                            # jardim: o texto já foi posto fora das plantas
            alvo, ate = dono["p"], 130 if tue else 40
        longe = math.hypot(max(0, r[0] - alvo[0], alvo[0] - r[2]), max(0, r[1] - alvo[1], alvo[1] - r[3]))
        f.obst.remove(r)
        # nome de cômodo também sai de cima de risquinho, raminho e eletroduto
        cortado = nome_ and (not f.livre(r, f.casa) or fz.algum_no_ret(f.segs, r) or
                             any(fz.seg_no_ret(a_, b_, r) for _, (a_, b_) in f.grupos_ret))
        if not f.sobre_desenho(r) and not cortado and not (tue and longe > 60):
            f.obst.append(r)
            continue
        h0, achou = e.dxf.height, None
        # rótulo de TUE longe e sem lugar limpo: perto do símbolo mesmo que pegue num móvel
        passos = [(2, k, ate) for k in ((1, 0.8, 0.64) if nome_ or tue else (1,))] + \
            ([(1, k, 60) for k in (1, 0.8, 0.64)] if tue and longe > 60 else [(1, 1, ate), (1, 0.8, ate)] if cortado else [])
        for f.nivel, k, lim in passos:
            w, h = (r[2] - r[0]) * k, (r[3] - r[1]) * k
            cands = sorted((math.hypot(max(0, abs(dx) - w / 2), max(0, abs(dy) - h / 2)) if not nome_
                            else math.hypot(dx, dy), dx, dy)
                           for dx in range(-ate - 60, ate + 61, 3) for dy in range(-ate - 60, ate + 61, 3))
            for d, dx, dy in cands:
                if d > lim:
                    break
                nr = (alvo[0] + dx - w / 2, alvo[1] + dy - h / 2, alvo[0] + dx + w / 2, alvo[1] + dy + h / 2)
                rf = (nr[0] - 2, nr[1] - 2, nr[2] + 2, nr[3] + 2)
                if sala.contains(sbox(*nr)) and f.livre(rf, f.casa) and not fz.algum_no_ret(f.segs, rf) and \
                        not any(fz.seg_no_ret(a_, b_, rf) for _, (a_, b_) in f.grupos_ret):
                    achou = (k, nr)
                    break
            if achou:
                break
        f.nivel = 0
        if achou:
            k, nr = achou
            e.dxf.height = h0 * k
            r1 = caixa_texto_real(e)
            x0, y0 = ponto_texto(e)
            mover_texto(e, (x0 + (nr[0] + nr[2] - r1[0] - r1[2]) / 2, y0 + (nr[1] + nr[3] - r1[1] - r1[3]) / 2))
            item[1] = r = nr
            movidos.append(t)
        f.obst.append(r)
    print(f"  textos levados para lugar limpo: {len(movidos)}" + (f" ({', '.join(movidos)})" if movidos else ""))


LONGE_CM = 12            # etiqueta de interruptor mais longe que isso do símbolo entra no aviso


def etiquetas_interruptores(f, pts, comodos):
    """"-2- j" COLADA no interruptor dela (Arthur, 01/01/2027: "identificação muito longe"). Escolhe o
    lugar antes dos risquinhos e fica fixa; os outros textos é que saem da frente. Devolve a folga
    (cm) entre cada etiqueta e a bolinha do interruptor."""
    from conectar_eletrodutos import geom_bloco, mundo
    folgas = {}
    for p in pts:
        if p["tipo"] not in ("int", "int+tug") or p.get("b") is None:
            continue
        s = f"-{p['circ_cmd'] or '?'}- {p['letra']}"
        perto = sorted((math.dist(ponto_texto(it[0]), p["p"]), k) for k, it in enumerate(f.moveis)
                       if it[0].dxf.text == s and it[0].dxf.layer == fz.LAYT)
        circ, _ = geom_bloco(f.doc, p["b"]["nome"])
        if not perto or not circ:
            continue
        item = f.moveis.pop(perto[0][1])
        e, r = item
        c0, r0 = max(circ, key=lambda c: c[1])
        cx, cy = mundo(p["b"], *c0)
        raio = r0 * abs(p["e"].dxf.xscale)
        w, h = r[2] - r[0], r[3] - r[1]
        sala = min((g for _, g in comodos), key=lambda g: g.distance(Point(cx, cy)))
        cands = []
        for i in range(-60, 61):
            for j in range(-50, 51):
                dx, dy = i * 1.5, j * 1.5
                gap = math.hypot(max(0, abs(dx) - w / 2), max(0, abs(dy) - h / 2)) - raio
                if gap >= 1.5:
                    cands.append((gap + 0.05 * abs(dy), gap, cx + dx, cy + dy))
        cands.sort()
        achou = None
        for nota, gap, x, y in cands:
            if achou and nota > achou[0]:
                break
            nr = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if any(sobrepoe(nr, b["ret"], 1) for b in f.blocos) or any(sobrepoe(nr, o, 1.5) for o in f.fixos) or \
                    not sala.contains(sbox(*nr)) or \
                    fz.algum_no_ret(f.segs, (nr[0] - 1, nr[1] - 1, nr[2] + 1, nr[3] + 1)):
                continue
            # em cima de móvel, só se o lugar limpo ficar mais de 6 cm mais longe
            nota += 6 * f.sobre_desenho(nr)
            if achou is None or nota < achou[0]:
                achou = (nota, gap, nr)
        f.obst.remove(r)
        if achou:
            _, gap, nr = achou
            x0, y0 = ponto_texto(e)
            mover_texto(e, (x0 + nr[0] - r[0], y0 + nr[1] - r[1]))
            r = nr
        else:
            gap = math.hypot(max(0, r[0] - cx, cx - r[2]), max(0, r[1] - cy, cy - r[3])) - raio
        folgas[f"{s} ({p['comodo']})" + ("'" if f"{s} ({p['comodo']})" in folgas else "")] = gap
        f.obst.append(r)
        f.fixos.append(r)
        f.textos.append((r, s))
    return folgas


def arvore_setores(qd, hubs_p, circs_hub, nsaidas, circs):
    """Tronco em SETORES: os cômodos são ordenados pelo ângulo em volta do QD e repartidos em
    até 'nsaidas' fatias seguidas (uma por saída do QD). Cada fatia é encadeada pela árvore
    mais curta a partir do QD. Escolhe a repartição com MENOS circuitos no trecho mais cheio
    (FCA melhor); empate -> menos comprimento."""
    nx, ny = -math.sin(qd["rot"]), math.cos(qd["rot"])      # +y local = para dentro do cômodo
    q = qd["ins"]

    def ang(p):
        vx, vy = p[0] - q[0], p[1] - q[1]
        return math.atan2(vx * ny - vy * nx, vx * nx + vy * ny)
    nomes = sorted(hubs_p, key=lambda n: ang(hubs_p[n]))
    melhor = None
    for k in range(1, min(nsaidas, len(nomes)) + 1):
        for cortes in combinations(range(1, len(nomes)), k - 1):
            lim = (0,) + cortes + (len(nomes),)
            grupos = [nomes[a:b] for a, b in zip(lim, lim[1:])]
            arestas, comp = [], 0.0
            for g in grupos:
                a_g = arvore_do_qd(q, {n: hubs_p[n] for n in g})
                arestas += a_g
                pos = {"QD": q, **hubs_p}
                comp += sum(math.dist(pos[a], pos[b]) for a, b in a_g)
            carga = carga_trechos(arestas, circs_hub)
            pior_c = {}
            for cs in carga.values():
                for c in cs:
                    pior_c[c] = max(pior_c.get(c, 0), len(cs))
            fora = sum(1 for c, n in pior_c.items() if bitola_para(circs[c], fca_de(n)) is None)
            sobe = sum(1 for c, n in pior_c.items() if not passa(circs[c], circs[c]["fio"], fca_de(n)))
            pior = max(len(cs) for cs in carga.values())
            # 1º nenhum circuito fora da tabela (ex.: chuveiro pedindo 16 mm²); 2º menos bitolas
            # para subir; 3º trecho mais cheio; 4º comprimento
            chave = (fora, sobe, pior, comp)
            if melhor is None or chave < melhor[0]:
                melhor = (chave, arestas)
    return melhor[1]


MAX_CIRC, MAX_CHUVEIRO = 4, 2       # circuitos no mesmo eletroduto (Arthur, 01/01/2027)
MAX_QD = 10                         # bocas do QD: 4 na frente, 4 atrás, 2 nas pontas


def eh_chuveiro(c):
    return "chuveiro" in c["tipo"]


def cabem(cs, circs):
    """Esses circuitos podem ir juntos no mesmo eletroduto? Chuveiro só com chuveiro, no máximo 2;
    os outros, no máximo 4; bitolas dentro de 3 valores seguidos da série (NBR 5410, 6.2.10.2)."""
    ch = {eh_chuveiro(circs[c]) for c in cs}
    serie = list(normas.I0_2C)
    i = [serie.index(float(circs[c]["fio"])) for c in cs]
    return not cs or (len(ch) == 1 and len(cs) <= (MAX_CHUVEIRO if True in ch else MAX_CIRC)
                      and max(i) - min(i) <= 2)


def condutos(arestas, circs_hub, circs, pos):
    """Cada eletroduto do QD leva um PACOTE de circuitos para um grupo de cômodos. Segue a rota de
    luminária em luminária enquanto o pacote couber; o cômodo que não couber ganha outro eletroduto,
    direto do QD, sem ocupar boca das caixas do caminho. Chuveiros: eletroduto só deles, do QD à
    caixa do banheiro. Devolve [(pai, filho, [circuitos])], do QD para fora."""
    filhos = {}
    for a, b in arestas:
        filhos.setdefault(a, []).append(b)
    proprios = {n: {c for c in cs if not eh_chuveiro(circs[c])} for n, cs in circs_hub.items()}

    def sub(n):
        return proprios[n].union(*[sub(k) for k in filhos.get(n, [])])

    tubos = []                                       # cada um: {"cs": pacote, "ar": [(pai, filho)], "em": {...}}

    def novo(n):
        """Eletroduto(s) do QD até o cômodo n; o 1º segue para os cômodos seguintes."""
        depois = set().union(*[sub(k) for k in filhos.get(n, [])])
        pacotes = []
        for c in sorted(proprios[n], key=lambda c: (c not in depois, c)):
            for pc in pacotes:
                if cabem(pc | {c}, circs):
                    pc.add(c)
                    break
            else:
                pacotes.append({c})
        if len(pacotes) == 2 and not depois:         # 4 + 1 circuitos -> 3 + 2
            todos = sorted(proprios[n])
            meio = (len(todos) + 1) // 2
            if cabem(todos[:meio], circs) and cabem(todos[meio:], circs):
                pacotes = [set(todos[:meio]), set(todos[meio:])]
        ts = [dict(cs=set(pc), ar=[("QD", n)], em={n: set(pc)}) for pc in pacotes]
        tubos.extend(ts)
        seguir(n, ts[0])

    def seguir(n, t):
        resto = []
        for k in sorted(filhos.get(n, []), key=lambda k: (len(sub(k) - t["cs"]), k)):
            if cabem(t["cs"] | sub(k), circs):       # o ramo inteiro cabe
                entrar(n, k, t)
            else:
                resto.append(k)
        for k in resto:
            if cabem(t["cs"] | proprios[k], circs):
                entrar(n, k, t)
            else:
                novo(k)

    def entrar(n, k, t):
        t["cs"] |= proprios[k]
        t["ar"].append((n, k))
        t["em"][k] = set(proprios[k])
        seguir(k, t)

    for n in filhos.get("QD", []):
        novo(n)
    # chuveiros: o do banheiro mais perto do QD primeiro; o próximo segue dele se for mais perto
    banhos = {n: {c for c in cs if eh_chuveiro(circs[c])} for n, cs in circs_hub.items()}
    duchas = []
    for n in sorted((n for n in banhos if banhos[n]), key=lambda n: (math.dist(pos["QD"], pos[n]), n)):
        perto = [t for t in duchas if cabem(t["cs"] | banhos[n], circs)
                 and math.dist(pos[t["ar"][-1][1]], pos[n]) < math.dist(pos["QD"], pos[n])]
        if perto:
            t = min(perto, key=lambda t: math.dist(pos[t["ar"][-1][1]], pos[n]))
            t["ar"].append((t["ar"][-1][1], n))
            t["cs"] |= banhos[n]
            t["em"][n] = banhos[n]
        else:
            duchas.append(dict(cs=set(banhos[n]), ar=[("QD", n)], em={n: banhos[n]}))

    saida = []
    for t in tubos + duchas:
        def abaixo(n, t=t):
            return t["em"][n].union(*[abaixo(k) for a, k in t["ar"] if a == n])
        saida += [(a, b, sorted(abaixo(b))) for a, b in t["ar"]]
    n_qd = sum(a == "QD" for a, _, _ in saida)
    if n_qd > MAX_QD:
        raise SystemExit(f"{n_qd} eletrodutos saindo do QD, que tem {MAX_QD} bocas: decidir com o Arthur.")
    return saida


ZONA = ip.ZONA


def _banheiro(nome):
    return any(k in nome.upper() for k in ("BANH", "WC", "LAVABO"))


def arvore_rotas(pos, zona, saidas_qd, ramais, vaos=None, paredes=None, forcar=()):
    """Casa com hall de entrada: as mesmas rotas por grupo, com o grupo gravado em cada ponto (pelas
    portas) e o custo de cada trecho contando o que ele teria de cruzar: distância + 3 m por porta +
    1,5 m por ramal de outro cômodo + 3 m por luminária no caminho. saidas_qd: [(ponto, direção)]
    das bocas do QD (frente, costas e pontas); ramais: {cômodo: [pontos]}."""
    hubs = [n for n in pos if n != "QD"]

    def seg(a, b, p1, p2):
        n = 300 * portas_no_caminho(p1, p2)
        for h in hubs:
            if h not in (a, b):
                n += 300 * (d_ponto_seg(pos[h], p1, p2) < 50)
            if h != a or a == "QD":
                n += 150 * sum(_cruza_seg(p1, p2, pos[h], q) for q in ramais.get(h, []) if h != b)
        return math.dist(p1, p2) + n

    def custo(a, b):
        extra = 1e4 if _banheiro(a) and not _banheiro(b) else 0
        if "VARANDA" in b.upper() and any("ENTRADA" in h.upper() for h in hubs) and "ENTRADA" not in a.upper():
            extra += 2000                # a luz da varanda sai do hall, ao lado da porta da rua
        if a != "QD":
            # PELAS PORTAS (Arthur, 22/12/2026): com porta/passagem entre os dois, mede o caminho
            # pelo vão; sem porta, cada parede atravessada conta 3 m
            if (a, b) in forcar or (b, a) in forcar:
                return extra
            meio = (vaos or {}).get(frozenset((a, b)))
            cruz = 150 * sum(_cruza_seg(p1, p2, pos[h], q) for h in hubs if h not in (a, b)
                             for q in ramais.get(h, [])
                             for p1, p2 in ([(pos[a], meio), (meio, pos[b])] if meio else [(pos[a], pos[b])]))
            if meio:
                return math.dist(pos[a], meio) + math.dist(meio, pos[b]) + cruz + extra
            hit = LineString([pos[a], pos[b]]).intersection(paredes)
            n_p = 0 if hit.is_empty else (len(getattr(hit, "geoms", [hit])) + 1) // 2
            return math.dist(pos[a], pos[b]) + 300 * n_p + cruz + extra
        return min(seg(a, b, (p[0] + d[0] * 60, p[1] + d[1] * 60), pos[b]) for p, d in saidas_qd) + 60

    arestas = []
    for z in ("social", "molhado", "intimo"):
        grupo = [n for n in hubs if zona.get(n, "molhado") == z]
        if not grupo:
            continue
        primeiro = min(grupo, key=lambda n: (custo("QD", n) + (1e4 if _banheiro(n) else 0), n))
        arestas.append(("QD", primeiro))
        feitos, resto = [primeiro], [n for n in grupo if n != primeiro]
        while resto:
            a, b = min(((a, b) for a in feitos for b in resto), key=lambda ab: (custo(*ab), ab))
            arestas.append((a, b))
            feitos.append(b)
            resto.remove(b)
    return arestas


def d_ponto_seg(p, a, b):
    L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1
    t = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
    return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))


def arvore_zonas(pos):
    """Jeito do Arthur (11/12/2026, desenho à mão): GRUPOS DE CÔMODOS, 1 rota do QD por grupo
    (íntimo, molhado, social). A rota sai do QD para o cômodo do grupo mais perto dele e segue de
    cômodo em cômodo pelo mais perto, sem pular para outro grupo. Cômodo sem grupo conhecido
    entra no grupo do vizinho mais perto."""
    hubs = [n for n in pos if n != "QD"]
    zona = {n: ZONA(n) for n in hubs}
    for n in hubs:
        if zona[n] is None:
            outros = [m for m in hubs if zona[m]]
            zona[n] = zona[min(outros, key=lambda m: math.dist(pos[m], pos[n]))] if outros else "x"
    arestas = []
    for z in sorted(set(zona.values()), key=lambda z: min(math.dist(pos["QD"], pos[n])
                                                         for n in hubs if zona[n] == z)):
        grupo = [n for n in hubs if zona[n] == z]
        # banheiro é fim de linha: só começa a rota se o grupo não tiver outro cômodo
        primeiro = min(grupo, key=lambda n: math.dist(pos["QD"], pos[n]) + 1e4 * _banheiro(n))
        arestas.append(("QD", primeiro))
        feitos, resto = [primeiro], [n for n in grupo if n != primeiro]
        while resto:
            # banheiro é fim de linha: a rota de outro cômodo não passa por dentro dele
            # (22/12/2026: a cozinha do AVA3 ia pelo banho e juntava 10 circuitos no trecho)
            a, b = min(((a, b) for a in feitos for b in resto), key=lambda ab: (
                math.dist(pos[ab[0]], pos[ab[1]])
                + (1e4 if _banheiro(ab[0]) and not _banheiro(ab[1]) else 0)))
            arestas.append((a, b))
            feitos.append(b)
            resto.remove(b)
    return arestas


PORTAS_PLANTA = []          # [(caixa, pontos)] do arco+folha de cada porta (posto no main)


def _cruza_seg(p1, p2, q1, q2):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (o(p1, p2, q1) * o(p1, p2, q2) < 0) and (o(q1, q2, p1) * o(q1, q2, p2) < 0)


def portas_no_caminho(a, b):
    n = 0
    for _, pts in PORTAS_PLANTA:
        if any(_cruza_seg(a, b, q1, q2) for q1, q2 in zip(pts, pts[1:])):
            n += 1
    return n


def chave_arvore(arestas, pos, circs_hub, circs, bocas_proprias, nsaidas):
    """Nota da árvore do tronco (menor = melhor):
    1) circuito sem bitola na tabela; 2) bola acima de 8 bocas / QD sem saída;
    3) ILUMINAÇÃO que teria de subir de 1,5 mm² (Arthur, 11/12/2026: "divida" os troncos
    para a iluminação continuar em 1,5); 4) outras bitolas que sobem; 5) trecho mais cheio;
    6) comprimento total."""
    cds = condutos(arestas, circs_hub, circs, pos)
    pior_c = {}
    for _, _, cs in cds:
        for c in cs:
            pior_c[c] = max(pior_c.get(c, 0), len(cs))
    fora = sobe_luz = sobe = 0
    for c, n in pior_c.items():
        cc = circs[c]
        if bitola_para(cc, fca_de(n)) is None:
            fora += 1
        elif not passa(cc, cc["fio"], fca_de(n)):
            if cc["tipo"].startswith("Ilumina"):
                sobe_luz += 1
            else:
                sobe += 1
    grau = {}
    for a, b, _ in cds:
        grau[a] = grau.get(a, 0) + 1
        grau[b] = grau.get(b, 0) + 1
    estouro = sum(max(0, grau.get(h, 0) + bocas_proprias[h] - 8) for h in bocas_proprias)
    # ROTAS do QD (Arthur, 11/12/2026: "com 3 saídas do quadro eu resolvo a casa toda"):
    # conta os caminhos que saem do QD (eletrodutos lado a lado no mesmo caminho = 1 rota);
    # as bocas do QD (8) limitam o total de eletrodutos
    rotas = len({b for a, b in arestas if a == "QD"})
    estouro += max(0, rotas - nsaidas) * 10
    estouro += max(0, grau.get("QD", 0) - MAX_QD) * 10
    # caminho CURTO (pedido do Arthur): comprimento de cada trecho + meio comprimento de cada
    # eletroduto a mais lado a lado
    comp = sum(math.dist(pos[a], pos[b]) for a, b in arestas)
    comp += 0.5 * (sum(math.dist(pos[a], pos[b]) for a, b, _ in cds) - comp)

    def d_seg(p, a, b):
        ax, ay = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / ((ax * ax + ay * ay) or 1)))
        return math.dist(p, (a[0] + t * ax, a[1] + t * ay))
    # tronco que passa do lado de outra luminária sem entrar nela (o desenho dá a volta nela:
    # "fio grande indo pra longe", Arthur 11/12/2026) -> conta 3 m a mais
    for a, b in arestas:
        if any(d_seg(pos[h], pos[a], pos[b]) < 120 for h in bocas_proprias if h not in (a, b)):
            comp += 300
    # GRUPOS DE CÔMODOS (jeito do Arthur): cada rota leva um grupo — íntimo (quartos/suíte),
    # molhado (circulação, banheiros, cozinha, serviço) e social (jantar, sala, garagem).
    # Trecho ligando dois grupos diferentes conta 2 m a mais.
    for a, b in arestas:
        if a != "QD" and ZONA(a) and ZONA(b) and ZONA(a) != ZONA(b):
            comp += 200
    # pensado desde o início: trecho cuja linha reta passa por cima de porta conta 3 m a mais
    # por porta (o desenho teria de dar a volta ou cruzaria o arco); com 2 eletrodutos, x2
    for a, b, _ in cds:
        comp += 300 * portas_no_caminho(pos[a], pos[b])
    return (fora, estouro, sobe_luz, sobe, comp, max(len(cs) for _, _, cs in cds))


def melhorar_arvore(arestas, pos, circs_hub, circs, bocas_proprias, nsaidas):
    """Busca local: troca o 'pai' de uma luminária (o QD ou outra luminária) enquanto a
    nota melhorar. Assim o tronco se divide onde precisa, não só em fatias de ângulo."""
    pai = {b: a for a, b in arestas}
    hubs = list(pai)

    def arestas_de(pai):
        return [(p, h) for h, p in pai.items()]

    def sub(h, pai):
        out = {h}
        mudou = True
        while mudou:
            mudou = False
            for k, p in pai.items():
                if p in out and k not in out:
                    out.add(k)
                    mudou = True
        return out
    atual = chave_arvore(arestas_de(pai), pos, circs_hub, circs, bocas_proprias, nsaidas)
    melhorou = True
    while melhorou:
        melhorou = False
        for h in hubs:
            proibidos = sub(h, pai)
            for novo in ["QD"] + hubs:
                if novo in proibidos or novo == pai[h]:
                    continue
                teste = dict(pai)
                teste[h] = novo
                k = chave_arvore(arestas_de(teste), pos, circs_hub, circs, bocas_proprias, nsaidas)
                if k < atual:
                    pai, atual, melhorou = teste, k, True
                    break
    # ordem: do QD para fora (o desenho e o planejamento seguem do tronco para as pontas)
    ordem, feitos = [], {"QD"}
    while len(ordem) < len(pai):
        for h, p in pai.items():
            if p in feitos and h not in feitos:
                ordem.append((p, h))
                feitos.add(h)
    return ordem, atual


# ------------------------------------------------------------------------------ montagem
def ler(doc):
    pts = []
    for e in doc.modelspace().query("INSERT"):
        if e.has_xdata(APP):
            info = json.loads(e.get_xdata(APP)[0][1])
            info["e"] = e
            info["p"] = (e.dxf.insert.x, e.dxf.insert.y)
            pts.append(info)
    return pts


def arvore_do_qd(qd_p, hubs_p):
    """Tronco: árvore mais curta (Prim) começando no QD, por cima das luminárias-hub."""
    feitos = {"QD": qd_p}
    resto = dict(hubs_p)
    arestas = []
    while resto:
        pai, filho, _ = min(((a, b, math.dist(feitos[a], resto[b])) for a in feitos for b in resto),
                            key=lambda t: t[2])
        arestas.append((pai, filho))
        feitos[filho] = resto.pop(filho)
    return arestas


def fios_ponto(pt, volt):
    """Condutores do ramal até o ponto (CLAUDE.md, three-way): devolve [(nº, ticks, letra)]."""
    t = pt["tipo"]
    if t in ("tug", "tue"):
        return [(pt["circ"], ["F", "F", "T"] if volt[pt["circ"]] == 220 else ["F", "N", "T"], None)]
    if t == "int":
        letra = pt.get("letra")
        if pt.get("secoes", 1) > 1 or (letra and "," in letra):
            # interruptor do jardim: o eletroduto do jardim SAI DELE (Arthur, 12/12/2026), então
            # o ramal até ele leva também o neutro e o terra do circuito do jardim
            extra = (["N"], ["T"]) if pt.get("comanda") else ([], [])
            return [(pt["circ_cmd"], ["F"] + extra[0] + ["R"] * len(letra.split(",")) + extra[1], letra)]
        if pt.get("paralelo"):
            return [(pt["circ_cmd"], ["R", "R", "R"] if pt.get("s2") else ["F", "R", "R"], letra)]
        return [(pt["circ_cmd"], ["F", "R"], letra)]
    if t == "int+tug":
        return [(pt["circ_cmd"], ["R", "R", "R"], pt.get("letra")),
                (pt["circ"], ["F", "N", "T"], None)]
    if t == "luz":
        return [(pt["circ"], ["N", "R", "T"], pt.get("letra"))]
    return []


def caminhos_do_qd(hubs, trechos, azuis, amarelos, jardim, no_jardim, sw_jardim, entrada_jardim, volt):
    """Quanto fio há do QD até cada ponto: {circuito: [(metros fixos, vezes o pé-direito, ponto)]}, para a
    queda de tensão. O QD sobe (pé-direito - 1,50) e cada ponto desce (pé-direito - altura dele)."""
    comp = {t["trecho"]: sum(math.dist(u, v) for u, v in zip(t["cv"], t["cv"][1:])) / 100 for t in azuis}
    chega = {(b, c): (a, rot) for a, b, rot, cs in trechos for c in cs}
    nome_hub = {id(b): n for n, b in hubs.items()}
    y_de = {id(y["b2"]): y for y in amarelos}

    def tronco(n, c):
        m = 0.0
        while n != "QD":
            n, rot = chega[(n, c)]
            m += comp[rot]
        return m - queda.H_QD, 1

    def ate(y, c, tipo, bloco):
        """Até o ponto que o ramal y alimenta."""
        L = sum(math.dist(u, v) for u, v in zip(y["cv"], y["cv"][1:])) / 100
        h = queda.altura(bloco, tipo)
        if id(y["b0"]) in nome_hub:
            a, v = tronco(nome_hub[id(y["b0"])], c)
        else:                                        # sai de outra tomada ou da 2ª luminária
            pai = y_de[id(y["b0"])]
            tp = pai["pt"]["tipo_orig"]
            a, v = ate(pai, c, tp, pai["b2"]["nome"])
            hp = queda.altura(pai["b2"]["nome"], tp)
            if hp is not None:                       # de tomada a tomada, por dentro da parede
                return a + L + abs(h - hp), v
        return (a + L, v) if h is None else (a + L - h, v + 1)

    out = {}
    for n, b in hubs.items():
        for c in {c for (m, c) in chega if m == n}:
            out.setdefault(c, []).append((*tronco(n, c), f"a luz ({n})"))
    for y in amarelos:
        for q in [y["pt"]] + y["pt"].get("colados", []):
            tipo = q["tipo_orig"]
            for c, _, _ in fios_ponto(dict(q, tipo=tipo), volt):
                nome = {"luz": "a luz", "int": "o interruptor", "tue": "o equipamento"}.get(tipo, "a tomada")
                out.setdefault(c, []).append((*ate(y, c, tipo, q["b"]["nome"]), f"{nome} ({q['comodo']})"))
    if jardim:
        c = jardim[0]["circ"]
        ysw = next((y for y in amarelos if sw_jardim and any(
            q.get("b") is sw_jardim["b"] for q in [y["pt"]] + y["pt"].get("colados", []))), None)
        if ysw:                                      # desce até o interruptor e dele até o chão
            a, v = ate(ysw, c, "int", sw_jardim["b"]["nome"])
            a += queda.altura(sw_jardim["b"]["nome"], "int")
        else:
            a, v = tronco(entrada_jardim, c)
            v += 1
        for j, p in enumerate(jardim):
            sobe = queda.H_ARANDELA if p["b"]["nome"] == JARDIM_SUB["arandela"] else 0
            out.setdefault(c, []).append((a + no_jardim[j] + sobe, v, f"o ponto do jardim ({p['letra']})"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--janela", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--layer-paredes", action="append")
    ap.add_argument("--ligar", action="append", default=[], metavar='"CÔMODO A>CÔMODO B@PORTA"',
                    help="trecho do tronco escolhido pelo projetista; @CÔMODO = passando pela porta "
                         "entre o cômodo A e esse cômodo")
    ap.add_argument("--bocas", action="append", default=[], metavar='"CÔMODO=7"',
                    help="usa menos que as 8 bocas nessa caixa (uma tomada sai da vizinha): traçado mais solto")
    ap.add_argument("--pe-direito", type=float, metavar="METROS",
                    help="altura do piso ao teto, para a queda de tensão (quem informa é o projetista)")
    a = ap.parse_args()
    pe_direito = a.pe_direito
    base = a.dxf[:-len("_circuitos.dxf")] if a.dxf.endswith("_circuitos.dxf") else os.path.splitext(a.dxf)[0]
    circs = {c["n"]: c for c in json.load(open(base + "_circuitos.json", encoding="utf-8"))}
    volt = {n: c["V"] for n, c in circs.items()}

    _, extra = ip.montar(a.dxf, a.janela, a.layer_paredes)
    _, paredes, _, _, _, comodos_ip, m = extra[:7]
    if abs(m - 100) > 1e-6:
        raise SystemExit("Desenho precisa estar em cm (como o AVA3).")
    comodos = [(c["nome_final"], c["geo_final"]) for c in comodos_ip
               if c.get("geo_final") is not None and c.get("nome_final")]

    doc = ezdxf.readfile(a.dxf)
    linhas = [dict(n=n, s=c["fio"], v=c["V"]) for n, c in circs.items()]
    f = FiacaoPlanta(doc, linhas, comodos, paredes)
    f.max_bocas = {r.split("=")[0].strip(): min(8, int(r.split("=")[1])) for r in a.bocas}
    f.ler_obstaculos()
    PORTAS_PLANTA[:] = f.portas_pts
    b_por_handle = {b["e"].dxf.handle: b for b in f.blocos}
    pts = ler(doc)
    for p in pts:
        p["b"] = b_por_handle.get(p["e"].dxf.handle)
    qd = next(p["b"] for p in pts if p["tipo"] == "qd")

    # luminária-hub de cada cômodo (a 1ª); a 2ª luminária vira ponto do cômodo
    hubs, pontos = {}, {}
    zona_pt = {p["comodo"]: p["zona"] for p in pts if p.get("zona")}
    if zona_pt:
        f.polir = True
        from pontos_na_planta import entradas_do_comodo
        for c_ in comodos_ip:
            if c_.get("geo_final") is None:
                continue
            for vao, _, viz, _ in entradas_do_comodo(c_["geo_final"], c_["nome_final"], comodos_ip,
                                                     extra[3], ip.USADOS, m):
                if viz:
                    q_ = vao.interpolate(0.5, normalized=True)
                    f.vaos[frozenset((c_["nome_final"], viz))] = (q_.x, q_.y)
    # cômodo com 2 luzes ou mais: o tronco chega na mais perto do QD
    pts.sort(key=lambda p: round(math.dist(p["p"], qd["ins"]), 1) if p["tipo"] == "luz" else 0)
    jardim = [p for p in pts if p["tipo"] == "jardim"]
    for p in pts:
        if p["tipo"] == "luz":
            nome = p["comodo"]
            if nome not in hubs:
                hubs[nome] = p["b"]
                p["hub"] = True
    # interruptores paralelos: o 1º do comando recebe a fase (S1), o 2º é S2 (CLAUDE.md)
    vistos = set()
    for p in pts:
        if p["tipo"] in ("int", "int+tug") and p.get("paralelo"):
            k = p.get("letra")
            p["s2"] = k in vistos
            vistos.add(k)
    for p in pts:
        if p["tipo"] in ("jardim", "qd") or p.get("hub") or p.get("b") is None:
            continue
        nome = p["comodo"]
        if nome not in hubs:
            nome = min(hubs, key=lambda n: math.dist(hubs[n]["ins"], p["p"]))
        tipo = {"luz": "L", "int": "S"}.get(p["tipo"], "T")
        # MESMO PONTO DA PAREDE (Arthur, 12/12/2026: tomada baixa com o interruptor em cima):
        # um eletroduto só até ali, com os circuitos dos dois
        # interruptores LADO A LADO na mesma porta (ex.: paralelo da luz + k,l,m do jardim,
        # até 20 cm) também: um eletroduto só até ali
        dono = next((q for q in pontos.get(nome, []) if math.dist(q["p"], p["p"]) < 5 or
                     (math.dist(q["p"], p["p"]) < 20 and q["tipo_orig"] in ("int", "int+tug")
                      and p["tipo"] in ("int", "int+tug"))), None)
        if dono is not None:
            dono.setdefault("colados", []).append(dict(p, tipo_orig=p["tipo"]))
            continue
        pontos.setdefault(nome, []).append(dict(p, tipo=tipo, tipo_orig=p["tipo"], c=p.get("circ"),
                                                comodo=nome))

    luz_circ = {n: next(p["circ"] for p in pts if p.get("hub") and p["comodo"] == n) for n in hubs}
    entrada_jardim = None
    if jardim:
        alvo = min(jardim, key=lambda p: min(math.dist(p["p"], hubs[n]["ins"]) for n in hubs))
        entrada_jardim = min(hubs, key=lambda n: math.dist(hubs[n]["ins"], alvo["p"]))

    def circs_comodo(n):
        s = {luz_circ[n]}
        for pt in pontos.get(n, []):
            for q in [pt] + pt.get("colados", []):
                for c, _, _ in fios_ponto(dict(q, tipo=q["tipo_orig"]), volt):
                    s.add(c)
        if jardim and n == entrada_jardim:
            s.add(jardim[0]["circ"])
        return s
    circs_hub = {n: circs_comodo(n) for n in hubs}
    n_saidas = int(os.environ.get("ROTAS_QD", 3))     # Arthur: 3 rotas resolvem a casa
    arvore = arvore_setores(qd, {n: b["ins"] for n, b in hubs.items()}, circs_hub, n_saidas, circs)
    pos = {"QD": qd["ins"], **{n: b["ins"] for n, b in hubs.items()}}
    def bocas_de(n):
        pts_ = pontos.get(n, [])
        n_t = sum(1 for q in pts_ if q["tipo"] == "T" and q["b"]["nome"] != "ADCE_TA_2PT")
        return len(pts_) - n_t // 2          # até metade das tomadas pode sair da vizinha
    bocas_proprias = {n: bocas_de(n) for n in hubs}
    melhor = None
    entradas = [entrada_jardim]
    # JARDIM ENTRA PELO CÔMODO DO INTERRUPTOR DELE (Arthur, 11/12/2026, foto do AVA3: sai pela
    # cozinha) — o cômodo com a porta para o jardim, onde fica o interruptor k,l,m
    sw_jardim = next((p for p in pts if p["tipo"] in ("int", "int+tug") and p.get("comanda")
                      and p["comodo"] in hubs and any(j["comodo"] == p["comanda"] for j in jardim)), None)
    if jardim and sw_jardim:
        entradas = [sw_jardim["comodo"]]
    elif jardim:
        entradas = sorted(hubs, key=lambda n: min(math.dist(hubs[n]["ins"], j["p"]) for j in jardim))[:3]
    if zona_pt:
        arvore = arvore_rotas(pos, zona_pt, f._portas(qd),
                              {n: [q["p"] for q in v] for n, v in pontos.items()},
                              f.vaos, f.linhas_parede,
                              [tuple(r.split("@")[0].split(">")) for r in a.ligar])
        for r in a.ligar:
            if "@" in r:
                (x_, y_), p_ = r.split("@")[0].split(">"), r.split("@")[1]
                f.passar_por[frozenset((x_, y_))] = f.vaos[frozenset((x_, p_))]
    else:
        arvore = arvore_zonas(pos)
    if os.environ.get("SO_ARVORE"):
        print(arvore)
        return
    for ent in entradas:
        ch = {n: set(v) for n, v in circs_hub.items()}
        if jardim:
            for n in ch:
                ch[n].discard(jardim[0]["circ"])
            ch[ent].add(jardim[0]["circ"])
        bp = dict(bocas_proprias)
        if jardim and not sw_jardim:
            bp[ent] += 1                 # a saída do tracejado do jardim também é uma boca
        nota = chave_arvore(arvore, pos, ch, circs, bp, n_saidas)
        if melhor is None or nota < melhor[1]:
            melhor = (arvore, nota, ent, ch)
    arvore, nota, entrada_jardim, circs_hub = melhor
    if os.environ.get("TESTE_ARVORE"):
        pai = {b: a for a, b in arvore}
        for par in os.environ["TESTE_ARVORE"].split(";"):
            a, b = par.split(">")
            pai[b] = a
        ar2 = [(p, h) for h, p in pai.items()]
        bp = dict(bocas_proprias)
        if jardim:
            bp[entrada_jardim] += 1
        print("  TESTE", ar2, chave_arvore(ar2, pos, circs_hub, circs, bp, n_saidas))
        for (a, b), cs in carga_trechos(ar2, circs_hub).items():
            print("   ", a, "->", b, cs)
    print("  pontos por bola:", bocas_proprias, "| jardim entra por:", entrada_jardim, "| estouro:", nota[1])
    print(f"  árvore do tronco: iluminação subindo bitola = {nota[2]}, outras = {nota[3]}, "
          f"eletroduto mais cheio = {nota[5]} circuitos, {nota[4] / 100:.1f} m")
    cds = condutos(arvore, circs_hub, circs, pos)
    conta = {}
    for a, b, cs in cds:
        conta[(a, b)] = conta.get((a, b), 0) + 1
    vistos_ = {}
    trechos = []
    for a, b, cs in cds:
        vistos_[(a, b)] = vistos_.get((a, b), 0) + 1
        rot = f"{a} -> {b}" + (f" ({vistos_[(a, b)]}/{conta[(a, b)]})" if conta[(a, b)] > 1 else "")
        trechos.append((a, b, rot, cs))
    pior = {}
    for _, _, cs in cds:
        for c in cs:
            pior[c] = max(pior.get(c, 0), len(cs))
    # bitola pelo FCA do traçado (CLAUDE.md, sequência de cálculo, passo 4): sobe a bitola
    # até passar; ANTES de desenhar, para os risquinhos já saírem com a bitola certa
    subiu, sem_bitola = {}, []
    for c, n in sorted(pior.items()):
        b = bitola_para(circs[c], fca_de(n))
        if b is None:
            sem_bitola.append(c)
        elif b != circs[c]["fio"]:
            subiu[c] = (circs[c]["fio"], b)
            circs[c]["fio"] = b
    f.sec = {n: c["fio"] for n, c in circs.items()}
    print("Tronco (do QD, de luminária em luminária):")
    for _, _, rot, cs in trechos:
        print(f"  {rot}: {cs}")
    azuis, amarelos, bocas, avisos = f.planejar_planta(qd, hubs, trechos, pontos)
    for av in avisos:
        print("  planejamento:", av)

    # circuitos que passam em cada trecho do tronco = os do cômodo filho e de tudo abaixo dele
    filhos = {}
    for pai, filho in arvore:
        filhos.setdefault(pai, []).append(filho)

    def abaixo(n):
        out = [n]
        for k in filhos.get(n, []):
            out += abaixo(k)
        return out

    # 1) desenha: AZUL (tronco) e AMARELO (ramais)
    no_trecho = {}
    for t in azuis:
        B = f.ligar(t["geo"], AZUL)
        cs = t["cs"]
        no_trecho[t["trecho"]] = cs
        t["B"] = B
        print(f"  tronco {t['trecho']:<30} {len(cs)} circuito(s): {cs}"
              + (f"  ! {t['viol']}: {'; '.join(t['motivos'][:3])}" if t["viol"] else ""))
    for y in amarelos:
        y["B"] = f.ligar(y["geo"], AMARELO)
        if y["viol"]:
            print(f"  ! ramal até {y['pt']['tipo_orig']} do circuito {y['pt'].get('c')} "
                  f"({y['pt']['comodo']}): {'; '.join(y['motivos'][:3])}")

    # 2) JARDIM: amarelo tracejado (enterrado), da luminária de dentro de casa até o jardim e
    # de ponto em ponto (árvore mais curta); cada trecho leva os retornos de quem está depois
    tracejados, no_jardim = [], {}        # no_jardim: metros enterrados do interruptor até cada ponto
    if jardim:
        if "DASHED" not in doc.linetypes:
            doc.linetypes.add("DASHED", pattern=[15.0, 10.0, -5.0], description="Dashed __ __ __")
        hub_j = hubs[entrada_jardim]
        jp = {i: p for i, p in enumerate(jardim)}
        ini = min(jp, key=lambda i: math.dist(jp[i]["p"], hub_j["ins"]))
        feito = {ini}
        arestas_j = [("hub", ini)]
        def custo_j(ij):
            # trecho que atravessaria um texto do arquiteto (título "ÁREA VERDE", nome de
            # cômodo) conta 3 m a mais: a árvore liga o ponto por outro caminho
            a_, b_ = jp[ij[0]]["p"], jp[ij[1]]["p"]
            extra = 300 * sum(1 for r in f.reservas if fz.seg_no_ret(a_, b_, r))
            extra += 300 * portas_no_caminho(a_, b_)               # nem por cima de porta
            if area_j is not None and not area_j.contains(LineString([a_, b_])):
                extra += 300                                         # nem por cima da casa
            return math.dist(a_, b_) + extra
        area_j = next((g.buffer(25) for n, g in comodos
                       if g.buffer(5).contains(Point(jardim[0]["p"]))), None)
        while len(feito) < len(jp):
            i, j = min(((i, j) for i in feito for j in jp if j not in feito), key=custo_j)
            arestas_j.append((i, j))
            feito.add(j)
        filhos_j = {}
        for i, j in arestas_j:
            filhos_j.setdefault(i, []).append(j)

        def letras_abaixo(j):
            s = {jp[j].get("letra")}
            for k in filhos_j.get(j, []):
                s |= letras_abaixo(k)
            return s

        def borda(p, q):
            """ponta na borda do símbolo de jardim (raio do bloco), na direção do outro ponto"""
            e = p["e"]
            r = max(abs(e.dxf.xscale), 1) * {"ARANDELA_EXT": 15.63, "BALIZADOR_PISO": 6.72,
                                              "ESPETO_JARDIM": 9.4}.get(e.dxf.name, 8)
            d = math.dist(p["p"], q) or 1
            return ((p["p"][0] + (q[0] - p["p"][0]) / d * r, p["p"][1] + (q[1] - p["p"][1]) / d * r),
                    ((q[0] - p["p"][0]) / d, (q[1] - p["p"][1]) / d))
        def tracejado(e0, e3, nota_j):
            """desenha o eletroduto enterrado (spline tracejada) e guarda como obstáculo"""
            g = min((f.curva(e0, e3, fm) for fm in [(0.30, 0.30)] + f.FORMAS), key=nota_j)
            sp = fz.spline_exata(doc.modelspace(), g["B"], {"layer": fz.LAY, "color": AMARELO,
                                                            "linetype": "DASHED", "ltscale": 1.0})
            real = [(v.x, v.y) for v in sp.construction_tool().flattening(0.2, segments=32)]
            f.segs += list(zip(real, real[1:]))
            f.segs_curva[id(g["B"])] = list(zip(real, real[1:]))
            return g

        def por_cp(e0):
            """CP 70x70 de alvenaria no piso, na divisa casa/jardim (padrão do AVA3): encostada
            na face de fora da parede, na direção em que o eletroduto sai das costas do
            interruptor. Devolve a caixa (x0, y0, x1, y1), ou None se não couber."""
            if area_j is None or CP not in doc.blocks:
                return None
            esc_cp = ESC_CP_CM
            jd = next(g for n, g in comodos if g.buffer(5).contains(Point(jardim[0]["p"])))
            (px, py), (dx, dy) = e0
            lado = 0.70 * esc_cp
            # anda até a caixa caber toda no jardim; se encostar no batente/folha de uma porta,
            # escorrega ao longo da parede (o eletroduto continua entrando reto pela lateral)
            desliza = [v * s_ for v in (0, 1, 2, 3, 4, 5, 6, 7, 8) for s_ in ((1, -1) if v else (1,))]
            for v, k in ((v, k) for v in desliza for k in range(0, 121)):
                d = lado / 2 + k * 0.5
                c = (px + dx * d - dy * v, py + dy * d + dx * v)
                cx = (c[0] - lado / 2, c[1] - lado / 2, c[0] + lado / 2, c[1] + lado / 2)
                if not jd.buffer(0.3).contains(sbox(*cx)):
                    continue
                if any(sobrepoe(cx, b["ret"], 1) for b in f.blocos) or \
                        any(sobrepoe(cx, r, 0) for r in f.reservas) or \
                        any(LineString(pts_).distance(sbox(*cx)) < 1.0 for _, pts_ in f.portas_pts):
                    continue
                # o desenho do bloco não é centrado na inserção (x -0,339..0,361; y -0,365..0,335)
                e = doc.modelspace().add_blockref(
                    CP, (c[0] - 0.011 * esc_cp, c[1] + 0.015 * esc_cp),
                    dxfattribs={"layer": "PONTOS EXTERNOS", "xscale": esc_cp, "yscale": esc_cp,
                                "zscale": esc_cp})
                e.set_xdata(APP, [(1000, json.dumps({"tipo": "cp", "comodo": jardim[0]["comodo"]},
                                                    ensure_ascii=False))])
                info = dict(info_bloco(doc, e), ret=cx, e=e)
                f.blocos.append(info)
                f.obst.append(cx)
                return cx
            return None

        cp, ate_cp = None, 0.0
        def metros(g):
            return sum(math.dist(u, v) for u, v in zip(g["amostra"], g["amostra"][1:])) / 100
        for i, j in arestas_j:
            if i == "hub":
                ps = f._portas(hub_j)
                usados = [c["geo"]["amostra"][k] for c in azuis + amarelos for k in (0, -1)]
                livres = [pd for pd in ps if min(math.dist(pd[0], u) for u in usados) > 0.5] or ps
                # SAI DO INTERRUPTOR k,l,m (Arthur, 12/12/2026, foto do AVA3): a luminária
                # manda o circuito do jardim até o interruptor (ramal amarelo) e o eletroduto do
                # jardim sai das costas dele, atravessa a parede e segue enterrado (tracejado)
                b_sw = sw_jardim["b"] if sw_jardim else None
                if b_sw is not None:
                    pp, dd = f._portas(b_sw)[0]
                    from conectar_eletrodutos import geom_bloco
                    circ_, _ = geom_bloco(doc, b_sw["nome"])
                    r_sw = max(r_ for _, r_ in circ_) * abs(b_sw["e"].dxf.xscale)
                    e0 = ((pp[0] - dd[0] * 2 * r_sw, pp[1] - dd[1] * 2 * r_sw), (-dd[0], -dd[1]))
                else:
                    e0 = min(livres, key=lambda pd: math.dist(pd[0], jp[j]["p"]))
                cp = por_cp(e0) if b_sw is not None else None
                if cp:
                    # interruptor -> (atravessa a parede, reto) -> CP -> jardim. O trecho curto
                    # leva os mesmos circuitos do trecho seguinte: não repete o grupo
                    meio = ((cp[0] + cp[2]) / 2, (cp[1] + cp[3]) / 2)
                    r_cp = (cp[2] - cp[0]) / 2
                    lados = [((meio[0] + ux * r_cp, meio[1] + uy * r_cp), (ux, uy))
                             for ux, uy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                    ent = min(lados, key=lambda l_: math.dist(l_[0], e0[0]))
                    (ux, uy) = ent[1]                 # entra reto, na linha do interruptor
                    g = tracejado(e0, ((ent[0][0] if ux else e0[0][0], ent[0][1] if uy else e0[0][1]),
                                   ent[1]), lambda g: 0)
                    ate_cp = metros(g) + 2 * r_cp / 100
                    saidas = [l_ for l_ in lados if l_ is not ent]
                    e0 = min(saidas, key=lambda l_: math.dist(l_[0], jp[j]["p"]))
                e3 = borda(jp[j], e0[0])
            else:
                e0 = borda(jp[i], jp[j]["p"])
                e3 = borda(jp[j], jp[i]["p"])
            def nota_j(g):
                cv = g["amostra"]
                n = 0
                for _, r in f.moveis:
                    if d_poli_ret(cv, r) < 1.5:
                        n += 8
                for b in f.blocos:
                    if d_poli_ret(cv[2:-2], b["ret"]) < 1.0:
                        n += 8
                for sg in f.segs_curva.values():
                    if sg and d_poli(cv, [sg[0][0]] + [q for _, q in sg]) < 1.0:
                        n += 8
                if any(d_poli(cv, pts) < 1.0 for _, pts in f.portas_pts):
                    n += 8
                return n
            g = tracejado(e0, e3, nota_j)
            lets = sorted(x for x in letras_abaixo(j) if x)
            tracejados.append((g["B"], jardim[0]["circ"], lets))
            no_jardim[j] = (ate_cp if i == "hub" else no_jardim[i]) + metros(g)

    folgas = etiquetas_interruptores(f, pts, comodos)
    longe = {k: round(v) for k, v in folgas.items() if v > LONGE_CM}
    print(f"  etiquetas de interruptor: a mais longe a {max(folgas.values(), default=0):.0f} cm do símbolo"
          + (f" | longe: {longe}" if longe else ""))

    def cl(c, ticks=None, letra=None):
        bit = f"#{circs[c]['fio']:g}".replace(".", ",")
        return (str(c), bit, ticks or (["F", "F", "T"] if volt[c] == 220 else ["F", "N", "T"]), letra)

    # 4) risquinhos: troncos (maiores) primeiro, depois ramais e jardim
    # troncos CURTOS primeiro: têm menos lugar para o grupo; o comprido acha outro ponto
    def comp_cv(t):
        return sum(math.dist(a, b) for a, b in zip(t["cv"], t["cv"][1:]))
    grupos = []
    # luz comandada do cômodo vizinho (jantar aceso na sala de estar): o retorno vai pelo tronco,
    # da caixa do cômodo do interruptor até a caixa do cômodo da luz
    chega = {(b, c): (a, rot) for a, b, rot, cs in trechos for c in cs}     # por onde o circuito chega
    def ate_qd(n, c):
        """Trechos do circuito c, do cômodo n até o QD."""
        out = []
        while (n, c) in chega:
            n, rot = chega[(n, c)]
            out.append(rot)
        return out
    volta = {}
    for p in pts:
        if p["tipo"] == "int" and p.get("comanda") in hubs and p["comodo"] in hubs:
            c1, c2 = (ate_qd(n, p["circ_cmd"]) for n in (p["comodo"], p["comanda"]))
            for rot in set(c1) ^ set(c2):
                volta.setdefault(rot, []).append((p["circ_cmd"], p["letra"]))
    def cl_t(t, c):
        ls = [l_ for c_, l_ in volta.get(t["trecho"], []) if c_ == c] if volta else []
        return cl(c, ["F", "N"] + ["R"] * len(ls) + ["T"], ",".join(ls)) if ls else cl(c)
    for t in sorted(azuis, key=lambda t: (comp_cv(t), -len(no_trecho[t["trecho"]]))):
        grupos.append((t["B"], [cl_t(t, c) for c in no_trecho[t["trecho"]]]))
    for y in amarelos:
        pt = y["pt"]
        cls = [cl(c, tk, lt) for c, tk, lt in fios_ponto(dict(pt, tipo=pt["tipo_orig"]), volt)]
        for q in pt.get("colados", []):          # o ponto colado vai no MESMO eletroduto
            for c, tk, lt in fios_ponto(dict(q, tipo=q["tipo_orig"]), volt):
                igual = next((i for i, k in enumerate(cls) if k[0] == str(c) and k[2] == tk), None)
                if igual is None:
                    cls.append(cl(c, tk, lt))
                elif tk == ["F", "R"] and lt != cls[igual][3]:
                    # dois interruptores simples do mesmo circuito: 1 fase e um retorno para cada
                    cls[igual] = cl(c, ["F", "R", "R"], f"{cls[igual][3]},{lt}")
        # 2ª luminária / tomada que alimenta outra: + circuitos que seguem dela
        def depois(p_):
            return [x for q in p_.get("filhos", []) for x in (q, *depois(q))]
        if pt["tipo_orig"] == "luz" and cls:
            # interruptor que sai desta luz ou das seguintes: a fase vem junto; no paralelo, se só um dos
            # dois está deste lado, os 2 viajantes também passam por aqui
            sws = [q for q in depois(pt) if q["tipo"] == "S"]
            s1 = any(not q.get("s2") for q in sws)
            sos = [q for q in sws if q.get("paralelo")]
            viaj = 2 if len(sos) == 1 else 0
            if sws:
                cls[0] = (*cls[0][:2], ["F"] * s1 + ["N"] + ["R"] * (1 + viaj) + ["T"], cls[0][3])
        ja = {k[0] for k in cls}
        cls += [cl(c) for c in sorted({q.get("c") for q in depois(pt)
                                       if q["tipo"] == "T" and q.get("c")} - {int(x) for x in ja})]
        # tomada que alimenta a vizinha: também os fios PRÓPRIOS da vizinha (ex.: retornos do
        # interruptor da tomada com interruptor)
        for q in depois(pt):
            if q["tipo"] != "T":
                continue
            for qq in [q] + q.get("colados", []):
                for c, tk, lt in fios_ponto(dict(qq, tipo=qq["tipo_orig"]), volt):
                    if not any(k[0] == str(c) and k[2] == tk for k in cls):
                        cls.append(cl(c, tk, lt))
        # ligação CURTA (até 45 cm) entre duas caixas vizinhas da mesma parede: leva os mesmos
        # circuitos do grupo do eletroduto que chega na vizinha — não repete o grupo
        if pt.get("pai_t") and sum(math.dist(a, b) for a, b in zip(y["cv"], y["cv"][1:])) < 45:
            continue
        if cls:
            grupos.append((y["B"], cls))
    for B, c, lets in tracejados:
        f.do_jardim.add(id(B))
        grupos.append((B, [cl(c, ["N"] + ["R"] * len(lets) + ["T"], ",".join(lets))]))

    # GRUPOS GRANDES (4 circuitos) e os de eletroduto CURTO (< 90 cm) têm poucos lugares:
    # escolhem antes. Nomes e etiquetas, que podem andar, saem da frente e se ajustam
    # depois (mover_rotulos)
    def comp_b(B):
        return sum(math.dist(a, b) for a, b in f.segs_curva.get(id(B), []))
    primeiros = sorted((g for g in grupos if len(g[1]) >= MAX_CIRC), key=lambda g: -len(g[1])) + \
        sorted((g for g in grupos if len(g[1]) < MAX_CIRC and 0 < comp_b(g[0]) < 90), key=lambda g: comp_b(g[0]))
    grupos = [g for g in grupos if not any(g is h for h in primeiros)]
    fora = [r for _, r in f.moveis if r in f.obst]
    for r in fora:
        f.obst.remove(r)
    txt_antes, f.textos = f.textos, []
    n_o = len(f.obst)
    f.lider_evita = lambda: []
    sem_g = f.encaixar_grupos(primeiros)
    novos = f.obst[n_o:]
    f.obst += fora
    f.textos = txt_antes + f.textos
    mover_rotulos(f, comodos, novos)

    # 3) bocas
    print("  bocas por bola (limite 8): " + ", ".join(
        f"{f.comodo_de(f._centro(b))}={bocas[id(b)]}" for b in f.blocos if id(b) in bocas))
    estouro = sum(1 for n in bocas.values() if n > 8)

    # 4) risquinhos: o resto (troncos menores, ramais, jardim), na melhor ordem
    f.lider_evita = lambda: [r for _, r in f.moveis]
    if f.encaixar_grupos(grupos, so_ensaio=True):
        f.lider_evita = lambda: [r for e, r in f.moveis if e.dxf.layer != "TEXTO"]
        # algum grupo não coube: os NOMES dos cômodos saem da frente, os grupos escolhem o lugar
        # e só depois os nomes se ajustam (as etiquetas dos pontos ficam onde estão)
        fora = [r for e, r in f.moveis if r in f.obst and e.dxf.layer == "TEXTO"]
        for r in fora:
            f.obst.remove(r)
        caixas_m = [tuple(r) for r in fora]
        guardados = [t for t in f.textos if tuple(t[0]) in caixas_m]
        f.textos = [t for t in f.textos if tuple(t[0]) not in caixas_m]
        if f.encaixar_grupos(grupos, so_ensaio=True):
            # ainda não: as etiquetas dos pontos também saem (voltam para perto do dono depois)
            f.lider_evita = lambda: []
            mais = [r for _, r in f.moveis if r in f.obst]
            for r in mais:
                f.obst.remove(r)
            cm = [tuple(r) for r in mais]
            guardados += [t for t in f.textos if tuple(t[0]) in cm]
            f.textos = [t for t in f.textos if tuple(t[0]) not in cm]
            fora += mais
        n_o = len(f.obst)
        sem = sem_g + f.encaixar_grupos(grupos)
        novos = f.obst[n_o:]
        f.obst += fora
        f.textos = guardados + f.textos
        mover_rotulos(f, comodos, novos)
    else:
        sem = sem_g + f.encaixar_grupos(grupos)

    textos_fora_dos_moveis(f, pts, comodos)

    # 5) FCA pelo traçado e bitola do eletroduto (caderno do Arthur)
    L = ["ELETRODUTOS — FCA pelo traçado e bitola do eletroduto (taxa de 40 %)", "",
         "Trecho do tronco | circuitos | FCA pela Tab. 42 | área dos cabos (mm²) | eletroduto"]
    for t in azuis:
        cs = no_trecho[t["trecho"]]
        n = len(cs)
        area = sum(len(cl_t(t, c)[2]) * AREA_CABO[circs[c]["fio"]] for c in cs)
        el = next((nm for nm, ar in ELETRODUTO if area <= ar), "maior que 2\"")
        L.append(f"  {t['trecho']:<32} {n:>2}   {fca_de(n):.2f}   {area:7.2f}   {el}")
    L += ["", f"Regra: no máximo {MAX_CIRC} circuitos por eletroduto; chuveiro em eletroduto próprio (até "
          f"{MAX_CHUVEIRO}).", "O quadro usa o FCA do pior caso que a regra permite."]
    L += ["", "Circuito | FCA do quadro | trecho mais cheio | FCA usado | conferência"]
    recalc = len(sem_bitola)
    for c in sorted(circs):
        cc = circs[c]
        n = pior.get(c, 1)
        fca_t = min(cc["fca"], fca_de(n))
        ic = I0[cc["fio"]] * fca_t * FCT
        ip_ = cc["W"] / cc["V"]
        ok = ip_ < cc["Id"] < ic
        obs = "OK" if ok else "NÃO PASSA (bitola fora da tabela — decidir com o Arthur)"
        if c in subiu:
            obs += f" — bitola subiu de {subiu[c][0]:g} para {subiu[c][1]:g} mm²"
        L.append(f"  {c:>2}  {cc['fca']:.2f}  {n:>2} circ.  {fca_t:.2f}  I_C = {I0[cc['fio']]:g} x {fca_t:.2f}"
                 f" x 0,94 = {ic:.2f} A -> {ip_:.2f} < {cc['Id']} < {ic:.2f}  {obs}")
    if subiu:
        L += ["", "ATENÇÃO: bitolas mudaram pelo traçado — o quadro de cargas e o memorial têm de ser "
              "refeitos com estes valores (a tabela tem de bater com o memorial)."]
    cam = caminhos_do_qd(hubs, trechos, azuis, amarelos, jardim, no_jardim, sw_jardim, entrada_jardim, volt)
    Q = queda.texto(circs, queda.analisar(circs, cam, pe_direito), pe_direito)
    open(base + "_queda.txt", "w", encoding="utf-8").write("\n".join(Q) + "\n")
    print(Q[-1])
    json.dump(list(circs.values()), open(base + "_circuitos_tracado.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    open(base + "_eletrodutos.txt", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))

    destino = base + "_eletrodutos.dxf"
    if "ELETRODUTOS" not in doc.layers:     # planta de fora não traz a layer do AVA3
        doc.layers.add("ELETRODUTOS", color=51)
    doc.saveas(destino)
    import verificar_cruzamentos
    n_prob = verificar_cruzamentos.verificar(ezdxf.readfile(destino))
    print(f"\nResumo: {len(azuis)} trechos azuis, {len(amarelos)} ramais amarelos, "
          f"{len(tracejados)} tracejados no jardim | grupos sem lugar: {sem} | bolas acima de 8 "
          f"bocas: {estouro} | bitolas que subiram: {len(subiu)} | sem bitola na tabela: {recalc} | "
          f"grupos sobre parede: {len(f.na_parede)} | etiquetas longe: {len(longe)} | cruzamentos: {n_prob}")
    try:
        from pontos_na_planta import _png_cad
        x0, y0, x1, y1 = f.casa
        _png_cad(destino, base + "_eletrodutos.png", (x0 - 20, y0 - 20, x1 + 20, y1 + 20), m)
    except Exception as ex:
        print("  (figura não gerada:", ex, ")")
    print(f"Salvo: {destino}, _eletrodutos.png e _eletrodutos.txt")


if __name__ == "__main__":
    main()
