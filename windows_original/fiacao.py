"""Fiação do casa_teste no padrão REAL do AVA3 (estudado na cópia via ObjectDBX).

Padrão copiado do AVA3 (inspecionar_ava3_fiacao.py):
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
"""
import math

import pythoncom
from win32com.client import VARIANT

import projeto_eletrico as pe
from casa_layout import COMODOS, PAREDE, PAREDES_H, PAREDES_V, PORTAS, Draw, P, R, cm
from conectar_eletrodutos import ancora, conexao, contorno, info_bloco, primeiro_toque

AZUL, AMARELO, AZUL_TXT = 143, 52, 152
LAY, LAYT = "ELETRODUTOS", "TEXTO ELETRICO"
H_TICK, PASSO, GAP, BANDEIRA, BARRA_T = 6.0, 5.0, 8.7, 2.9, 2.4
H_NUM, H_BIT, H_LET = 5.75, 3.0, 5.4
INI, FIM = 4.0, 4.0
LARG = 0.85          # largura média do caractere em relação à altura
MARGEM = 1.5

HUBS = {  # luminária central de cada cômodo (m)
    "SALA": (2.0, 3.6), "COZINHA": (6.0, 1.5), "ÁREA DE SERVIÇO": (7.0, 4.5),
    "CIRCULAÇÃO": (2.0, 6.0), "QUARTO 1": (1.5, 8.5), "QUARTO 2": (4.5, 8.5),
    "BANHEIRO": (7.0, 8.5),
}
# troncos azuis encadeados (o "ônibus" deixa os circuitos de cada cômodo e segue com os demais)
CADEIAS = [
    ("BANHEIRO", "QUARTO 2", "QUARTO 1"),
    ("CIRCULAÇÃO", "SALA"),
    ("ÁREA DE SERVIÇO", "COZINHA"),
]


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
    wd = LARG * h * max(len(s), 1)
    x1 = {"ml": x, "mc": x - wd / 2, "mr": x - wd}[align]
    return (x1, y - h / 2, x1 + wd, y + h / 2)


def borda(ret, origem):
    """Ponto onde a reta origem->centro(ret) entra no retângulo."""
    cx, cy = (ret[0] + ret[2]) / 2, (ret[1] + ret[3]) / 2
    dx, dy = cx - origem[0], cy - origem[1]
    best = 1.0
    for t in ((ret[0] - origem[0]) / dx if dx else None, (ret[2] - origem[0]) / dx if dx else None,
              (ret[1] - origem[1]) / dy if dy else None, (ret[3] - origem[1]) / dy if dy else None):
        if t is None or not (0 < t < 1):
            continue
        x, y = origem[0] + dx * t, origem[1] + dy * t
        if ret[0] - 1e-6 <= x <= ret[2] + 1e-6 and ret[1] - 1e-6 <= y <= ret[3] + 1e-6:
            best = min(best, t)
    return (origem[0] + dx * best, origem[1] + dy * best)


def pontos_todos(pontos):
    return [pt for lst in pontos.values() for pt in lst]


def quad(p0, p2, bend, n=40):
    """Amostra da curva usada no desenho (mesma construção de Fiacao.curva)."""
    L = math.dist(p0, p2)
    nx, ny = -(p2[1] - p0[1]) / L, (p2[0] - p0[0]) / L
    pm = ((p0[0] + p2[0]) / 2 + nx * bend * L, (p0[1] + p2[1]) / 2 + ny * bend * L)
    c = (2 * pm[0] - (p0[0] + p2[0]) / 2, 2 * pm[1] - (p0[1] + p2[1]) / 2)
    return [((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * c[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * c[1] + t * t * p2[1])
            for t in (j / n for j in range(n + 1))]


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


def d_poli(P, Q, fora_de=()):
    """Menor distância entre duas polilinhas, ignorando trechos dentro das zonas (centro, raio)."""
    def ok(p):
        return all(math.dist(p, c) > r for c, r in fora_de)
    sp = [(a, b) for a, b in zip(P, P[1:]) if ok(a) and ok(b)]
    sq = [(a, b) for a, b in zip(Q, Q[1:]) if ok(a) and ok(b)]
    best = 1e9
    for a, b in sp:
        for c, d in sq:
            if min(a[0], b[0]) - best > max(c[0], d[0]) or min(c[0], d[0]) - best > max(a[0], b[0]):
                continue
            if min(a[1], b[1]) - best > max(c[1], d[1]) or min(c[1], d[1]) - best > max(a[1], b[1]):
                continue
            best = min(best, d_seg_seg(a, b, c, d))
    return best


def d_poli_ret(P, r):
    best = 1e9
    cantos = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    lados = list(zip(cantos, cantos[1:] + cantos[:1]))
    for a, b in zip(P, P[1:]):
        if seg_no_ret(a, b, r):
            return 0.0
        for c, d in lados:
            best = min(best, d_seg_seg(a, b, c, d))
    return best


class Fiacao:
    def __init__(self, doc, linhas):
        self.doc = doc
        self.d = Draw(doc)
        self.sec = {l["n"]: l["s"] for l in linhas}
        self.volt = {l["n"]: l["v"] for l in linhas}
        self.obst = []      # retângulos ocupados
        self.segs = []      # segmentos de curvas/portas
        self.segs_azul = {}  # id(curva azul) -> segmentos (traço de ligação não pode cruzar)
        self.segs_curva = {}  # id(curva) -> segmentos de TODO eletroduto (amarelo e azul)
        self.textos = []    # (retângulo, string) de tudo que escrevemos
        x0, y0 = cm(0, 0)
        x1, y1 = cm(8, 10)
        h = PAREDE / 2 + 4
        self.casa = (x0 + h, y0 + h, x1 - h, y1 - h)

    # ---------------------------------------------------------- limpeza
    def apagar(self):
        ms = self.doc.ModelSpace
        alvo = []
        for i in range(R(lambda: ms.Count)):
            e = R(ms.Item, i)
            lay = e.Layer
            if lay in (LAY, "ELETRODUTO PISO") or (lay == LAYT and e.ObjectName == "AcDbText"):
                alvo.append(e)
        for e in alvo:
            R(e.Delete)
        print(f"  apagadas {len(alvo)} entidades (eletrodutos, risquinhos e rótulos antigos)")

    # ---------------------------------------------------------- obstáculos fixos
    def ler_obstaculos(self):
        ms = self.doc.ModelSpace
        self.blocos = []
        self.rot_comodo = []
        for i in range(R(lambda: ms.Count)):
            e = R(ms.Item, i)
            on = e.ObjectName
            if on == "AcDbBlockReference" and e.Layer in ("PONTOS ELÉTRICOS", "QUADROS_E_CAIXAS"):
                (a, b, _), (c, d2, _) = e.GetBoundingBox()
                ret = (a, b, c, d2)
                info = info_bloco(self.doc, e)
                info["ret"] = ret
                self.blocos.append(info)
                self.obst.append(ret)
            elif on == "AcDbText" and e.Layer == "TEXTO":
                (a, b, _), (c, d2, _) = e.GetBoundingBox()
                s = e.TextString
                if comodo_de(((a + c) / 2, (b + d2) / 2)) and (
                        s in {n for n, _, _ in COMODOS} or s.startswith("A = ")):
                    p = e.TextAlignmentPoint
                    self.rot_comodo.append(dict(e=e, s=s, p=(p[0], p[1]), h=e.Height))
                else:
                    self.obst.append((a, b, c, d2))
        h = PAREDE / 2
        for y, x1, x2 in PAREDES_H:
            (a, b), (c, _) = cm(x1, y), cm(x2, y)
            self.obst.append((a - h, b - h, c + h, b + h))
        for x, y1, y2 in PAREDES_V:
            (a, b), (_, c) = cm(x, y1), cm(x, y2)
            self.obst.append((a - h, b - h, a + h, c + h))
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
            pts = [(hx + r * math.cos(math.radians(a0 + (a1 - a0) * j / 12)),
                    hy + r * math.sin(math.radians(a0 + (a1 - a0) * j / 12))) for j in range(13)]
            self.segs += list(zip(pts, pts[1:]))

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
            if any(seg_no_ret(p, q, rf) for p, q in self.segs):
                return False
        return True

    def escrever(self, s, x, y, h, align="mc", cor=AZUL_TXT):
        e = self.d.text(s, (x, y), h, LAYT, align=align)
        if cor:
            R(setattr, e, "color", cor)
        ret = tbox(s, x, y, h, align)
        self.textos.append((ret, s))
        self.obst.append(ret)
        return ret

    # ---------------------------------------------------------- eletrodutos
    @staticmethod
    def _centro(b):
        r = b["ret"]
        return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)

    def pontas(self, b0, b2, bend):
        """Pontas EXATAS nos símbolos (geometria real) para a curva b0 -> b2 com essa curvatura."""
        c2 = self._centro(b2)
        p0, _ = conexao(b0, c2)
        p2, _ = conexao(b2, p0)
        for _ in range(8):  # círculos: aponta a ponta para o meio da curva (converge)
            L = math.dist(p0, p2)
            nx, ny = -(p2[1] - p0[1]) / L, (p2[0] - p0[0]) / L
            pm = ((p0[0] + p2[0]) / 2 + nx * bend * L, (p0[1] + p2[1]) / 2 + ny * bend * L)
            p0, _ = conexao(b0, pm if bend else p2)
            p2, _ = conexao(b2, pm if bend else p0)
        return p0, p2

    def _cont(self, b):
        if "cont" not in b:
            b["cont"] = contorno(self.doc, b)
            b["anc"] = ancora(self.doc, b)
        return b["cont"]

    def geometria(self, b0, b2, bend, n=400):
        """Curva de âncora a âncora (centro da bola / ponta real da tomada / centro do QD),
        cortada onde SAI do contorno real de b0 e onde ENCOSTA pela 1ª vez no contorno real
        de b2: a ponta fica na borda e a linha não entra no símbolo."""
        c0, c2 = self._cont(b0), self._cont(b2)
        a0, a2 = b0["anc"], b2["anc"]
        L = math.dist(a0, a2)
        nx, ny = -(a2[1] - a0[1]) / L, (a2[0] - a0[0]) / L
        pm = ((a0[0] + a2[0]) / 2 + nx * bend * L, (a0[1] + a2[1]) / 2 + ny * bend * L)
        c = (2 * pm[0] - (a0[0] + a2[0]) / 2, 2 * pm[1] - (a0[1] + a2[1]) / 2)

        def B(t):
            return ((1 - t) ** 2 * a0[0] + 2 * t * (1 - t) * c[0] + t * t * a2[0],
                    (1 - t) ** 2 * a0[1] + 2 * t * (1 - t) * c[1] + t * t * a2[1])

        def dB(t):
            return (2 * (1 - t) * (c[0] - a0[0]) + 2 * t * (a2[0] - c[0]),
                    2 * (1 - t) * (c[1] - a0[1]) + 2 * t * (a2[1] - c[1]))
        pts = [B(k / n) for k in range(n + 1)]

        def toque(segs, ret, ini):
            r = (ret[0] - 2, ret[1] - 2, ret[2] + 2, ret[3] + 2)
            for i in range(ini, n):
                a, b = pts[i], pts[i + 1]
                if max(a[0], b[0]) < r[0] or min(a[0], b[0]) > r[2] or \
                        max(a[1], b[1]) < r[1] or min(a[1], b[1]) > r[3]:
                    continue
                hit = primeiro_toque([a, b], segs)
                if hit:
                    return (i + hit[1]) / n, hit[2], i
            return None
        sai = toque(c0, b0["ret"], 0)
        te, pe_, ie = sai if sai else (0.0, a0, 0)
        # entrada: 1º toque no contorno do destino, depois de sair da origem
        ent = toque(c2, b2["ret"], min(ie + 1, n - 1))
        tn, pn = (ent[0], ent[1]) if ent else (1.0, a2)
        # 9 pontos de ajuste sobre a curva planejada: a spline desenhada coincide com ela
        fit = [pe_] + [B(te + (tn - te) * k / 8) for k in range(1, 8)] + [pn]
        return dict(fit=fit, t0=dB(te), t1=dB(tn),
                    amostra=[B(te + (tn - te) * k / 40) for k in range(41)],
                    B=lambda t: B(te + (tn - te) * t))

    def ligar(self, b0, b2, bend, cor):
        """Eletroduto de b0 até b2: encosta na borda real dos dois símbolos e para ali."""
        g = self.geometria(b0, b2, bend)
        flat = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8,
                       [v for p in g["fit"] for v in (p[0], p[1], 0.0)])
        e = R(self.d.ms.AddSpline, flat, P(*g["t0"]), P(*g["t1"]))
        R(setattr, e, "Layer", LAY)
        R(setattr, e, "color", cor)
        am = g["amostra"]
        segs = list(zip(am, am[1:]))
        self.segs += segs
        self.segs_curva[id(g["B"])] = segs
        return g["B"]

    @staticmethod
    def _raio(b):
        r = b["ret"]
        return (r[2] - r[0]) / 2

    def planejar(self, qd, luzes, pontos, evitar=(), reservas=()):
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
                tom = [pt for pt in caixas[hub] if pt["tipo"] == "T"]
                mv = min(tom, key=lambda pt: math.dist(pt["p"], sec["p"]))
                caixas[hub].remove(mv)
                caixas.setdefault((sec["p"], "sec"), []).append(mv)
                sec.setdefault("filhos", []).append(mv)
                avisos.append(f"{nome}: bola central teria {len(caixas[hub]) + 1 + bocas_tronco[nome]}"
                              f" bocas -> a tomada do circuito {mv['c']} passa a sair da outra "
                              f"luminária do cômodo ({sec['letra']}, {sec['pot']})")
        # --- direções dos ramais em cada bola (para o azul chegar por outro ângulo)
        dirs = {}
        for hub, pts in caixas.items():
            bkey = id(luz_b[hub]) if hub in luz_b else id(next(
                p for p in pontos_todos(pontos) if p["tipo"] == "L" and p["p"] == hub[0])["b"])
            for pt in pts:
                c = self._centro(luz_b[hub]) if hub in luz_b else hub[0]
                dirs.setdefault(bkey, []).append(math.atan2(pt["p"][1] - c[1], pt["p"][0] - c[0]))

        def angulo_ok(curva, b):
            if b["nome"] != "ADCE_LINCT":
                return True
            c, r = self._centro(b), self._raio(b)
            q = next((p for p in curva if math.dist(p, c) > r + 18), curva[len(curva) // 2])
            a = math.atan2(q[1] - c[1], q[0] - c[0])
            return all(abs((a - d + math.pi) % (2 * math.pi) - math.pi) > math.radians(20)
                       for d in dirs.get(id(b), []))

        # --- 1) tronco azul: curvatura com folga de blocos, de outros troncos e dos ramais
        BENDS_AZ = [0.10, -0.10, 0.16, -0.16, 0.22, -0.22, 0.28, -0.28, 0.34, -0.34,
                    0.42, -0.42, 0.50, -0.50, 0.60, -0.60]
        azuis = []
        for t in trechos:
            melhor = None
            for bend in BENDS_AZ:
                cv = self.geometria(t["b0"], t["b2"], bend)["amostra"]
                viol = 0
                motivos = []
                for b in self.blocos:
                    if b is t["b0"] or b is t["b2"]:
                        continue
                    if d_poli_ret(cv, b["ret"]) < 6:
                        viol += 1
                        motivos.append(f"a {d_poli_ret(cv, b['ret']):.1f} cm do símbolo "
                                       f"{b['nome']} em {comodo_de(self._centro(b))}")
                for a in azuis:
                    zonas = [(self._centro(b), self._raio(b) + 4) for b in (t["b0"], t["b2"])
                             if b is a["b0"] or b is a["b2"]]
                    if d_poli(cv, a["cv"], zonas) < 10:
                        viol += 1
                for r in reservas:    # espaço reservado aos nomes dos cômodos
                    if d_poli_ret(cv, r) < 4:
                        viol += 1
                        motivos.append("perto do nome de um cômodo")
                for path in evitar:   # alimentador tracejado (perto do QD fica de fora)
                    if d_poli(cv, path, [(self._centro(qd), 22)]) < 8:
                        viol += 1
                if not angulo_ok(cv, t["b0"]):
                    viol += 1
                    motivos.append("sai da bola de origem muito perto de um ramal (< 20°)")
                if not angulo_ok(list(reversed(cv)), t["b2"]):
                    viol += 1
                    motivos.append("chega na bola muito perto de um ramal (< 20°)")
                if melhor is None or viol < melhor[0]:
                    melhor = (viol, bend, cv, motivos)
                if viol == 0:
                    break
            t.update(bend=melhor[1], cv=melhor[2], viol=melhor[0], motivos=melhor[3])
            azuis.append(t)
        # --- 2) ramais amarelos: curvatura longe do azul (folga 5) e de outros pontos
        BENDS_AM = [0.10, 0.17, 0.24, 0.31, 0.06, 0.38, 0.45, 0.52]
        amarelos = []
        for hub, pts in caixas.items():
            if hub in luz_b:
                bh = luz_b[hub]
            else:
                bh = next(p for p in pontos_todos(pontos) if p["tipo"] == "L" and p["p"] == hub[0])["b"]
            ch = self._centro(bh)
            pts = sorted(pts, key=lambda pt: math.atan2(pt["p"][1] - ch[1], pt["p"][0] - ch[0]))
            for i, pt in enumerate(pts):
                sinal = 1 if i % 2 else -1
                melhor = None
                for k, bmag in enumerate(BENDS_AM * 2):
                    bend = bmag * (sinal if k < len(BENDS_AM) else -sinal)
                    cv = self.geometria(bh, pt["b"], bend)["amostra"]
                    viol = 0
                    for a in azuis:
                        zonas = [(self._centro(b), self._raio(b) + 3) for b in (bh, pt["b"])
                                 if b is a["b0"] or b is a["b2"]]
                        if d_poli(cv, a["cv"], zonas) < 5:
                            viol += 3
                    for b in self.blocos:
                        if b is bh or b is pt["b"]:
                            continue
                        if d_poli_ret(cv, b["ret"]) < 2:
                            viol += 1
                    for r in reservas:   # desvia por fora do nome do cômodo
                        if d_poli_ret(cv, r) < 4:
                            viol += 2
                    m = cv[len(cv) // 2]
                    dpar = min([abs(m[1] - cm(0, y)[1]) for y, x1, x2 in PAREDES_H
                                if cm(x1, 0)[0] <= m[0] <= cm(x2, 0)[0]] +
                               [abs(m[0] - cm(x, 0)[0]) for x, y1, y2 in PAREDES_V
                                if cm(0, y1)[1] <= m[1] <= cm(0, y2)[1]])
                    viol += dpar < 25
                    if melhor is None or viol < melhor[0]:
                        melhor = (viol, bend, cv)
                    if viol == 0:
                        break
                amarelos.append(dict(b0=bh, pt=pt, bend=melhor[1], cv=melhor[2], viol=melhor[0]))
        # --- 3) bocas por bola
        bocas = {}
        for c in azuis + amarelos:
            for b in (c["b0"], c.get("b2") or c["pt"]["b"]):
                if b["nome"] == "ADCE_LINCT":
                    bocas[id(b)] = bocas.get(id(b), 0) + 1
        return azuis, amarelos, bocas, avisos

    def poligonal(self, pts, cor, linetype):
        """Eletroduto reto com quinas de 90° (subterrâneo). Devolve B(t) ao longo do trajeto."""
        pl = self.d.pline(pts, LAY)
        R(setattr, pl, "color", cor)
        R(setattr, pl, "Linetype", linetype)
        segs = list(zip(pts, pts[1:]))
        self.segs += segs
        comp = [math.dist(a, b) for a, b in segs]
        total = sum(comp)

        def B(t):
            s = t * total
            for (a, b), c in zip(segs, comp):
                if s <= c or (a, b) == segs[-1]:
                    k = min(s / c, 1.0) if c else 0
                    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
                s -= c
        return B

    def curva(self, p0, p2, bend, cor, linetype=None):
        L = math.dist(p0, p2)
        nx, ny = -(p2[1] - p0[1]) / L, (p2[0] - p0[0]) / L
        pm = ((p0[0] + p2[0]) / 2 + nx * bend * L, (p0[1] + p2[1]) / 2 + ny * bend * L)
        c = (2 * pm[0] - (p0[0] + p2[0]) / 2, 2 * pm[1] - (p0[1] + p2[1]) / 2)
        fit = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8,
                      [p0[0], p0[1], 0.0, pm[0], pm[1], 0.0, p2[0], p2[1], 0.0])
        t0 = P(2 * (c[0] - p0[0]), 2 * (c[1] - p0[1]))
        t1 = P(2 * (p2[0] - c[0]), 2 * (p2[1] - c[1]))
        e = R(self.d.ms.AddSpline, fit, t0, t1)
        R(setattr, e, "Layer", LAY)
        R(setattr, e, "color", cor)
        if linetype:
            R(setattr, e, "Linetype", linetype)

        def B(t):
            return ((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * c[0] + t * t * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * c[1] + t * t * p2[1])
        amostra = [B(j / 24) for j in range(25)]
        self.segs += list(zip(amostra, amostra[1:]))
        return B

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
        itens, largura, rel, rets = self._layout(clusters)
        for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8, 0.12, 0.88):
            cp = B(t)
            q = B(min(t + 0.02, 1))
            p_ = B(max(t - 0.02, 0))
            L = math.dist(p_, q) or 1
            nx, ny = -(q[1] - p_[1]) / L, (q[0] - p_[0]) / L
            for dist in (9, 14, 20, 28, 38, 50, 65, 80):
                for sg in (1, -1):
                    bx, by = cp[0] + sg * nx * dist, cp[1] + sg * ny * dist
                    for lado in (1, -1):        # base para a direita ou esquerda do ponto
                        ox = bx if lado > 0 else bx - largura
                        ret = (ox + rel[0], by + rel[1], ox + rel[2], by + rel[3])
                        ponta = (bx, by)
                        if not self.livre(ret, dentro_de):
                            continue
                        lider = (cp, ponta)
                        if any(seg_no_ret(cp, ponta, o) for o, _ in self.textos):
                            continue
                        # raminho reto: não cruza nem encosta em NENHUM outro eletroduto
                        if any(d_seg_seg(cp, ponta, p, q) < 1.0
                               for k, sg in self.segs_curva.items() if k != dono for p, q in sg):
                            continue
                        self._desenhar_grupo(itens, largura, ox, by, lider)
                        self.obst.append(ret)
                        for r in rets:
                            self.textos.append(((ox + r[0], by + r[1], ox + r[2], by + r[3]), "grp"))
                        return True
        self.falhas += 1
        print(f"  ! sem lugar livre para o grupo {[c[0] for c in clusters]}")
        return False

    def _desenhar_grupo(self, itens, largura, ox, oy, lider):
        def ln(x1, y1, x2, y2):
            e = self.d.line((ox + x1, oy + y1), (ox + x2, oy + y2), LAY)
            R(setattr, e, "color", AMARELO)
        e = self.d.line(lider[0], lider[1], LAY)
        R(setattr, e, "color", AMARELO)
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
        fim_num = xs[0] + LARG * H_NUM * len(num) + 0.6 if num else -1e9
        return max(xr - LARG * H_LET / 2, fim_num)

    def _txt(self, s, x, y, h):
        e = self.d.text(s, (x, y), h, LAYT, align="ml")
        R(setattr, e, "color", AZUL_TXT)

    def fios(self, c):
        """Condutores de um circuito no trecho: 127 V F N T; 220 V F F T."""
        return ["F", "F", "T"] if self.volt[c] == 220 else ["F", "N", "T"]

    def cl(self, c, ticks=None, letra=None):
        return (str(c), f"#{pe.bit(self.sec[c])}", ticks or self.fios(c), letra)

    # ---------------------------------------------------------- rótulos dos pontos
    def rotulo_perto(self, ret_bloco, linhas_txt, normal):
        """Coloca um rótulo (1 ou 2 linhas) encostado no bloco, do lado de fora."""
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
        for extra in (0, 8, 16, 24, 32):
            for x, y in cand:
                x += nx * extra
                y += ny * extra
                rets = []
                yy = y
                for s, h in linhas_txt:
                    rets.append(tbox(s, x, yy, h, "mc"))
                    yy -= h / 2 + 1.5 + (linhas_txt[1][1] / 2 if len(linhas_txt) > 1 else 0)
                tudo = (min(r[0] for r in rets), min(r[1] for r in rets),
                        max(r[2] for r in rets), max(r[3] for r in rets))
                if self.livre(tudo):
                    yy = y
                    for s, h in linhas_txt:
                        self.escrever(s, x, yy, h)
                        yy -= h / 2 + 1.5 + (linhas_txt[1][1] / 2 if len(linhas_txt) > 1 else 0)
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
            dy = n["p"][1] - a["p"][1]
            x0, y0 = cm(0, 0)
            xs = [x0 + v[0] * 100 for v in poly]
            ys = [y0 + v[1] * 100 for v in poly]
            grade = [(x, y) for x in range(int(min(xs)), int(max(xs)), 10)
                     for y in range(int(min(ys)), int(max(ys)), 10)]
            grade.sort(key=lambda q: math.dist(q, n["p"]))
            # largura REAL dos dois textos (medida no AutoCAD), não estimada
            # caixa REAL (acentos, til, cedilha) relativa ao ponto de alinhamento, por unidade de altura
            def rel(t):
                mn, mx = t["e"].GetBoundingBox()
                p = t["e"].TextAlignmentPoint
                return [(mn[0] - p[0]) / t["h"], (mn[1] - p[1]) / t["h"],
                        (mx[0] - p[0]) / t["h"], (mx[1] - p[1]) / t["h"]]
            wn, wa = rel(n), rel(a)

            def caixa_txt(x, y, r, h):
                return (x + r[0] * h - 1.0, y + r[1] * h - 1.0, x + r[2] * h + 1.0, y + r[3] * h + 1.0)
            # previstos = linhas retas por onde os eletrodutos vão passar (bola -> pontos, troncos)
            def folga_prev(r):
                if not previstos:
                    return 1e9
                return min(d_poli_ret([p, q], r) for p, q in previstos)

            # tamanho original primeiro; reduz só se o nome não couber no cômodo. Exige folga
            # de 18 cm dos eletrodutos previstos; sem isso, escolhe o lugar de MAIOR folga.
            cands = []
            for esc in (1.0, 0.8, 0.67, 0.55, 0.45):
                # alturas ORIGINAIS da planta (nome 18, área 10, distância 26)
                hn, ha = 18.0 * esc, 10.0 * esc
                dyy = max(26.0 * esc, (hn + ha) / 2 + 6.0)   # nome e área nunca se encostam
                for x, y in grade:
                    r1 = caixa_txt(x, y, wn, hn)
                    r2 = caixa_txt(x, y - dyy, wa, ha)
                    tudo = (min(r1[0], r2[0]), min(r1[1], r2[1]), max(r1[2], r2[2]), max(r1[3], r2[3]))
                    cantos = [(tudo[0], tudo[1]), (tudo[2], tudo[1]), (tudo[0], tudo[3]),
                              (tudo[2], tudo[3])]
                    # aqui ainda não há eletrodutos; o arco da porta pode ficar sob o nome
                    if not all(comodo_de(c) == nome for c in cantos) or \
                            not self.livre(tudo, curvas=False):
                        continue
                    fg = folga_prev(tudo)
                    cands.append((esc, x, y, r1, r2, tudo, fg, hn, ha, dyy))
                    if fg >= 18:
                        break
                if cands and cands[-1][6] >= 18:
                    break
            escolha = None
            if cands:
                boas = [c for c in cands if c[6] >= 18]
                escolha = boas[0] if boas else max(cands, key=lambda c: (c[6], c[0]))
            achou = escolha is not None
            if achou:
                esc, x, y, r1, r2, tudo, fg, hn, ha, dyy = escolha
                if True:
                    mudou_h = abs(n["h"] - hn) > 1e-6 or abs(a["h"] - ha) > 1e-6
                    if mudou_h:
                        R(setattr, n["e"], "Height", hn)
                        R(setattr, a["e"], "Height", ha)
                    if esc != 1.0:
                        print(f"  {nome}: altura do nome {hn:.1f} (original 18; cômodo estreito)")
                    if math.dist((x, y), n["p"]) > 0.5 or mudou_h:
                        R(setattr, n["e"], "TextAlignmentPoint", P(x, y))
                        R(setattr, a["e"], "TextAlignmentPoint", P(x, y - dyy))
                        movidos += 1
                    self.obst += [r1, r2]
                    self.textos += [(r1, nome), (r2, a["s"])]
                    reservas.append(tudo)
                    if fg < 18:
                        print(f"  {nome}: folga até os eletrodutos previstos {fg:.0f} cm")
            if not achou:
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
        for par, k, pos, letra, circ in pe.INTERRUPTORES:
            p = pe.face(par, k, pos)
            pontos[comodo_de(p)].append(dict(tipo="S", p=p, c=circ, letra=letra, par=par,
                                             b=self.bloco_em(p)))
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
        # nomes dos cômodos ANTES dos eletrodutos: o espaço deles fica reservado e as curvas
        # desviam por fora
        previstos = []
        for nome, hub in HUBS.items():
            ch = self._centro(luzes[hub]["b"])
            previstos += [(ch, self._centro(pt["b"])) for pt in pontos[nome]]
        for cad in CADEIAS:
            ant = self._centro(qd)
            for nome in cad:
                ch = self._centro(luzes[HUBS[nome]]["b"])
                previstos.append((ant, ch))
                ant = ch
        reservas = self.mover_rotulos_comodos(previstos)
        plan_az, plan_am, bocas, avisos = self.planejar(qd, luzes, pontos, reservas=reservas)
        for a in avisos:
            print("  limite de 8 bocas:", a)
        # 1) AZUL CONTÍNUA (tronco encadeado, spline curvo)
        azuis = []
        for t in plan_az:
            B = self.ligar(t["b0"], t["b2"], t["bend"], AZUL)
            self.segs_azul[id(B)] = self.segs[-40:]
            circs = sorted(set().union(*(circs_de(n) for n in t["cad"][t["i"]:])))
            azuis.append((B, circs, t["trecho"]))
            print(f"  tronco {t['trecho']:<34} curvatura {t['bend']:+.2f}  {circs}"
                  + (f"  ! {t['viol']} conflito(s): {'; '.join(t['motivos'])}" if t["viol"] else ""))
        # 2) AMARELA EM ARCO (spline curvo): bola -> tomadas/interruptores/luminária extra
        amarelos = []
        for y in plan_am:
            B = self.ligar(y["b0"], y["pt"]["b"], y["bend"], AMARELO)
            amarelos.append((B, y["pt"], comodo_de(y["pt"]["p"])))
            if y["viol"]:
                print(f"  ! ramal do circuito {y['pt']['c']} ({comodo_de(y['pt']['p'])}): "
                      f"{y['viol']} conflito(s) sem solução")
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

        # 3) numeração das luminárias (dentro do círculo)
        for lz in luzes.values():
            r0 = lz["b"]["ret"]
            cx, cy = (r0[0] + r0[2]) / 2, (r0[1] + r0[3]) / 2
            rr = (r0[2] - r0[0]) / 2
            self.escrever(str(lz["c"]), cx - rr * 0.42, cy + rr * 0.40, 5.4, cor=None)
            self.escrever(lz["letra"], cx + rr * 0.42, cy + rr * 0.40, 5.4, cor=None)
            self.escrever(lz["pot"], cx, cy - rr * 0.45, 5.4, cor=None)
        # grupos dos eletrodutos azuis primeiro (são os maiores)
        for B, circs, nome in azuis:
            self.grupo(B, [self.cl(c) for c in circs], dono=id(B))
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
                    self.rotulo_perto(pt["b"]["ret"], [(f"{pt['c']} {pt['letra']}", 5.4)],
                                      normal[pt["par"]])
        self.rotulo_perto(qd["ret"], [("QD", 9.6)], (-1, 0))
        # nota do alimentador abaixo do título da planta (perto do QD não há espaço livre)
        nota = "ALIMENTADOR DO QD: 3#25(16) mm² (2F+N+T) - VEM DO MEDIDOR (POSIÇÃO A DEFINIR)"
        xn, yn = cm(4, 0)[0], cm(0, 0)[1] - 205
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
                self.grupo(B, [self.cl(pt["c"], ["F", "R"], pt["letra"])], dono=id(B))
            else:  # luminária comandada pelo mesmo interruptor (+ circuitos que seguem dela)
                extra = sorted({f["c"] for f in pt.get("filhos", [])} - {pt["c"]})
                self.grupo(B, [self.cl(pt["c"], ["N", "R", "T"], pt["letra"])] +
                           [self.cl(c) for c in extra], dono=id(B))

        # 6) conferência final: nenhum texto sobre outro texto
        sobre = [(a[1], b[1]) for i, a in enumerate(self.textos) for b in self.textos[i + 1:]
                 if sobrepoe(a[0], b[0], 0.0)]
        print(f"  textos: {len(self.textos)}  |  sobreposições texto x texto: {len(sobre)}  |  "
              f"itens sem lugar livre: {self.falhas}" + (f"  {sobre}" if sobre else ""))
        return len(sobre), self.falhas


def redesenhar(doc, linhas, apagar=True):
    f = Fiacao(doc, linhas)
    if apagar:
        f.apagar()
    return f.desenhar()
