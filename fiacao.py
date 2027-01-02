"""Fiação da casa no padrão REAL do AVA3 (estudado na cópia via ObjectDBX, no Windows).

Padrão copiado do AVA3 (windows_original/inspecionar_ava3_fiacao.py):
- eletrodutos = splines na layer ELETRODUTOS; principal do QD ao centro de cada cômodo
  em AZUL (cor 143); ramais da luminária-hub até tomadas/interruptores em AMARELO (cor 52);
- risquinhos (cor 52): linha-base horizontal ao lado do eletroduto, ligada a ele por um
  traço; Fase = traço inteiro (±6); Neutro = traço inteiro com bandeira de 2,9 à esquerda no
  topo; Terra = meio-traço com barra "T" de ±2,4; Retorno = meio-traço; passo 5 entre fios,
  8,7 entre circuitos;
- nº do circuito acima (h 5,75) e bitola abaixo (h 3,0), cor 152; letra do comando ao lado
  do retorno;
- luminária: nº e letra na metade de cima do círculo, potência na metade de baixo;
- tomada: nº (h 9,6) encostado do lado de fora do triângulo, potência miúda embaixo.
Todo texto/grupo é posicionado testando candidatos e só aceito sem sobreposição.

Versão DXF: mesma lógica da versão Windows; as caixas dos textos já são as REAIS (medidas
com a fonte) desde o planejamento, e a spline é gravada com os pontos de ajuste e os pontos
de controle que o AutoCAD calcularia (a curva no DXF é a planejada).
"""
import math

import numpy as np
from itertools import combinations


import casa
import projeto_eletrico as pe
from casa_layout import (COMODOS, PAREDE, PAREDES_H, PAREDES_V, PORTAS, Draw, caixa_texto, cm, largura_romans,
                         largura_texto, mover_texto, ponto_texto, _ACENTO, _DESCE)
from conectar_eletrodutos import caixa_bloco, info_bloco, portas

AZUL, AMARELO, AZUL_TXT = 143, 52, 152
LAY, LAYT = "ELETRODUTOS", "TEXTO ELETRICO"
H_TICK, PASSO, GAP, BANDEIRA, BARRA_T = 6.0, 5.0, 8.7, 2.9, 2.4
H_NUM, H_BIT, H_LET = 5.75, 3.0, 5.4
INI, FIM = 4.0, 4.0
MARGEM = 1.5
ESTILO_TXT = "ROMANS"   # estilo dos textos da fiação
DEBUG = bool(__import__("os").environ.get("DEBUG_FIACAO"))

# nome do cômodo: de preferência a 8 cm da face da parede (o polígono é o eixo)
FOLGA_NOME_PAREDE = PAREDE / 2 + 8
# nome do cômodo: de preferência a 25 cm das tomadas e interruptores (espaço para o rótulo deles)
FOLGA_NOME_PONTO = 25
HUBS = casa.HUBS   # luminária central de cada cômodo (m) — campo "luz_central" do JSON
# troncos azuis encadeados (o "ônibus" deixa os circuitos de cada cômodo e segue com os demais)
# — campo "cadeias_tronco" do JSON. Na casa de teste a cozinha vem pela sala: o caminho
# Área de Serviço -> Cozinha só existia passando sobre a porta entre os dois cômodos.
CADEIAS = casa.CADEIAS
# nota do alimentador (o projeto_eletrico.py troca pelo valor calculado do disjuntor geral)
NOTA_ALIMENTADOR = "ALIMENTADOR DO QD: 3#25(16) mm² (2F+N+T) - VEM DO MEDIDOR (POSIÇÃO A DEFINIR)"


# ------------------------------------------------------------------ geometria
def dentro(pt, poly):
    x, y = pt
    ok = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ok = not ok
    return ok


def comodo_de(p_cm):
    xm, ym = (p_cm[0] - cm(0, 0)[0]) / 100, (p_cm[1] - cm(0, 0)[1]) / 100
    for nome, poly, _ in COMODOS:
        if dentro((xm, ym), poly):
            return nome
    return None


def sobrepoe(a, b, m=MARGEM):
    return not (a[2] + m <= b[0] or b[2] + m <= a[0] or a[3] + m <= b[1] or b[3] + m <= a[1])


def dentro_ret(p, r):
    """Ponto p dentro do retângulo r (x0, y0, x1, y1)?"""
    return r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]


def seg_no_ret(p, q, r):
    """Segmento p-q cruza o retângulo r? (Liang-Barsky)"""
    t0, t1 = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for pp, qq in ((-dx, p[0] - r[0]), (dx, r[2] - p[0]), (-dy, p[1] - r[1]), (dy, r[3] - p[1])):
        if pp == 0:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def tbox(s, x, y, h, align):
    """Caixa REAL do texto (mesma regra de casa_layout.caixa_texto), antes de escrevê-lo."""
    wd = largura_texto(s, h, ESTILO_TXT, _DOC[0])
    if ESTILO_TXT.upper() == "ROMANS":
        # mesma medida do conferidor (largura REAL da ROMANS no AutoCAD do Arthur)
        wd = max(wd, largura_romans(s, h, ESTILO_TXT, _DOC[0]))
    x1 = {"ml": x, "mc": x - wd / 2, "mr": x - wd}[align]
    base = y - h / 2
    return (x1, base - (0.29 * h if any(c in _DESCE for c in s) else 0.0),
            x1 + wd, base + h * (1.25 if any(c in _ACENTO for c in s) else 1.0))


_DOC = [None]


def pontos_todos(pontos):
    return [pt for lst in pontos.values() for pt in lst]


def _d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _cruza(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)


def d_seg_seg(a, b, c, d):
    if _cruza(a, b, c, d):
        return 0.0
    return min(_d_pt_seg(a, c, d), _d_pt_seg(b, c, d), _d_pt_seg(c, a, b), _d_pt_seg(d, a, b))


def _cx(P):
    return (min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P))


def _gap(a, b):
    """distância entre duas caixas (0 se se tocam) — limite inferior da distância real"""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


PRE = 12.0   # acima disso (maior folga usada = 10 cm) não precisa da distância exata


def _carregar_c():
    """Compila o rapido.c uma vez (pasta temporária) e devolve a biblioteca, ou None."""
    import ctypes
    import hashlib
    import os
    import shutil
    import subprocess
    import tempfile
    try:
        fonte = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rapido.c")
        gcc = shutil.which("gcc")
        if not gcc or os.environ.get("SEM_C"):
            return None
        marca = hashlib.sha1(open(fonte, "rb").read()).hexdigest()[:12]
        pasta = tempfile.mkdtemp()
        lib = os.path.join(pasta, f"rapido_{marca}.so")
        subprocess.run([gcc, "-O3", "-shared", "-fPIC", "-o", lib, fonte, "-lm"], check=True,
                       capture_output=True)
        c = ctypes.CDLL(lib)
        dp = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        c.d_poli.argtypes = [dp, ctypes.c_int, dp, ctypes.c_int, dp, ctypes.c_int]
        c.d_poli.restype = ctypes.c_double
        c.algum_no_ret.argtypes = [dp, ctypes.c_int, dp]
        c.algum_perto.argtypes = [dp, ctypes.c_int, dp, ctypes.c_double]
        return c
    except Exception:
        return None


_C = _carregar_c()
_ARR = {}


def _arr_segs(segs):
    """Lista de segmentos -> matriz (n,4), guardada enquanto a lista não cresce."""
    k = id(segs)
    v = _ARR.get(k)
    if v is None or v[0] is not segs or v[1] != len(segs):
        v = (segs, len(segs), np.array([(p[0], p[1], q[0], q[1]) for p, q in segs], dtype=np.float64)
             .reshape(-1, 4))
        _ARR[k] = v
    return v[2]


def algum_no_ret(segs, r):
    """Algum segmento da lista passa pelo retângulo r?"""
    if _C is None:
        return any(seg_no_ret(p, q, r) for p, q in segs)
    a = _arr_segs(segs)
    return bool(_C.algum_no_ret(a, len(a), np.array(r, dtype=np.float64)))


def algum_perto(segs, a, b, lim):
    """Algum segmento da lista está a menos de lim do segmento a-b?"""
    if _C is None:
        return any(d_seg_seg(a, b, p, q) < lim for p, q in segs)
    m = _arr_segs(segs)
    return bool(_C.algum_perto(m, len(m), np.array([a[0], a[1], b[0], b[1]], dtype=np.float64), lim))


def _segs_np(P):
    a = np.asarray(P, dtype=float)[:, :2]
    return a[:-1], a[1:]


def _d_segs(a, b, c, d):
    """Menor distância entre os segmentos a-b (n) e c-d (m), 0 se algum par se cruza. Mesma conta
    do d_seg_seg, em numpy: todos os pares de uma vez (~20x mais rápido)."""
    ab, cd = b - a, d - c                                   # (n,2) (m,2)

    def lado(p, v, q):                                       # produto vetorial v x (q - p)
        return v[..., 0] * (q[..., 1] - p[..., 1]) - v[..., 1] * (q[..., 0] - p[..., 0])
    A, B, AB = a[:, None], b[:, None], ab[:, None]
    C, D, CD = c[None], d[None], cd[None]
    if ((lado(A, AB, C) * lado(A, AB, D) < 0) & (lado(C, CD, A) * lado(C, CD, B) < 0)).any():
        return 0.0

    def pt_seg(p, o, v):
        L2 = (v * v).sum(-1)
        t = np.clip(((p - o) * v).sum(-1) / np.where(L2 == 0, 1.0, L2), 0.0, 1.0)
        w = p - (o + t[..., None] * v)
        return (w * w).sum(-1).min()
    return math.sqrt(min(pt_seg(A, C, CD), pt_seg(B, C, CD), pt_seg(C, A, AB), pt_seg(D, A, AB)))


def spline_exata(ms, B, atributos):
    """A curva de Bézier B(t) gravada pelos 4 pontos de controle dela: sai igual em qualquer CAD. (Com pontos
    de ajuste, o CAD refazia a curva e ela saía até 28 cm do lugar conferido.)"""
    p0, b1, b2, p3 = B(0), B(1 / 3), B(2 / 3), B(1)
    p1 = [(-5 * a + 18 * b - 9 * c + 2 * d) / 6 for a, b, c, d in zip(p0, b1, b2, p3)]
    p2 = [(2 * a - 9 * b + 18 * c - 5 * d) / 6 for a, b, c, d in zip(p0, b1, b2, p3)]
    return ms.add_open_spline([(p[0], p[1], 0.0) for p in (p0, p1, p2, p3)], degree=3, dxfattribs=atributos)


def d_poli(P, Q, fora_de=()):
    """Menor distância entre duas polilinhas, ignorando trechos dentro das zonas (centro, raio)."""
    g = _gap(_cx(P), _cx(Q))
    if g > PRE:
        return g
    if _C is not None:
        A, B_ = np.array([(p[0], p[1]) for p in P], dtype=np.float64), np.array([(p[0], p[1]) for p in Q], dtype=np.float64)
        z = np.array([(c_[0], c_[1], r_) for c_, r_ in fora_de] or [(0, 0, 0)], dtype=np.float64)
        v = _C.d_poli(A, len(A), B_, len(B_), z, len(fora_de))
        if v >= 0:
            return v
    a, b = _segs_np(P)
    c, d = _segs_np(Q)
    for (cx_, cy_), r in fora_de:
        k = (np.hypot(a[:, 0] - cx_, a[:, 1] - cy_) > r) & (np.hypot(b[:, 0] - cx_, b[:, 1] - cy_) > r)
        a, b = a[k], b[k]
        k = np.hypot(c[:, 0] - cx_, c[:, 1] - cy_) > r
        k &= np.hypot(d[:, 0] - cx_, d[:, 1] - cy_) > r
        c, d = c[k], d[k]
        if not len(a) or not len(c):
            return 1e9
    return _d_segs(a, b, c, d)


def d_poli_ret(P, r):
    g = _gap(_cx(P), r)
    if g > PRE:
        return g
    if any(seg_no_ret(a, b, r) for a, b in zip(P, P[1:])):
        return 0.0
    cantos = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]), (r[0], r[1])]
    if _C is not None:
        A, B_ = np.array([(p[0], p[1]) for p in P], dtype=np.float64), np.array(cantos, dtype=np.float64)
        return _C.d_poli(A, len(A), B_, 5, np.zeros((1, 3)), 0)
    return _d_segs(*_segs_np(P), *_segs_np(cantos))


def _unit(v):
    L = math.hypot(*v)
    return (v[0] / L, v[1] / L, 0.0)


class Fiacao:
    def __init__(self, doc, linhas, banidos=None):
        self.doc = doc
        _DOC[0] = doc
        self.d = Draw(doc)
        self.ms = doc.modelspace()
        self.sec = {l["n"]: l["s"] for l in linhas}
        self.volt = {l["n"]: l["v"] for l in linhas}
        self.obst = []      # retângulos ocupados
        self.segs = []      # segmentos de curvas/portas
        self.segs_curva = {}  # id(curva) -> segmentos de TODO eletroduto (amarelo e azul)
        self.textos = []    # (retângulo, string) de tudo que escrevemos
        self._cache = {}    # curvas já amostradas (planejamento)
        self.desvio = 0.0   # maior desvio curva planejada x spline real
        self.segs_portas = []  # arco e folha das portas (eletroduto e risquinho não passam)
        # curvaturas de tronco descartadas numa tentativa anterior (o grupo de risquinhos
        # não coube): {trecho: {curvaturas}}
        self.banidos_ext = banidos or {}
        self.troncos_sem_grupo = []
        x0, y0 = cm(0, 0)
        x1, y1 = cm(casa.LARGURA, casa.ALTURA)
        h = PAREDE / 2 + 4
        self.casa = (x0 + h, y0 + h, x1 - h, y1 - h)

    # ---------------------------------------------------------- limpeza
    def apagar(self):
        alvo = [e for e in self.ms if e.dxf.layer in (LAY, "ELETRODUTO PISO") or
                (e.dxf.layer == LAYT and e.dxftype() == "TEXT")]
        for e in alvo:
            self.ms.delete_entity(e)
        print(f"  apagadas {len(alvo)} entidades (eletrodutos, risquinhos e rótulos antigos)")

    # ---------------------------------------------------------- obstáculos fixos
    def ler_obstaculos(self):
        self.blocos = []
        self.rot_comodo = []
        for e in self.ms:
            t = e.dxftype()
            if t == "INSERT" and e.dxf.layer in ("PONTOS ELÉTRICOS", "QUADROS_E_CAIXAS"):
                ret = caixa_bloco(self.doc, e)
                info = info_bloco(self.doc, e)
                info["ret"] = ret
                self.blocos.append(info)
                self.obst.append(ret)
            elif t == "TEXT" and e.dxf.layer == "TEXTO":
                a, b, c, d2 = caixa_texto(e)
                s = e.dxf.text
                if comodo_de(((a + c) / 2, (b + d2) / 2)) and (
                        s in {n for n, _, _ in COMODOS} or s.startswith("A = ")):
                    self.rot_comodo.append(dict(e=e, s=s, p=ponto_texto(e), h=e.dxf.height))
                else:
                    self.obst.append((a, b, c, d2))
        h = PAREDE / 2
        self.paredes = []   # faixas das paredes (o raminho do grupo não atravessa parede)
        for y, x1, x2 in PAREDES_H:
            (a, b), (c, _) = cm(x1, y), cm(x2, y)
            self.paredes.append((a - h, b - h, c + h, b + h))
        for x, y1, y2 in PAREDES_V:
            (a, b), (_, c) = cm(x, y1), cm(x, y2)
            self.paredes.append((a - h, b - h, a + h, c + h))
        self.obst.extend(self.paredes)
        for ori, k, c, larg, lado in PORTAS:  # folha + arco das portas
            r = larg * 100
            if ori == "H":
                hx, hy = cm(c - larg / 2, k)
                hy += lado * h
                a0, a1 = (0, 90) if lado > 0 else (270, 360)
                self.segs.append(((hx, hy), (hx, hy + lado * r)))
            else:
                hx, hy = cm(k, c - larg / 2)
                hx += lado * h
                a0, a1 = (0, 90) if lado > 0 else (90, 180)
                self.segs.append(((hx, hy), (hx + lado * r, hy)))
            pts = [(hx + r * math.cos(math.radians(a0 + (a1 - a0) * j / 24)),
                    hy + r * math.sin(math.radians(a0 + (a1 - a0) * j / 24))) for j in range(25)]
            self.segs += list(zip(pts, pts[1:]))
        self.segs_portas = list(self.segs)
        # cada porta como polilinha (folha + arco) com a sua caixa, para o pré-filtro
        self.portas_pts = []
        for a, b in self.segs_portas:
            if self.portas_pts and math.dist(self.portas_pts[-1][1][-1], a) < 1e-6:
                self.portas_pts[-1][1].append(b)
            else:
                self.portas_pts.append([None, [a, b]])
        self.portas_pts = [(_cx(pts), pts) for _, pts in self.portas_pts]

    def bloco_em(self, p, nomes=None, tol=1.0):
        for b in self.blocos:
            if math.dist(b["ins"], p) < tol and (nomes is None or b["nome"] in nomes):
                return b
        raise KeyError(f"bloco não encontrado em {p}")

    # ---------------------------------------------------------- texto e checagem
    def livre(self, ret, dentro_de=None, curvas=True):
        lim = dentro_de or self.casa
        if ret[0] < lim[0] or ret[1] < lim[1] or ret[2] > lim[2] or ret[3] > lim[3]:
            return False
        if any(sobrepoe(ret, o) for o in self.obst):
            return False
        if curvas:
            f = 1.5  # folga: eletroduto não encosta em texto nem em bloco de risquinhos
            rf = (ret[0] - f, ret[1] - f, ret[2] + f, ret[3] + f)
            if algum_no_ret(self.segs, rf):
                return False
        return True

    def escrever(self, s, x, y, h, align="mc", cor=AZUL_TXT):
        e = self.d.text(s, (x, y), h, LAYT, align=align, style=ESTILO_TXT)
        if cor:
            e.dxf.color = cor
        ret = tbox(s, x, y, h, align)
        self.textos.append((ret, s))
        self.obst.append(ret)
        return ret

    # ---------------------------------------------------------- eletrodutos
    @staticmethod
    def _centro(b):
        r = b["ret"]
        return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)

    def _portas(self, b):
        if "portas" not in b:
            b["portas"] = portas(self.doc, b)
        return b["portas"]

    # forma = (a, b): comprimento das tangentes de saída e de chegada / distância entre bocas
    FORMAS = [(0.35, 0.35), (0.25, 0.25), (0.45, 0.45), (0.5, 0.25), (0.25, 0.5),
              (0.18, 0.18), (0.6, 0.6), (0.65, 0.35), (0.35, 0.65), (0.12, 0.12),
              (0.8, 0.8), (0.8, 0.4), (0.4, 0.8),
              # só testadas quando nenhuma das anteriores ficou sem conflito
              (1.0, 1.0), (1.0, 0.5), (0.5, 1.0), (1.2, 0.6), (0.6, 1.2), (0.08, 0.08)]

    def curva(self, e0, e3, forma, n=40):
        """Eletroduto de uma boca até outra (Bézier cúbica): SAI reto da boca de origem, na
        direção dela, e CHEGA reto na boca de destino — ponta exatamente na borda do símbolo,
        sem entrar nele. Na bola, a boca é uma das 8 entradas da caixa (cruz + X)."""
        k = (e0[0], e3[0], forma)
        if k in self._cache:
            return self._cache[k]
        (P0, d0), (P3, d3) = e0, e3
        L = math.dist(P0, P3)
        a, b = forma
        P1 = (P0[0] + d0[0] * a * L, P0[1] + d0[1] * a * L)
        P2 = (P3[0] + d3[0] * b * L, P3[1] + d3[1] * b * L)

        def B(t):
            u = 1 - t
            return (u ** 3 * P0[0] + 3 * u * u * t * P1[0] + 3 * u * t * t * P2[0] + t ** 3 * P3[0],
                    u ** 3 * P0[1] + 3 * u * u * t * P1[1] + 3 * u * t * t * P2[1] + t ** 3 * P3[1])
        g = dict(fit=[B(j / 8) for j in range(9)], t0=d0, t1=(-d3[0], -d3[1]),
                 amostra=[B(j / n) for j in range(n + 1)], B=B)
        self._cache[k] = g
        return g

    def ligar(self, g, cor):
        """Grava o eletroduto planejado, igual ao que foi conferido. Mede o desvio entre a curva
        planejada e a curva real do DXF (as conferências finais usam a real)."""
        e = spline_exata(self.ms, g["B"], {"layer": LAY, "color": cor})
        real = [(v.x, v.y) for v in e.construction_tool().flattening(0.2, segments=32)]
        self.desvio = max([self.desvio] + [min(_d_pt_seg(q, a, b) for a, b in zip(real, real[1:]))
                                           for q in g["amostra"]])
        segs = list(zip(real, real[1:]))
        self.segs += segs
        self.segs_curva[id(g["B"])] = segs
        return g["B"]

    @staticmethod
    def _raio(b):
        r = b["ret"]
        return (r[2] - r[0]) / 2

    def planejar(self, qd, luzes, pontos, reservas=()):
        """Escolhe a curvatura de cada eletroduto (todos em spline curvo), respeitando:
        - azul toca só nas bolas e fica longe de amarelos, risquinhos e outros pontos;
        - no máximo 8 bocas por bola (redistribui pontos para outra bola do cômodo)."""
        luz_b = {k: v["b"] for k, v in luzes.items()}
        # --- trechos do tronco (encadeado) e bocas de tronco em cada hub
        trechos, bocas_tronco = [], {k: 0 for k in HUBS}
        for cad in CADEIAS:
            ant, ant_nome = qd, "QD"
            for i, nome in enumerate(cad):
                trechos.append(dict(b0=ant, b2=luz_b[HUBS[nome]], nome=nome, cad=cad, i=i,
                                    trecho=f"{ant_nome} -> {nome}"))
                bocas_tronco[nome] += 1 + (1 if i < len(cad) - 1 else 0)
                ant, ant_nome = luz_b[HUBS[nome]], nome
        # --- caixas: cada bola e os pontos que saem dela (limite de 8 bocas)
        caixas = {}
        avisos = []
        for nome, hub in HUBS.items():
            caixas[hub] = list(pontos[nome])
            secs = [pt for pt in pontos[nome] if pt["tipo"] == "L"]
            while len(caixas[hub]) + bocas_tronco[nome] > 8:
                if not secs:
                    avisos.append(f"{nome}: bola central passaria de 8 e não há outra caixa")
                    break
                sec = secs[0]
                # pode passar para a outra bola: tomada, ou interruptor do MESMO comando da
                # luminária (o retorno já chega nela)
                tom = [pt for pt in caixas[hub] if pt["tipo"] == "T" or
                       (pt["tipo"] == "S" and pt["letra"] == sec["letra"])]
                # sai da bola central o ponto que MAIS se aproxima indo para a outra luminária
                # (longe da central e perto da outra): num cômodo comprido (corredor em L) o
                # interruptor da outra ponta vai para a luminária de lá
                hp = luz_b[hub]["ins"]
                mv = max(tom, key=lambda pt: math.dist(pt["p"], hp) - math.dist(pt["p"], sec["p"]))
                caixas[hub].remove(mv)
                caixas.setdefault((sec["p"], "sec"), []).append(mv)
                sec.setdefault("filhos", []).append(mv)
                oque = (f"a tomada do circuito {mv['c']}" if mv["tipo"] == "T" else
                        f"o interruptor {mv['s']} '{mv['letra']}'")
                avisos.append(f"{nome}: bola central teria {len(caixas[hub]) + 1 + bocas_tronco[nome]}"
                              f" bocas -> {oque} passa a sair da outra "
                              f"luminária do cômodo ({sec['letra']}, {sec['pot']})")
        # --- ligações: cada eletroduto (troncos e ramais) e as bocas que ele ocupa
        ligs = []
        for t in trechos:
            ligs.append(dict(tipo="azul", b0=t["b0"], b2=t["b2"], t=t))
        for hub, pts in caixas.items():
            if hub in luz_b:
                bh = luz_b[hub]
            else:
                bh = next(p for p in pontos_todos(pontos)
                          if p["tipo"] == "L" and p["p"] == hub[0])["b"]
            for pt in pts:
                ligs.append(dict(tipo="amarelo", b0=bh, b2=pt["b"], pt=pt))
        troncos = [l for l in ligs if l["tipo"] == "azul"]
        ramais = [l for l in ligs if l["tipo"] == "amarelo"]

        def ang(v):
            return math.atan2(v[1], v[0])

        def dif(a, b):
            return (a - b + math.pi) % (2 * math.pi) - math.pi

        # --- distribuição das bocas em cada caixa (bola e QD): os eletrodutos ocupam as bocas
        # NA MESMA ORDEM em que estão os seus destinos em volta da caixa — assim nenhum cruza o
        # outro na saída. Guardamos as melhores distribuições (menor desvio angular) de cada caixa.
        uso = {}
        for i, l in enumerate(ligs):
            for lado in ("b0", "b2"):
                uso.setdefault(id(l[lado]), (l[lado], []))[1].append((i, lado))
        opcoes = {}       # id(caixa) -> [ [(lig, lado, porta), ...] , ... ] da melhor para a pior
        sem_boca = set()  # ligações que não couberam nas bocas de uma caixa
        for bid, (b, itens) in uso.items():
            ps = self._portas(b)
            if len(ps) == 1:
                for i, lado in itens:
                    ligs[i]["e" + lado[1]] = ps[0]
                continue
            if len(itens) > len(ps):
                avisos.append(f"{b['nome']} em {comodo_de(self._centro(b))}: {len(itens)} "
                              f"eletrodutos para {len(ps)} bocas")
                self.falhas += 1
                # os que sobram não são desenhados (a conferência já falhou); sem isso o
                # planejamento parava com erro em vez de mostrar o rascunho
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
            ligs_ok = [l for i, l in enumerate(ligs) if i not in sem_boca]
            troncos[:] = [l for l in troncos if l in ligs_ok]
            ramais[:] = [l for l in ramais if l in ligs_ok]
            for bid in list(opcoes):
                opcoes[bid] = [[(it, k) for it, k in d if it[0] not in sem_boca]
                               for d in opcoes[bid]]

        def aplicar(idx):
            for bid, lst in opcoes.items():
                for (i, lado), k in lst[idx.get(bid, 0)]:
                    ligs[i]["e" + lado[1]] = self._portas(uso[bid][0])[k]
                    ligs[i]["k" + lado[1]] = k

        def proprio(cv, b):
            """o eletroduto não volta para dentro do próprio símbolo depois de sair da boca"""
            meio = cv[3:-3]
            if b["nome"] == "ADCE_LINCT":
                c, r = self._centro(b), self._raio(b)
                return any(math.dist(p, c) < r + 0.5 for p in meio)
            return d_poli_ret(meio, b["ret"]) < 1.0

        def porta_cruza(cv):
            return any(_gap(_cx(cv), cx) < 1.0 and d_poli(cv, pts) < 1.0
                       for cx, pts in self.portas_pts)

        def avaliar_tronco(l, forma, azuis):
            t = l["t"]
            g = self.curva(l["e0"], l["e2"], forma)
            cv = g["amostra"]
            viol, motivos = 0, []
            for b in self.blocos:
                if b is t["b0"] or b is t["b2"]:
                    continue
                d = d_poli_ret(cv, b["ret"])
                if d < 6:
                    viol += 1
                    motivos.append(f"a {d:.1f} cm do símbolo {b['nome']} em "
                                   f"{comodo_de(self._centro(b))}")
            for a in azuis:
                zonas = [(self._centro(b), self._raio(b) + 4) for b in (t["b0"], t["b2"])
                         if b is a["b0"] or b is a["b2"]]
                if d_poli(cv, a["cv"], zonas) < 10:
                    viol += 1
                    motivos.append(f"a menos de 10 cm do tronco {a['trecho']}")
            for r in reservas:    # espaço reservado aos nomes dos cômodos
                if d_poli_ret(cv, r) < 4:
                    viol += 1
                    motivos.append("perto do nome de um cômodo")
            if porta_cruza(cv):
                viol += 3
                motivos.append("passa sobre o arco/folha de uma porta")
            if proprio(cv, t["b0"]) or proprio(cv, t["b2"]):
                viol += 5
                motivos.append("volta para dentro do próprio símbolo")
            return viol, motivos, g

        def avaliar_ramal(l, forma, azuis, amarelos):
            bh, pt = l["b0"], l["pt"]
            g = self.curva(l["e0"], l["e2"], forma)
            cv = g["amostra"]
            viol, motivos, troncos_bate = 0, [], []
            for a in azuis:
                zonas = [(self._centro(b), self._raio(b) + 3) for b in (bh, pt["b"])
                         if b is a["b0"] or b is a["b2"]]
                if d_poli(cv, a["cv"], zonas) < 5:
                    viol += 3
                    motivos.append(f"encosta no tronco {a['trecho']}")
                    troncos_bate.append(a)
            for y in amarelos:   # amarelo também não cruza nem encosta em amarelo
                zonas = [(self._centro(bh), self._raio(bh) + 3)] if bh is y["b0"] else []
                if d_poli(cv, y["cv"], zonas) < 3:
                    viol += 3
                    motivos.append("encosta em outro ramal")
            for b in self.blocos:
                if b is bh or b is pt["b"]:
                    continue
                if d_poli_ret(cv, b["ret"]) < 2:
                    viol += 1
                    motivos.append(f"encosta no símbolo {b['nome']}")
            for r in reservas:   # desvia por fora do nome do cômodo
                if d_poli_ret(cv, r) < 4:
                    viol += 2
                    motivos.append("perto do nome do cômodo")
            if porta_cruza(cv):
                viol += 3
                motivos.append("passa sobre uma porta")
            if proprio(cv, bh) or proprio(cv, pt["b"]):
                viol += 5
                motivos.append("volta para dentro do símbolo")
            m = cv[len(cv) // 2]
            dpar = min([abs(m[1] - cm(0, y)[1]) for y, x1, x2 in PAREDES_H
                        if cm(x1, 0)[0] <= m[0] <= cm(x2, 0)[0]] +
                       [abs(m[0] - cm(x, 0)[0]) for x, y1, y2 in PAREDES_V
                        if cm(0, y1)[1] <= m[1] <= cm(0, y2)[1]])
            if dpar < 25:
                viol += 1
                motivos.append("acompanha a parede")
            return viol, motivos, g, troncos_bate

        def plano(idx):
            """planeja todos os eletrodutos com a distribuição de bocas idx; devolve o total de
            conflitos, os troncos, os ramais e as caixas onde há conflito"""
            aplicar(idx)
            azuis, amarelos, total, ruins = [], [], 0, set()
            for l in troncos:
                t = l["t"]
                # par de bocas em que o grupo de risquinhos deste tronco não coube numa
                # tentativa anterior: conta como conflito, e a busca troca as bocas
                par = (l.get("k0", 0), l.get("k2", 0))
                sem_grupo = par in self.banidos_ext.get(t["trecho"], ())
                melhor = None
                for forma in self.FORMAS:
                    chave = par + (forma,)
                    viol, motivos, g = avaliar_tronco(l, forma, azuis)
                    if sem_grupo:
                        viol += 10
                        motivos = motivos + ["o grupo de risquinhos não coube saindo por essas bocas"]
                    if melhor is None or viol < melhor[0]:
                        melhor = (viol, chave, motivos, g)
                    if viol == 0:
                        break
                viol, chave, motivos, g = melhor
                azuis.append(dict(t, bend=chave, cv=g["amostra"], viol=viol, motivos=motivos,
                                  geo=g))
                total += viol
                if viol:
                    ruins |= {id(t["b0"]), id(t["b2"])}
            for l in ramais:
                melhor = None
                for forma in self.FORMAS:
                    viol, motivos, g, bate = avaliar_ramal(l, forma, azuis, amarelos)
                    if melhor is None or viol < melhor[0]:
                        melhor = (viol, forma, motivos, g, bate)
                    if viol == 0:
                        break
                viol, forma, motivos, g, bate = melhor
                for a in bate:   # o tronco envolvido também pode mudar de boca
                    ruins |= {id(a["b0"]), id(a["b2"])}
                amarelos.append(dict(b0=l["b0"], pt=l["pt"], bend=forma, cv=g["amostra"],
                                     viol=viol, motivos=motivos, geo=g))
                total += viol
                if viol:
                    ruins |= {id(l["b0"]), id(l["pt"]["b"])}
            return total, azuis, amarelos, ruins & set(opcoes)

        # --- busca: começa pela melhor distribuição de cada caixa; onde houver conflito, testa
        # as próximas distribuições daquela caixa e fica com a que reduz o total
        idx = {}
        total, azuis, amarelos, ruins = plano(idx)
        tentativas = 0
        while total and tentativas < 60:
            melhorou = False
            for bid in sorted(ruins, key=lambda k: self._centro(uso[k][0])):
                for a in range(1, len(opcoes[bid])):
                    if idx.get(bid, 0) == a:
                        continue
                    novo_idx = {**idx, bid: a}
                    tentativas += 1
                    res = plano(novo_idx)
                    if res[0] < total:
                        idx, (total, azuis, amarelos, ruins) = novo_idx, res
                        melhorou = True
                        break
                if melhorou or tentativas >= 60:
                    break
            if not melhorou:
                break
        aplicar(idx)
        if idx:
            avisos.append(f"distribuição das bocas ajustada em {len(idx)} caixa(s) para evitar "
                          f"conflitos ({tentativas} alternativas testadas)")
        # --- 3) bocas por bola
        bocas = {}
        for c in azuis + amarelos:
            for b in (c["b0"], c.get("b2") or c["pt"]["b"]):
                if b["nome"] == "ADCE_LINCT":
                    bocas[id(b)] = bocas.get(id(b), 0) + 1
        return azuis, amarelos, bocas, avisos

    # ---------------------------------------------------------- risquinhos
    def _layout(self, clusters):
        x, itens = INI, []
        for ci, (num, bitola, ticks, letra) in enumerate(clusters):
            if ci:
                x += GAP - PASSO
            xs = []
            for _ in ticks:
                xs.append(x)
                x += PASSO
            itens.append((num, bitola, ticks, letra, xs))
        largura = x - PASSO + FIM
        rets = []
        for num, bitola, ticks, letra, xs in itens:
            if num:
                rets.append(tbox(num, xs[0], H_TICK + 1.5 + H_NUM / 2, H_NUM, "ml"))
            rets.append(tbox(bitola, xs[0], -H_TICK - 1.5 - H_BIT / 2, H_BIT, "ml"))
            if letra:
                rets.append(tbox(letra, self._x_letra(num, ticks, xs), H_TICK + 1.5 + H_LET / 2,
                                 H_LET, "ml"))
        ret = (0, -H_TICK - 1.5 - H_BIT, largura, H_TICK + 1.5 + H_NUM)
        for r in rets:
            ret = (min(ret[0], r[0]), min(ret[1], r[1]), max(ret[2], r[2]), max(ret[3], r[3]))
        return itens, largura, ret, rets

    def grupo(self, B, clusters, dentro_de=None, dono=None):
        """Grupo de risquinhos numa fileira; 5+ circuitos sem lugar: em 2 fileiras (9+: até
        4), de cima para baixo na ordem dos números, ligadas por um traço na ponta de onde sai o raminho."""
        for nf in range(1, 1 + (4 if len(clusters) >= 9 else 2 if len(clusters) >= 5 else 1)):
            por = -(-len(clusters) // nf)
            if self._grupo(B, [clusters[k:k + por] for k in range(0, len(clusters), por)], dentro_de, dono):
                if nf > 1 and not self.ensaio:
                    print(f"  grupo em {nf} fileiras: {[c[0] for c in clusters]}")
                return True
        if not self.ensaio:
            self.falhas += 1
            print(f"  ! sem lugar livre para o grupo {[c[0] for c in clusters]}")
        return False

    @property
    def grupos_ret(self):
        """[(caixa do grupo, raminho)] dos grupos já postos."""
        return self.__dict__.setdefault("_grupos_ret", [])

    raminho_max = 130    # comprimento máximo do raminho (cm)
    raminho_extra = ()   # comprimentos a mais, para o grupo que não acha lugar limpo
    ensaio = False       # True = só procura o lugar, não desenha

    def encaixar_grupos(self, grupos, tentativas=14, so_ensaio=False):
        """Desenha todos os grupos [(curva B, clusters)]. A ordem importa (quem vem antes
        pega o lugar): ensaia sem desenhar, põe os que ficaram sem lugar na frente e repete;
        no fim desenha com a melhor ordem. Devolve quantos ficaram sem lugar."""
        def rodar(ordem):
            n_o, n_t, n_g = len(self.obst), len(self.textos), len(self.grupos_ret)
            falhos = [k for k in ordem if not self.grupo(grupos[k][0], grupos[k][1], dono=id(grupos[k][0]))]
            if self.ensaio:
                del self.obst[n_o:], self.textos[n_t:], self.grupos_ret[n_g:]
            return falhos
        ordem, vistas, melhor = list(range(len(grupos))), set(), None
        self.ensaio = True
        for _ in range(tentativas):
            if tuple(ordem) in vistas:
                break
            vistas.add(tuple(ordem))
            falhos = rodar(ordem)
            nota = (len(falhos), sum(len(grupos[k][1]) for k in falhos))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, list(ordem))
            if not falhos:
                break
            ordem = falhos + [k for k in ordem if k not in falhos]
        self.ensaio = False
        if so_ensaio:
            return melhor[0][0]
        return len(rodar(melhor[1]))

    def _grupo(self, B, fileiras, dentro_de=None, dono=None):
        clusters = [c for fl in fileiras for c in fl]
        partes = [self._layout(fl) for fl in fileiras]
        largura = max(pt[1] for pt in partes)
        passo_y = 2 * H_TICK + 3 + H_NUM + H_BIT + 2.5     # altura de uma fileira + folga
        # a base do raminho é a da fileira de baixo (dy = 0); as outras ficam em cima
        partes = [(it, (len(partes) - 1 - k) * passo_y, rl, rs)
                  for k, (it, _, rl, rs) in enumerate(partes)]
        rets = [(r[0], r[1] + dy, r[2], r[3] + dy) for _, dy, _, rs in partes for r in rs]
        rel = (min(q[2][0] for q in partes), min(q[2][1] + q[1] for q in partes),
               max(q[2][2] for q in partes), max(q[2][3] + q[1] for q in partes))
        # 1ª passada: os lugares de sempre; 2ª (só se a 1ª não achou): mais pontos ao longo da
        # curva e raminhos mais compridos — grupos grandes em cômodos pequenos
        passadas = [((0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8, 0.12, 0.88),
                     (9, 14, 20, 28, 38, 50, 65, 80)),
                    (tuple(k / 50 for k in range(3, 48)), (9, 14, 20, 28, 38, 50, 65, 80, *self.raminho_extra))]
        # 3ª (só grupo GRANDE, 8+ circuitos, que não coube): raminho até 1,30 m, ainda no
        # mesmo cômodo e sem atravessar parede (tronco cheio em circulação pequena)
        if len(clusters) >= 8:
            passadas.append((tuple(k / 50 for k in range(3, 48)), (95, 110, 130)))
        # raminho como no AVA3: sai da ponta da base inclinado (~65° com a horizontal), seguindo
        # para fora da base, até encostar no eletroduto. Só se não couber assim, usa a normal.
        ang = math.radians(65)
        ca, sa = math.cos(ang), math.sin(ang)

        def opcoes(cp, nx, ny, dist):
            for sy in (1, -1):
                for sx in (1, -1):
                    yield cp[0] + sx * ca * dist, cp[1] + sy * sa * dist, sx, True
            for sg in (1, -1):
                for lado in (1, -1):        # base para a direita ou esquerda do ponto
                    yield cp[0] + sg * nx * dist, cp[1] + sg * ny * dist, lado, False

        real = self.segs_curva.get(dono) or []

        def na_curva(p):
            """Ponto da curva REAL desenhada mais perto de p: o raminho encosta nela sem
            passar (a curva calculada difere alguns milímetros da spline do AutoCAD)."""
            melhor = (1.5, p)
            for a, b in real:
                L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                if not L2:
                    continue
                u = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
                q_ = (a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1]))
                melhor = min(melhor, (math.dist(p, q_), q_))
            return melhor[1]

        for inclinado, t, dist in ((i, t, dist) for i in (True, False) for ts, ds in passadas
                                   for t in ts for dist in ds if dist <= self.raminho_max):
            cp = na_curva(B(t))
            q = B(min(t + 0.02, 1))
            p_ = B(max(t - 0.02, 0))
            L = math.dist(p_, q) or 1
            nx, ny = -(q[1] - p_[1]) / L, (q[0] - p_[0]) / L
            if True:
                for bx, by, lado, inc in opcoes(cp, nx, ny, dist):
                    if inc != inclinado:
                        continue
                    if True:
                        if getattr(self, "polir", False):
                            # raminho quase paralelo ao eletroduto parece continuação dele
                            cz = abs((bx - cp[0]) * (q[1] - p_[1]) - (by - cp[1]) * (q[0] - p_[0]))
                            if cz < 0.42 * L * (math.dist(cp, (bx, by)) or 1):
                                continue
                        ox = bx if lado > 0 else bx - largura
                        ret = (ox + rel[0], by + rel[1], ox + rel[2], by + rel[3])
                        ponta = (bx, by)
                        if not self.livre(ret, dentro_de):
                            continue
                        lider = (cp, ponta)
                        if any(seg_no_ret(cp, ponta, o) for o, _ in self.textos):
                            continue
                        # nem corta nome de cômodo ou etiqueta de ponto
                        if getattr(self, "polir", False) and \
                                any(seg_no_ret(cp, ponta, o) for o in self.lider_evita()):
                            continue
                        # nem corta outro GRUPO (a caixa inteira, não só os textos dele), e a
                        # caixa deste não cai em cima do raminho de outro
                        if any(seg_no_ret(cp, ponta, o) for o, _ in self.grupos_ret) or \
                                any(seg_no_ret(a_, b_, ret) for _, (a_, b_) in self.grupos_ret):
                            continue
                        # nem passa por cima de símbolo (bolinha do interruptor, tomada, luz):
                        # o começo, encostado no próprio eletroduto, não conta
                        m1 = (cp[0] + 0.12 * (bx - cp[0]), cp[1] + 0.12 * (by - cp[1]))
                        if any(seg_no_ret(m1, ponta, b_["ret"]) for b_ in getattr(self, "blocos", [])
                               if not dentro_ret(cp, (b_["ret"][0] - 2, b_["ret"][1] - 2,
                                                      b_["ret"][2] + 2, b_["ret"][3] + 2))):
                            continue
                        # raminho reto: não cruza nem encosta em NENHUM outro eletroduto
                        if any(algum_perto(sg, cp, ponta, 1.0) for k, sg in self.segs_curva.items() if k != dono):
                            continue
                        # nem passa sobre o arco/folha de uma porta
                        if algum_perto(self.segs_portas, cp, ponta, 1.0):
                            continue
                        # nem atravessa parede: o grupo fica no mesmo cômodo do trecho
                        # (só vale sair da parede onde o próprio trecho corre por dentro dela)
                        if any(seg_no_ret(cp, ponta, w) for w in self.paredes
                               if not all(dentro_ret(pt, w) for pt in (p_, cp, q))):
                            continue
                        # o raminho inclinado não volta a cruzar o próprio eletroduto
                        if inclinado and dono in self.segs_curva:
                            m0 = (cp[0] + 0.15 * (bx - cp[0]), cp[1] + 0.15 * (by - cp[1]))
                            if any(d_seg_seg(m0, ponta, p, q) < 1.0 for p, q in self.segs_curva[dono]):
                                continue
                        for it, dy, _, _ in () if self.ensaio else partes:
                            self._desenhar_grupo(it, largura, ox, by + dy, lider if dy == 0 else None)
                        if len(partes) > 1 and not self.ensaio:
                            self.d.line((bx, by), (bx, by + partes[0][1]), LAY).dxf.color = AMARELO
                        self.obst.append(ret)
                        self.grupos_ret.append((ret, lider))
                        for r in rets:
                            self.textos.append(((ox + r[0], by + r[1], ox + r[2], by + r[3]), "grp"))
                        return True
        return False

    def _desenhar_grupo(self, itens, largura, ox, oy, lider):
        def ln(x1, y1, x2, y2):
            self.d.line((ox + x1, oy + y1), (ox + x2, oy + y2), LAY).dxf.color = AMARELO
        if lider:
            self.d.line(lider[0], lider[1], LAY).dxf.color = AMARELO
        ln(0, 0, largura, 0)
        for num, bitola, ticks, letra, xs in itens:
            for tk, x in zip(ticks, xs):
                if tk == "F":
                    ln(x, -H_TICK, x, H_TICK)
                elif tk == "N":
                    ln(x, -H_TICK, x, H_TICK)
                    ln(x - BANDEIRA, H_TICK, x, H_TICK)
                elif tk == "T":
                    ln(x, 0, x, H_TICK)
                    ln(x - BARRA_T, H_TICK, x + BARRA_T, H_TICK)
                elif tk == "R":
                    ln(x, 0, x, H_TICK)
            if num:
                self._txt(num, ox + xs[0], oy + H_TICK + 1.5 + H_NUM / 2, H_NUM)
            self._txt(bitola, ox + xs[0], oy - H_TICK - 1.5 - H_BIT / 2, H_BIT)
            if letra:
                self._txt(letra, ox + self._x_letra(num, ticks, xs), oy + H_TICK + 1.5 + H_LET / 2,
                          H_LET)

    @staticmethod
    def _x_letra(num, ticks, xs):
        """Letra de comando logo ACIMA do meio-traço do retorno, sem encostar no nº do circuito."""
        xr = xs[ticks.index("R")]
        fim_num = xs[0] + largura_texto(num, H_NUM, ESTILO_TXT, _DOC[0]) + 0.6 if num else -1e9
        return max(xr - 0.43 * H_LET, fim_num)

    def _txt(self, s, x, y, h):
        self.d.text(s, (x, y), h, LAYT, align="ml", style=ESTILO_TXT).dxf.color = AZUL_TXT

    def fios(self, c):
        """Condutores de um circuito no trecho: 127 V F N T; 220 V F F T."""
        return ["F", "F", "T"] if self.volt[c] == 220 else ["F", "N", "T"]

    def cl(self, c, ticks=None, letra=None):
        return (str(c), f"#{pe.bit(self.sec[c])}", ticks or self.fios(c), letra)

    # ---------------------------------------------------------- rótulos dos pontos
    def rotulo_perto(self, ret_bloco, linhas_txt, normal, acima=False, cor=AZUL_TXT):
        """Coloca um rótulo (1 ou 2 linhas) encostado no bloco, do lado de fora.
        acima=True: tenta primeiro logo acima do símbolo (rótulo do interruptor no AVA3)."""
        cx, cy = (ret_bloco[0] + ret_bloco[2]) / 2, (ret_bloco[1] + ret_bloco[3]) / 2
        hw, hh = (ret_bloco[2] - ret_bloco[0]) / 2, (ret_bloco[3] - ret_bloco[1]) / 2
        nx, ny = normal
        tx, ty = -ny, nx
        cand = []
        for k in (1.0, 0.4, 1.6):
            for sg in (1, -1):
                cand.append((cx + sg * tx * (hw + 7) + nx * hh * k * 0.6,
                             cy + sg * ty * (hh + 7) + ny * hw * k * 0.6))
        cand += [(cx + nx * (hw + 9), cy + ny * (hh + 9)), (cx, cy + hh + 9), (cx, cy - hh - 9),
                 (cx + hw + 12, cy), (cx - hw - 12, cy)]
        if acima:
            cand = [(cx, cy + hh + 6), (cx + hw + 4, cy + hh + 6), (cx - hw - 4, cy + hh + 6)] + cand
        # se não houver lugar, tenta o texto miúdo (ex.: "AR 12000 BTU") quebrado em 2 linhas
        variantes = [linhas_txt]
        if len(linhas_txt) == 2 and " " in linhas_txt[1][0]:
            t2, h2 = linhas_txt[1]
            i = min((i for i, c in enumerate(t2) if c == " "), key=lambda i: abs(i - len(t2) / 2))
            variantes.append([linhas_txt[0], (t2[:i], h2), (t2[i + 1:], h2)])
        for linhas in variantes:
            passo = linhas[1][1] / 2 if len(linhas) > 1 else 0
            for extra in (0, 8, 16, 24, 32, 40, 48):
                for x, y in cand:
                    x += nx * extra
                    y += ny * extra
                    rets = []
                    yy = y
                    for s, h in linhas:
                        rets.append(tbox(s, x, yy, h, "mc"))
                        yy -= h / 2 + 1.5 + passo
                    tudo = (min(r[0] for r in rets), min(r[1] for r in rets),
                            max(r[2] for r in rets), max(r[3] for r in rets))
                    if self.livre(tudo):
                        yy = y
                        for s, h in linhas:
                            self.escrever(s, x, yy, h, cor=cor)
                            yy -= h / 2 + 1.5 + passo
                        return True
        self.falhas += 1
        print(f"  ! sem lugar para o rótulo {linhas_txt}")
        return False

    def mover_rotulos_comodos(self, previstos=()):
        """Nome + área de cada cômodo vão para o espaço livre mais próximo da posição atual."""
        movidos = 0
        reservas = []
        for nome, poly, _ in COMODOS:
            n = next((r for r in self.rot_comodo if r["s"] == nome), None)
            if n is None:
                continue
            area_s = [r for r in self.rot_comodo if r["s"].startswith("A = ")]
            a = min(area_s, key=lambda r: math.dist(r["p"], n["p"]))
            self.rot_comodo.remove(a)
            x0, y0 = cm(0, 0)
            xs = [x0 + v[0] * 100 for v in poly]
            ys = [y0 + v[1] * 100 for v in poly]
            grade = [(x, y) for x in range(int(min(xs)), int(max(xs)), 10)
                     for y in range(int(min(ys)), int(max(ys)), 10)]
            grade.sort(key=lambda q: math.dist(q, n["p"]))

            # caixa REAL (acentos, til, cedilha) relativa ao ponto de alinhamento, por unidade de altura
            estilo = n["e"].dxf.get("style", "Standard")

            def rel(s):
                # largura REAL do AutoCAD: o nome é o maior texto da planta e, medido com a fonte
                # estreita, aparecia cruzado por eletroduto no AutoCAD
                w = largura_romans(s, 1.0, estilo, self.doc)
                return [-w / 2, -0.5 - (0.29 if any(c in _DESCE for c in s) else 0.0),
                        w / 2, 0.5 + (0.25 if any(c in _ACENTO for c in s) else 0.0)]
            wa = rel(a["s"])
            pontos_ret = [bl["ret"] for bl in self.blocos
                          if bl["nome"].upper().startswith(("ADCE_T", "ADCE_INT"))]

            def longe_parede(x, y, var, hn, passo_l, ha, dyy):
                """A caixa com a largura REAL do romans.shx no AutoCAD (largura_romans) fica a
                pelo menos FOLGA_NOME_PAREDE do eixo das paredes do cômodo (preferência)."""
                caixas = []
                for j, lin in enumerate(var):
                    w = largura_romans(lin, hn, estilo, self.doc)
                    caixas.append((x - w / 2, y - j * passo_l - hn / 2, x + w / 2,
                                   y - j * passo_l + hn / 2))
                w = largura_romans(a["s"], ha, estilo, self.doc)
                caixas.append((x - w / 2, y - dyy - ha / 2, x + w / 2, y - dyy + ha / 2))
                f = FOLGA_NOME_PAREDE
                if not all(comodo_de(c) == nome for b in caixas
                           for c in ((b[0] - f, b[1] - f), (b[2] + f, b[1] - f),
                                     (b[0] - f, b[3] + f), (b[2] + f, b[3] + f))):
                    return False
                # e longe das tomadas/interruptores: o rótulo deles ("11", "600w") é posto depois
                # e precisa de espaço em volta do símbolo
                g = FOLGA_NOME_PONTO
                return not any(b[0] - g < r[2] and r[0] < b[2] + g and
                               b[1] - g < r[3] and r[1] < b[3] + g
                               for b in caixas for r in pontos_ret)

            def caixa_txt(x, y, r, h):
                return (x + r[0] * h - 1.0, y + r[1] * h - 1.0, x + r[2] * h + 1.0, y + r[3] * h + 1.0)

            # previstos = trechos dos eletrodutos JÁ PLANEJADOS (curvas reais); só os do cômodo
            caixa_c = (min(xs) - 30, min(ys) - 30, max(xs) + 30, max(ys) + 30)
            perto = [(p, q) for p, q in previstos if _gap(_cx([p, q]), caixa_c) == 0]

            def folga_prev(r):
                if not perto:
                    return 1e9
                return min(d_poli_ret([p, q], r) for p, q in perto)

            # nome numa linha; em cômodo estreito também em DUAS linhas ("ÁREA DE" / "SERVIÇO"),
            # só quando as duas linhas ficam com 4 letras ou mais (os quartos seguem numa linha)
            variantes = [[nome]]
            pal = nome.split()
            for k in range(1, len(pal)):
                l1, l2 = " ".join(pal[:k]), " ".join(pal[k:])
                if len(l1) >= 4 and len(l2) >= 4:
                    variantes.append([l1, l2])
            # tamanho original primeiro; reduz só se o nome não couber no cômodo. Exige folga
            # de 18 cm dos eletrodutos previstos; sem isso, escolhe o lugar de MAIOR folga.
            cands = []
            for esc in (1.0, 0.8, 0.67, 0.55, 0.45):
                # alturas ORIGINAIS da planta (nome 18, área 10, distância 26)
                hn, ha = 18.0 * esc, 10.0 * esc
                for var in variantes:
                    passo_l = hn * 1.45                       # entrelinha do nome em 2 linhas
                    dyy = max(26.0 * esc, (hn + ha) / 2 + 6.0) + passo_l * (len(var) - 1)
                    for x, y in grade:
                        rs = [caixa_txt(x, y - j * passo_l, rel(lin), hn) for j, lin in enumerate(var)]
                        r2 = caixa_txt(x, y - dyy, wa, ha)
                        tudo = (min(r[0] for r in rs + [r2]), min(r[1] for r in rs + [r2]),
                                max(r[2] for r in rs + [r2]), max(r[3] for r in rs + [r2]))
                        cantos = [(tudo[0], tudo[1]), (tudo[2], tudo[1]), (tudo[0], tudo[3]),
                                  (tudo[2], tudo[3])]
                        # nome nunca em cima do arco/folha de uma porta
                        if not all(comodo_de(c) == nome for c in cantos) or \
                                not self.livre(tudo, curvas=False) or \
                                any(seg_no_ret(p, q, tudo) for p, q in self.segs_portas):
                            continue
                        fg = folga_prev(tudo)
                        cands.append((esc, x, y, rs, r2, tudo, fg, hn, ha, dyy, var, passo_l,
                                      longe_parede(x, y, var, hn, passo_l, ha, dyy)))
                        if fg >= 18 and cands[-1][12]:
                            break
                    if cands and cands[-1][6] >= 18 and cands[-1][12]:
                        break
                # neste tamanho já há lugar bom e longe da parede/pontos: não diminui a letra;
                # se só houver lugar encostado, tenta antes com a letra menor (até 2/3)
                if any(c[6] >= 18 and c[12] for c in cands):
                    break
                if esc <= 0.67 and any(c[6] >= 18 for c in cands):
                    break
            escolha = None
            if cands:
                boas = [c for c in cands if c[6] >= 18]
                longe = [c for c in boas if c[12]]
                escolha = (longe or boas)[0] if boas else max(cands, key=lambda c: (c[6], c[0]))
                if not escolha[12]:
                    print(f"  {nome}: sem lugar a {FOLGA_NOME_PAREDE - PAREDE / 2:.0f} cm da parede")
            if escolha is not None:
                esc, x, y, rs, r2, tudo, fg, hn, ha, dyy, var, passo_l, _ = escolha
                mudou_h = abs(n["h"] - hn) > 1e-6 or abs(a["h"] - ha) > 1e-6
                if mudou_h:
                    n["e"].dxf.height = hn
                    a["e"].dxf.height = ha
                if esc != 1.0:
                    print(f"  {nome}: altura do nome {hn:.1f} (original 18; cômodo estreito)")
                if len(var) > 1:
                    print(f"  {nome}: nome em {len(var)} linhas {var} (altura {hn:.1f})")
                    n["e"].dxf.text = var[0]
                    for j, lin in enumerate(var[1:], 1):
                        self.d.text(lin, (x, y - j * passo_l), hn, "TEXTO")
                if math.dist((x, y), n["p"]) > 0.5 or mudou_h or len(var) > 1:
                    mover_texto(n["e"], (x, y))
                    mover_texto(a["e"], (x, y - dyy))
                    movidos += 1
                self.obst += rs + [r2]
                self.textos += [(r, lin) for r, lin in zip(rs, var)] + [(r2, a["s"])]
                reservas.append(tudo)
                if fg < 18:
                    print(f"  {nome}: folga até os eletrodutos previstos {fg:.0f} cm")
            else:
                self.falhas += 1
                print(f"  ! sem lugar livre para o nome do cômodo {nome}")
        print(f"  nomes/áreas de cômodos reposicionados: {movidos}")
        return reservas

    # ---------------------------------------------------------- execução
    def desenhar(self):
        self.falhas = 0
        self.ler_obstaculos()
        qd = next(b for b in self.blocos if b["nome"].upper() == "ADCE_QDG-E")

        # pontos agrupados por cômodo
        pontos = {n: [] for n in HUBS}
        for tipo, par, k, pos, circ, rot in pe.TOMADAS:
            p = pe.face(par, k, pos)
            pontos[comodo_de(p)].append(dict(tipo="T", p=p, c=circ, rot=rot, par=par,
                                             b=self.bloco_em(p)))
        for par, k, pos, letra, circ, tipo_s in pe.INTERRUPTORES:
            p = pe.face(par, k, pos)
            pontos[comodo_de(p)].append(dict(tipo="S", p=p, c=circ, letra=letra, par=par,
                                             s=tipo_s, b=self.bloco_em(p)))
        luzes = {}
        for xm, ym, pot, circ, letra in pe.LUZES:
            p = cm(xm, ym)
            luzes[(xm, ym)] = dict(p=p, c=circ, letra=letra, pot=pot, b=self.bloco_em(p))
            if (xm, ym) not in HUBS.values():
                pontos[comodo_de(p)].append(dict(tipo="L", p=p, c=circ, letra=letra, pot=pot,
                                                 b=self.bloco_em(p)))

        # PLANEJAMENTO: todo eletroduto interno em spline curvo; azul encadeado tocando só nas
        # bolas e longe de amarelos/pontos; no máximo 8 bocas por bola
        def circs_de(n):
            return {luzes[HUBS[n]]["c"]} | {pt["c"] for pt in pontos[n]}
        assert sorted(n for cad in CADEIAS for n in cad) == sorted(HUBS)
        # sem tracejado: o medidor não tem posição definida nesta casa isolada e qualquer
        # rota até a parede externa cruzaria um tronco azul (alimentador fica em rótulo no QD)
        # eletrodutos PRIMEIRO (bocas fixas da caixa, sem cruzar nada); depois o nome e a área
        # de cada cômodo vão para o espaço livre mais longe das curvas já planejadas
        plan_az, plan_am, bocas, avisos = self.planejar(qd, luzes, pontos, reservas=())
        previstos = [(p, q) for c in plan_az + plan_am for p, q in zip(c["cv"], c["cv"][1:])]
        self.mover_rotulos_comodos(previstos)
        for a in avisos:
            print("  planejamento:", a)
        # 1) AZUL CONTÍNUA (tronco encadeado, spline curvo)
        azuis = []
        for t in plan_az:
            B = self.ligar(t["geo"], AZUL)
            circs = sorted(set().union(*(circs_de(n) for n in t["cad"][t["i"]:])))
            azuis.append((B, circs, t["trecho"], t["bend"]))
            print(f"  tronco {t['trecho']:<34} forma {t['bend']}  {circs}"
                  + (f"  ! {t['viol']} conflito(s): {'; '.join(t['motivos'])}" if t["viol"] else ""))
        # 2) AMARELA EM ARCO (spline curvo): bola -> tomadas/interruptores/luminária extra
        amarelos = []
        for y in plan_am:
            B = self.ligar(y["geo"], AMARELO)
            amarelos.append((B, y["pt"], comodo_de(y["pt"]["p"])))
            if y["viol"]:
                print(f"  ! ramal do circuito {y['pt']['c']} ({comodo_de(y['pt']['p'])}): "
                      f"{y['viol']} conflito(s) sem solução: {'; '.join(y['motivos'])}")
        # bocas por bola
        print("  bocas por bola (limite 8):", ", ".join(
            f"{comodo_de(self._centro(b))}{'' if (b['ins'][0], b['ins'][1]) in [cm(*h) for h in HUBS.values()] else ' (2ª luz)'}"
            f"={bocas[id(b)]}" for b in self.blocos if id(b) in bocas))
        estouro = [n for n in bocas.values() if n > 8]
        if estouro:
            print(f"  !!! {len(estouro)} bola(s) passaram de 8 bocas")
            self.falhas += len(estouro)
        print(f"  eletrodutos: {len(azuis)} trechos azuis em spline curvo (troncos encadeados), "
              f"{len(amarelos)} amarelos em spline curvo (bola -> pontos do cômodo), "
              f"sem tracejado (medidor sem posição definida)")
        # conferência: amarelo no próprio cômodo e sem acompanhar parede
        perto = []
        for B, pt, nome in amarelos:
            m = B(0.5)
            d = min([abs(m[1] - cm(0, y)[1]) for y, x1, x2 in PAREDES_H
                     if cm(x1, 0)[0] <= m[0] <= cm(x2, 0)[0]] +
                    [abs(m[0] - cm(x, 0)[0]) for x, y1, y2 in PAREDES_V
                     if cm(0, y1)[1] <= m[1] <= cm(0, y2)[1]])
            if d < 25:
                perto.append((nome, pt["c"], round(d, 1)))
            assert comodo_de(pt["p"]) == nome
        print(f"  amarelos com o meio a menos de 25 cm de uma parede: {perto or 'nenhum'}")
        print(f"  maior desvio entre a curva planejada e a spline real: {self.desvio:.3f} cm")

        # 3) numeração das luminárias (dentro do círculo)
        for lz in luzes.values():
            r0 = lz["b"]["ret"]
            cx, cy = (r0[0] + r0[2]) / 2, (r0[1] + r0[3]) / 2
            rr = (r0[2] - r0[0]) / 2
            self.escrever(str(lz["c"]), cx - rr * 0.42, cy + rr * 0.40, 5.4, cor=None)
            self.escrever(lz["letra"], cx + rr * 0.42, cy + rr * 0.40, 5.4, cor=None)
            self.escrever(lz["pot"], cx, cy - rr * 0.45, 5.4, cor=None)
        # grupos dos eletrodutos azuis primeiro (são os maiores)
        for B, circs, nome, bend in azuis:
            if not self.grupo(B, [self.cl(c) for c in circs], dono=id(B)):
                self.troncos_sem_grupo.append((nome, bend))
        # 4) rótulos de tomadas, interruptores e QD (fora do símbolo, sem sobrepor)
        normal = {"L": (1, 0), "B": (0, 1), "R": (-1, 0), "T": (0, -1)}
        for nome in HUBS:
            for pt in pontos[nome]:
                if pt["tipo"] == "T":
                    linhas_txt = [(str(pt["c"]), 9.6)]
                    if pt["rot"] != "100W":
                        linhas_txt.append((pt["rot"].lower() if pt["rot"].endswith("W") else pt["rot"],
                                           4.0))
                    self.rotulo_perto(pt["b"]["ret"], linhas_txt, normal[pt["par"]])
                elif pt["tipo"] == "S":
                    # padrão do AVA3: circuito e letra juntos ("1d"), em branco, ACIMA do símbolo
                    self.rotulo_perto(pt["b"]["ret"], [(f"{pt['c']}{pt['letra']}", 5.4)],
                                      normal[pt["par"]], acima=True, cor=7)
        self.rotulo_perto(qd["ret"], [("QD", 9.6)], (-1, 0))
        # nota do alimentador abaixo do título da planta (perto do QD não há espaço livre)
        nota = NOTA_ALIMENTADOR
        xn, yn = cm(casa.LARGURA / 2, 0)[0], cm(0, 0)[1] - 205
        rn = tbox(nota, xn, yn, 8.0, "mc")
        if self.livre(rn, dentro_de=(0, 0, 2600, 1800)):
            self.escrever(nota, xn, yn, 8.0)
        else:
            self.falhas += 1
            print("  ! sem lugar para a nota do alimentador")

        # 5) risquinhos dos amarelos (o circuito de cada ponto)
        for B, pt, _ in amarelos:
            if pt["tipo"] == "T":
                self.grupo(B, [self.cl(pt["c"])], dono=id(B))
            elif pt["tipo"] == "S":
                # simples: F + retorno; three-way (CLAUDE.md): Lum->S1 = F + 2 viajantes;
                # Lum->S2 = 2 viajantes + retorno (viajantes = meio-traços com a mesma letra)
                fios = {"S": ["F", "R"], "S1": ["F", "R", "R"], "S2": ["R", "R", "R"]}[pt["s"]]
                self.grupo(B, [self.cl(pt["c"], fios, pt["letra"])], dono=id(B))
            else:  # luminária comandada pelo mesmo interruptor (+ circuitos que seguem dela)
                filhos = pt.get("filhos", [])
                extra = sorted({f["c"] for f in filhos if f["tipo"] == "T"} - {pt["c"]})
                tw = {f["s"] for f in filhos if f["tipo"] == "S"}
                # N + retorno; se um interruptor three-way sai desta luminária, o trecho leva
                # também os 2 viajantes (e a fase, se for o S1)
                fios = (["F"] if "S1" in tw else []) + ["N", "R"] + \
                       (["R", "R"] if tw & {"S1", "S2"} else []) + ["T"]
                self.grupo(B, [self.cl(pt["c"], fios, pt["letra"])] +
                           [self.cl(c) for c in extra], dono=id(B))

        # 6) conferência final: nenhum texto sobre outro texto
        sobre = [(a[1], b[1]) for i, a in enumerate(self.textos) for b in self.textos[i + 1:]
                 if sobrepoe(a[0], b[0], 0.0)]
        print(f"  textos: {len(self.textos)}  |  sobreposições texto x texto: {len(sobre)}  |  "
              f"itens sem lugar livre: {self.falhas}" + (f"  {sobre}" if sobre else ""))
        return len(sobre), self.falhas


def redesenhar(doc, linhas, apagar=True, banidos=None):
    """Desenha a fiação. Devolve (sobreposições, falhas, troncos cujo grupo de risquinhos
    não coube [(trecho, curvatura)]) — com estes, o projeto replaneja do zero."""
    f = Fiacao(doc, linhas, banidos)
    if apagar:
        f.apagar()
    sobre, falhas = f.desenhar()
    return sobre, falhas, f.troncos_sem_grupo
