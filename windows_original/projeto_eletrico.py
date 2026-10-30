"""Etapa 4 — projeto elétrico da casa teste, seguindo o CLAUDE.md.

Premissas (confirmadas com o usuário / tiradas do CLAUDE.md):
- Cargas mínimas de iluminação e TUG pela NBR 5410 (9.5.2).
- TUEs: chuveiro 5400 W/220 V, máquina de lavar 600 W/127 V (TUE exclusiva),
  ar-condicionado 12000 BTU / 1690 W/220 V em cada quarto.
- Alimentação 2F + N + T, 220/127 V.
- Dimensionamento IFES: I_P < I_D < I_C, com I_C = Iz(tabela) x FCA x FCT,
  FCA = 0,70 e FCT = 0,94 (os mesmos do CLAUDE.md: 24 x 0,70 x 0,94 = 15,79 A).
- Chuveiro: 2#10, disjuntor 32 A 2P (definido pelo usuário em 03/10/2026),
  I_C calculado como os demais: 57 x 0,70 x 0,94 = 37,51 A.
- Eletrodutos traçados com no máximo 3 circuitos por trecho (justifica o FCA 0,70).
- Capacidade dos condutores: NBR 5410 tab. 36, método B1, 2 condutores carregados.
"""
import csv
import math
import sys

import win32com.client as w

from casa_layout import OUT, PAREDE, Draw, P, R, br, cm, find_doc

FCA, FCT = 0.70, 0.94
# CLAUDE.md: FCA padrão 0,70; banheiro 0,60. C2 (iluminação que passa pelo banheiro) segue o
# precedente do circuito 17 do AVA3 (1,5 mm² / 10 A), ou seja, FCA 0,70.
FCA_CIRC = {9: 0.60, 10: 0.60}
IZ_B1 = {1.5: 17.5, 2.5: 24.0, 4.0: 32.0, 6.0: 41.0, 10.0: 57.0, 16.0: 76.0, 25.0: 101.0}
DISJ = [10, 16, 20, 25, 32, 40, 50, 63, 70, 80, 100]

# ------------------------------------------------------------------ circuitos
# n, tipo, ambiente (local exato), potência W, tensão V, fase(s), seção mínima
CIRCUITOS = [
    (1, "Iluminação", "Sala, Cozinha e Área de Serviço", 540, 127, "A", 1.5),
    (2, "Iluminação", "Quartos 1 e 2, Banheiro e Circulação", 580, 127, "B", 1.5),
    (3, "TUG's", "Sala e Circulação", 900, 127, "A", 2.5),
    (4, "TUG's", "Quartos 1 e 2", 600, 127, "A", 2.5),
    (5, "TUG's", "Cozinha (bancada)", 1200, 127, "A", 2.5),
    (6, "TUG's", "Cozinha", 700, 127, "B", 2.5),
    (7, "TUG's", "Área de Serviço", 1200, 127, "B", 2.5),
    (8, "TUG's", "Área de Serviço", 600, 127, "A", 2.5),
    (9, "TUG's", "Banheiro", 600, 127, "B", 2.5),
    (10, "TUE", "Chuveiro Elétrico - Banheiro", 5400, 220, "AB", 10.0),
    (11, "TUE", "Máquina de Lavar - Área de Serviço", 600, 127, "B", 2.5),
    (12, "TUE", "Ar-Condicionado 12000 BTU - Quarto 1", 1690, 220, "AB", 2.5),
    (13, "TUE", "Ar-Condicionado 12000 BTU - Quarto 2", 1690, 220, "AB", 2.5),
]
# fio e disjuntor definidos pelo usuário (I_C calculado normalmente)
FIXOS = {10: dict(secao=10.0, disj=32)}


def dimensionar(n, pot, v, smin):
    """CLAUDE.md: I_C = I_0 x FCA x FCT; I_P < I_D < I_C; sem disjuntor < 10 A."""
    ip = pot / v
    fca = FCA_CIRC.get(n, FCA)
    if n in FIXOS:
        f = FIXOS[n]
        return ip, f["secao"], f["disj"], IZ_B1[f["secao"]] * fca * FCT
    for s in sorted(IZ_B1):
        if s < smin:
            continue
        ic = IZ_B1[s] * fca * FCT
        for d in DISJ:
            if ip < d < ic:
                return ip, s, d, ic
    raise ValueError(f"circuito {n}: nenhuma combinação atende I_P < I_D < I_C")


def calcular():
    linhas = []
    fa = fb = 0.0
    ia = ib = 0.0
    for n, tipo, amb, pot, v, fase, smin in CIRCUITOS:
        ip, s, d, ic = dimensionar(n, pot, v, smin)
        ok = ip < d < ic
        if fase == "AB":
            pa = pb = pot / 2
            ia += ip
            ib += ip
        elif fase == "A":
            pa, pb = pot, 0
            ia += ip
        else:
            pa, pb = 0, pot
            ib += ip
        fa += pa
        fb += pb
        linhas.append(dict(n=n, tipo=tipo, amb=amb, pot=pot, v=v, fase=fase, ip=ip, s=s, d=d,
                           ic=ic, ok=ok, pa=pa, pb=pb, polos="2P" if v == 220 else "1P"))
    # disjuntor geral / alimentador: sem fator de demanda (carga instalada), circuito único no
    # eletroduto de entrada -> FCA 1,0; FCT 0,94
    ipg = max(ia, ib)
    geral = None
    for s in sorted(IZ_B1):
        icg = IZ_B1[s] * 1.0 * FCT
        for d in DISJ:
            if ipg < d < icg:
                geral = dict(ip=ipg, s=s, d=d, ic=icg)
                break
        if geral:
            break
    terra = {25.0: 16.0}.get(geral["s"], geral["s"] if geral["s"] <= 16 else geral["s"] / 2)
    geral["terra"] = terra
    return linhas, dict(total=fa + fb, a=fa, b=fb, ia=ia, ib=ib), geral


def bit(s):
    """Bitola no padrão do AVA3: 1,5 / 2,5 / 6,0 / 10 / 16."""
    return br(s, 1) if s < 10 else br(s, 0)


def fio(l):
    return f"2#{bit(l['s'])}"


# ------------------------------------------------------------------ pontos na planta
# (cômodo, parede L/R/B/T da face interna, coordenada da parede (m), posição ao longo (m))
# tipos: TB (TUG baixa 0,30), TM (TUG média 1,30), TA (TUE alta 2,00 220V)
TOMADAS = [
    # sala (x 0-4, y 0-5)
    ("TB", "L", 0, 1.5, 3, "100W"), ("TB", "L", 0, 3.8, 3, "100W"),
    ("TB", "T", 5, 1.0, 3, "100W"), ("TB", "R", 4, 3.8, 3, "100W"),
    # circulação
    ("TB", "T", 7, 0.8, 3, "100W"), ("TB", "T", 7, 3.6, 3, "100W"),
    ("TB", "L", 0, 6.0, 3, "100W"), ("TB", "B", 5, 1.2, 3, "100W"),
    ("TB", "L", 4, 4.0, 3, "100W"),
    # quartos (x 0-3 / 3-6, y 7-10)
    # as das paredes x=3 e x=6 ficam em y=9,1 para não cruzar o tronco azul Banheiro->Q2->Q1 (y=8,5)
    ("TB", "L", 0, 8.5, 4, "100W"), ("TB", "T", 10, 1.5, 4, "100W"), ("TB", "R", 3, 9.1, 4, "100W"),
    ("TB", "L", 3, 9.1, 4, "100W"), ("TB", "T", 10, 4.5, 4, "100W"), ("TB", "R", 6, 9.1, 4, "100W"),
    # cozinha (x 4-8, y 0-3)
    ("TM", "B", 0, 5.5, 5, "600W"), ("TM", "B", 0, 7.0, 5, "600W"),
    ("TM", "R", 8, 1.5, 6, "600W"), ("TM", "L", 4, 2.5, 6, "100W"),
    # área de serviço (x 6-8, y 3-6)
    ("TM", "L", 6, 4.0, 7, "600W"), ("TM", "L", 6, 5.3, 7, "600W"), ("TM", "T", 6, 7.0, 8, "600W"),
    ("TM", "R", 8, 5.5, 11, "600W"),        # máquina de lavar (TUE)
    # banheiro (x 6-8, y 7-10)
    ("TM", "L", 6, 8.0, 9, "600W"),
    ("TA", "R", 8, 9.5, 10, "5400W"),       # chuveiro
    # ar-condicionado
    ("TA", "T", 10, 2.5, 12, "AR 12000 BTU"),
    ("TA", "T", 10, 3.5, 13, "AR 12000 BTU"),
]
# luminárias: (x, y) m, potência, circuito, comando
LUZES = [
    (2.0, 1.4, "140W", 1, "a"), (2.0, 3.6, "140W", 1, "a"),   # sala (280 VA)
    (6.0, 1.5, "160W", 1, "b"),                               # cozinha
    (7.0, 4.5, "100W", 1, "c"),                               # área de serviço
    (2.0, 6.0, "140W", 2, "d"), (5.0, 4.6, "140W", 2, "d"),   # circulação (280 VA)
    (1.5, 8.5, "100W", 2, "e"), (4.5, 8.5, "100W", 2, "f"),   # quartos
    (7.0, 8.5, "100W", 2, "g"),                               # banheiro
]
# interruptores: (parede, coord da parede, posição, comando, circuito)
INTERRUPTORES = [
    ("B", 0, 1.3, "a", 1), ("L", 4, 2.15, "b", 1), ("B", 3, 6.3, "c", 1),
    ("B", 5, 2.35, "d", 2), ("B", 7, 1.55, "e", 2), ("B", 7, 4.55, "f", 2), ("B", 7, 7.6, "g", 2),
]
ROT = {"L": 0, "B": 90, "R": 180, "T": 270}
NORMAL = {"L": (1, 0), "B": (0, 1), "R": (-1, 0), "T": (0, -1)}


def face(par, k, pos):
    """Ponto (cm) na face interna da parede."""
    h = PAREDE / 2 / 100
    if par in ("L", "R"):
        x = k + (h if par == "L" else -h)
        return cm(x, pos)
    y = k + (h if par == "B" else -h)
    return cm(pos, y)


def desenhar_pontos(d):
    blk = {"TB": "ADCE_TB_2P", "TM": "ADCE_TM_2P", "TA": "ADCE_TA_2PT"}
    for tipo, par, k, pos, circ, rot in TOMADAS:
        x, y = face(par, k, pos)
        d.block(blk[tipo], (x, y), 81, ROT[par], "PONTOS ELÉTRICOS")
        nx, ny = NORMAL[par]
        tx, ty = x + nx * 30, y + ny * 30
        d.text(str(circ), (tx, ty), 9.6, "TEXTO ELETRICO")
        if rot != "100W":
            # texto da carga ao lado do número do circuito
            ox, oy = (0, -14) if par in ("L", "R") else (22, 0)
            d.text(rot, (tx + ox + (nx * 10 if rot.startswith("AR") else 0),
                         ty + oy), 5.4, "TEXTO ELETRICO")
    for xm, ym, pot, circ, cmd in LUZES:
        x, y = cm(xm, ym)
        d.block("ADCE_LINCT", (x, y), 71.144, 0, "PONTOS ELÉTRICOS")
        d.text(pot, (x, y + 20), 5.4, "TEXTO ELETRICO")
        d.text(str(circ), (x - 12, y - 20), 5.4, "TEXTO ELETRICO")
        d.text(cmd, (x + 12, y - 20), 5.4, "TEXTO ELETRICO")
    for par, k, pos, cmd, circ in INTERRUPTORES:
        x, y = face(par, k, pos)
        # girado conforme a parede: o círculo encosta na face e fica todo dentro do cômodo
        d.block("ADCE_INTS1", (x, y), 81, ROT[par], "PONTOS ELÉTRICOS")
        nx, ny = NORMAL[par]
        d.text(cmd, (x + nx * 16 + 8, y + ny * 16), 5.4, "TEXTO ELETRICO")
    # quadro de distribuição na circulação (parede x = 6, face voltada para -x)
    x, y = face("R", 6, 5.4)
    d.block("Adce_QDG-E", (x, y), 54, 90, "QUADROS_E_CAIXAS")
    d.text("QD", (x - 30, y), 9.6, "TEXTO ELETRICO")
    print(f"  pontos: {len(TOMADAS)} tomadas, {len(LUZES)} luminárias, "
          f"{len(INTERRUPTORES)} interruptores, 1 quadro")


# ------------------------------------------------------------------ quadro de cargas
COLS = [  # título linha 1, linha 2, largura
    ("CIRCUITO", "N%%D", 32), ("TIPO", "", 42), ("POTÊNCIA", "WATTS", 36), ("TENSÃO", "(V)", 28),
    ("I_P", "(A)", 30), ("CONDUTOR", "(mm2)", 38), ("TERRA", "(mm2)", 28), ("DISJUNT.", "(A)", 34),
    ("I_C", "(A)", 30), ("I_P < I_D < I_C", "", 70), ("FASE", "A", 30), ("WATTS", "B", 30),
    ("ESPECIFICAÇÕES", "", 168),
]
X0, Y0 = 1349.4, 1652.1      # mesmo canto do quadro no AVA3 (deslocado)
LADO, HR = 41.6, 15.6        # coluna lateral "QD" e altura das linhas (iguais ao AVA3)


def desenhar_quadro(d, linhas, tot, geral):
    xs = [X0, X0 + LADO]
    for _, _, wd in COLS:
        xs.append(xs[-1] + wd)
    xr = xs[-1]
    nlin = len(linhas)
    y_head = Y0 - 3 * HR                       # fim do cabeçalho (2 linhas de título + 1)
    y_tot = y_head - nlin * HR
    y_bot = y_tot - 2 * HR
    # bordas e linhas
    d.line((X0, Y0), (xr, Y0), "ELAUX02")
    d.line((X0, y_bot), (xr, y_bot), "ELAUX02")
    d.line((X0, Y0), (X0, y_bot), "ELAUX02")
    d.line((xs[1], Y0), (xs[1], y_bot), "ELAUX02")
    d.line((xs[1], y_head), (xr, y_head), "ELAUX02")
    for i in range(1, nlin + 2):
        d.line((xs[1], y_head - i * HR), (xr, y_head - i * HR), "ELAUX00")
    ia, ib = xs[11], xs[13]                    # colunas de fase A/B
    for x in xs[2:]:
        # a divisória entre A e B começa abaixo do título "FASE WATTS"
        d.line((x, Y0 - 1.5 * HR if x == xs[12] else Y0), (x, y_bot), "ELAUX01")
    d.line((ia, Y0 - 1.5 * HR), (ib, Y0 - 1.5 * HR), "ELAUX01")
    # cabeçalho
    for i, (t1, t2, _) in enumerate(COLS):
        xc = (xs[i + 1] + xs[i + 2]) / 2
        if i in (10, 11):
            continue
        d.text(t1, (xc, Y0 - (HR if t2 else 1.5 * HR)), 4.5, "ELTEX00")
        if t2:
            d.text(t2, (xc, Y0 - 2 * HR), 4.5, "ELTEX00")
    d.text("FASE", ((ia + ib) / 2, Y0 - 0.75 * HR), 4.5, "ELTEX00")
    d.text("WATTS", ((ia + ib) / 2, Y0 - 1.15 * HR - 2), 3.5, "ELTEX00")
    d.text("A", ((xs[11] + xs[12]) / 2, Y0 - 2.4 * HR), 4.5, "ELTEX00")
    d.text("B", ((xs[12] + xs[13]) / 2, Y0 - 2.4 * HR), 4.5, "ELTEX00")
    d.text("QD - CASA TESTE", ((X0 + xs[1]) / 2, (Y0 + y_bot) / 2), 5.7, "ELTEX01", rot=90)

    def row(y, vals):
        for i, v in enumerate(vals):
            if v is None:
                continue
            if i == len(vals) - 1:
                d.text(v, (xs[i + 1] + 3, y), 4.5, "ELTEX00", align="ml")
            else:
                d.text(v, ((xs[i + 1] + xs[i + 2]) / 2, y), 4.5, "ELTEX00")

    for k, l in enumerate(linhas):
        y = y_head - (k + 0.5) * HR
        row(y, [str(l["n"]), l["tipo"], str(l["pot"]), str(l["v"]), br(l["ip"]), fio(l),
                bit(l["s"]), f"{l['d']} {l['polos']}" if l["polos"] == "2P" else str(l["d"]),
                br(l["ic"]),
                f"{br(l['ip'])} < {l['d']} < {br(l['ic'])}" + ("" if l["ok"] else " (NÃO)"),
                br(l["pa"], 0) if l["pa"] else "-", br(l["pb"], 0) if l["pb"] else "-", l["amb"]])
    row(y_tot - 0.5 * HR, ["TOTAL", "-", str(int(tot["total"])), "220/127", None, None, None, None,
                           None, None, br(tot["a"], 0), br(tot["b"], 0),
                           "Carga instalada (sem fator de demanda)"])
    row(y_tot - 1.5 * HR, ["GERAL", "2F+N+T", str(int(tot["total"])), "220/127", br(geral["ip"]),
                           f"3#{br(geral['s'], 0)}", br(geral["terra"], 0), f"{geral['d']} 2P",
                           br(geral["ic"]),
                           f"{br(geral['ip'])} < {geral['d']} < {br(geral['ic'])}", None, None,
                           f"Disjuntor geral + DR {geral['d']}A-30mA"])
    d.text("QUADRO DE CARGAS", ((X0 + xr) / 2, Y0 + 14), 9, "ELTEX01")
    d.text(RODAPE, (X0, y_bot - 10), 3.6, "ELTEX00", align="ml")
    print(f"  quadro de cargas: {nlin} circuitos + total + geral")
    return y_bot


# ------------------------------------------------------------------ unifilar
def disjuntor(d, x, y, s=24.0):
    """Disjuntor no estilo do AVA3: dois bornes (círculos) e um arco entre eles (vertical)."""
    r = 1.4
    d.circle((x, y), r, "ELTEX00")
    d.circle((x, y - s), r, "ELTEX00")
    R_ = s * 1.0
    off = math.sqrt(R_ ** 2 - (s / 2) ** 2)
    ang = math.degrees(math.asin((s / 2) / R_))
    d.arc((x - off, y - s / 2), R_, -ang, ang, "ELTEX00")


def desenhar_unifilar(d, linhas, geral, y_top):
    xl, xr = 1380.0, 1985.0
    yt = y_top - 40
    d.text("DIAGRAMA UNIFILAR - QD CASA TESTE", ((xl + xr) / 2, yt), 9, "ELTEX01")
    d.text("SEM ESCALA", ((xl + xr) / 2, yt - 12), 4.0, "ELETRICA")
    # alimentador
    xa = xl + 40
    y1 = yt - 30
    d.line((xa, y1), (xa, y1 - 40), "ELTEX00")
    d.text(f"3#{br(geral['s'], 0)}({br(geral['terra'], 0)})mm2 (2F+N+T) 220/127V",
           (xa + 8, y1 - 10), 4.5, "ELTEX00", align="ml")
    d.text("DO MEDIDOR", (xa + 8, y1 - 2), 4.0, "ELTEX00", align="ml")
    # disjuntor geral + DR (caixa como o ELTRIDIS do AVA3)
    yb = y1 - 40
    d.pline([(xa - 28, yb), (xa + 28, yb), (xa + 28, yb - 19), (xa - 28, yb - 19)], "ELTRIDIS",
            closed=True)
    d.line((xa, yb), (xa, yb - 19), "ELTRIDIS")
    d.text(f"DISJUNTOR RESIDUAL {geral['d']}A-30mA 2P / DISJUNTOR {geral['d']}A",
           (xa + 34, yb - 9.5), 4.5, "ELTEX00", align="ml")
    yb2 = yb - 19
    ybus = yb2 - 30
    d.line((xa, yb2), (xa, ybus), "ELTEX00")
    # barramento das fases
    d.pline([(xa - 10, ybus), (xr, ybus)], "ELAUX02", width=1.5)
    d.text("BARRAMENTO FASES A / B", (xr, ybus + 6), 4.0, "ELTEX00", align="mr")
    # barras de neutro e terra (como o ETRIBNT do AVA3)
    for k, (lab, lay) in enumerate((("N", "ETRIBNT"), ("T", "ETRIBNT"))):
        yy = ybus - 24 - k * 14
        d.pline([(xl - 20, yy - 2), (xl + 20, yy - 2), (xl + 20, yy + 2), (xl - 20, yy + 2)], lay,
                closed=True)
        d.text(lab, (xl - 26, yy), 4.5, lay)
    # circuitos (+2 reservas)
    itens = linhas + [None, None]
    x0c = xa + 40
    passo = (xr - x0c) / (len(itens) - 1)
    for i, l in enumerate(itens):
        x = x0c + i * passo
        y = ybus
        d.line((x, y), (x, y - 20), "ELTEX00")
        disjuntor(d, x, y - 20)
        d.line((x, y - 44), (x, y - 70), "ELTEX00")
        if l is None:
            d.text("RESERVA", (x, y - 76), 4.5, "ELTEX00", align="mr", rot=90)
            d.text("10A", (x + 4, y - 32), 4.0, "ELTEX00", align="ml")
            continue
        d.text(f"{l['d']}A" + (" 2P" if l["polos"] == "2P" else ""), (x + 4, y - 32), 4.0,
               "ELTEX00", align="ml")
        if l["polos"] == "2P":  # traços de 2 polos no condutor
            for dy in (-54, -58):
                d.line((x - 3, y + dy - 2), (x + 3, y + dy + 2), "ELTEX00")
        d.text(f"#{bit(l['s'])}", (x + 4, y - 62), 3.6, "ELTEX00", align="ml")
        d.text(f"{l['n']} - {l['pot']}W - FASE {'A+B' if l['fase'] == 'AB' else l['fase']}",
               (x - 3, y - 76), 4.5, "ELTEX00", align="mr", rot=90)
        d.text(l["amb"], (x + 5, y - 76), 3.6, "ELTEX00", align="mr", rot=90)
    print(f"  unifilar: disjuntor geral {geral['d']}A + DR, {len(linhas)} circuitos + 2 reservas")


# ------------------------------------------------------------------ atualização do quadro
def atualizar_quadro(doc, linhas, rodape):
    """Reescreve condutor, terra, disjuntor, I_C e conferência de cada linha do quadro,
    localizando cada texto pela linha/coluna da tabela. Só altera o que mudou."""
    xs = [X0, X0 + LADO]
    for _, _, wd in COLS:
        xs.append(xs[-1] + wd)
    y_head = Y0 - 3 * HR
    linha_y = {k: y_head - (k + 0.5) * HR for k in range(len(linhas))}
    col_x = {i: (xs[i + 1] + xs[i + 2]) / 2 for i in (5, 6, 7, 8, 9)}
    novos = {}
    for k, l in enumerate(linhas):
        novos[k] = {5: fio(l), 6: bit(l["s"]),
                    7: f"{l['d']} {l['polos']}" if l["polos"] == "2P" else str(l["d"]),
                    8: br(l["ic"]), 9: f"{br(l['ip'])} < {l['d']} < {br(l['ic'])}"}
    feitas = []
    ms = doc.ModelSpace
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.ObjectName != "AcDbText" or e.Layer != "ELTEX00":
            continue
        s = e.TextString
        if s.startswith("I_C = "):
            if s != rodape:
                R(setattr, e, "TextString", rodape)
                feitas.append(("rodapé", s, rodape))
            continue
        if e.Alignment != 10:
            continue
        p = e.TextAlignmentPoint
        k = next((k for k, y in linha_y.items() if abs(p[1] - y) < 1.0), None)
        c = next((c for c, x in col_x.items() if abs(p[0] - x) < 1.0), None)
        if k is None or c is None:
            continue
        novo = novos[k][c]
        if s != novo:
            R(setattr, e, "TextString", novo)
            feitas.append((f"C{linhas[k]['n']}", s, novo))
    for onde, s, n in feitas:
        print(f"  quadro {onde}: '{s}' -> '{n}'")
    return feitas


def gravar_csv(linhas, tot, geral):
    with open("quadro_de_cargas_casa_teste.csv", "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["Circuito", "Tipo", "Ambiente", "Potência (W)", "Tensão (V)", "I_P (A)",
                     "Condutor (mm²)", "Terra (mm²)", "Disjuntor (A)", "FCA", "I_C (A)",
                     "I_P<I_D<I_C", "Fase A (W)", "Fase B (W)"])
        for l in linhas:
            wr.writerow([l["n"], l["tipo"], l["amb"], l["pot"], l["v"], br(l["ip"]), bit(l["s"]),
                         bit(l["s"]), f"{l['d']} {l['polos']}", br(FCA_CIRC.get(l["n"], FCA)),
                         br(l["ic"]), "OK" if l["ok"] else "NÃO", br(l["pa"], 0), br(l["pb"], 0)])
        wr.writerow(["TOTAL", "", "", int(tot["total"]), "", "", "", "", "", "", "", "",
                     br(tot["a"], 0), br(tot["b"], 0)])
        wr.writerow(["GERAL", "2F+N+T", "", int(tot["total"]), "220/127", br(geral["ip"]),
                     br(geral["s"], 0), br(geral["terra"], 0), f"{geral['d']} 2P + DR 30mA", "1,00",
                     br(geral["ic"]), "OK", "", ""])


RODAPE = (f"I_C = I_0 x FCA x FCT (CLAUDE.md)  |  FCA {br(FCA)} padrão, 0,60 banheiro (C9, C10)  |  "
          f"FCT {br(FCT)}  |  Chuveiro 2#10 / 32A 2P  |  Alimentador: FCA 1,00 (circuito único)")


def main():
    linhas, tot, geral = calcular()
    print("Memória de cálculo (I_C = I_0 x FCA x FCT, FCT %.2f):" % FCT)
    for l in linhas:
        fca = FCA_CIRC.get(l["n"], FCA)
        print(f"  C{l['n']:<2} {l['tipo']:<10} {l['pot']:>5} W {l['v']} V  I_P {l['ip']:6.2f} A  "
              f"{fio(l):<6} FCA {fca:.2f}  disj {l['d']:>2} A  I_C {l['ic']:6.2f} A  -> "
              f"{'OK' if l['ok'] else 'FALHA'}  ({l['amb']})")
    print(f"  Fases: A = {tot['a']:.0f} W ({tot['ia']:.2f} A)  B = {tot['b']:.0f} W ({tot['ib']:.2f} A)"
          f"  total {tot['total']:.0f} W")
    print(f"  Geral: I_P {geral['ip']:.2f} A < {geral['d']} A < I_C {geral['ic']:.2f} A "
          f"(3#{geral['s']:.0f} + T#{geral['terra']:.0f})")
    if not all(l["ok"] for l in linhas):
        sys.exit("Algum circuito não atende I_P < I_D < I_C — revise antes de desenhar.")
    fora = [l["n"] for l in linhas if l["d"] != 10 and l["n"] != 10]
    if fora:
        sys.exit(f"Circuitos com disjuntor diferente de 10 A: {fora}")
    gravar_csv(linhas, tot, geral)

    import fiacao
    acad = w.GetActiveObject("AutoCAD.Application")
    doc = find_doc(acad, OUT)
    if doc is None:
        doc = R(acad.Documents.Open, OUT)
    # textos alinhados só têm a geometria ajustada pelo AutoCAD no documento ATIVO
    ativo_antes = R(lambda: acad.ActiveDocument.FullName)   # guarda o CAMINHO, não o objeto
    if ativo_antes.lower() != OUT.lower():
        R(doc.Activate)
    d = Draw(doc)
    print("Desenhando no", doc.Name)
    if "--fiacao" in sys.argv:
        # desenho já existe: atualiza o quadro e refaz a fiação (apaga a antiga)
        atualizar_quadro(doc, linhas, RODAPE)
    else:
        desenhar_pontos(d)
        yb = desenhar_quadro(d, linhas, tot, geral)
        desenhar_unifilar(d, linhas, geral, yb)
    import conectar_eletrodutos
    import mover_letras_retorno
    corrigir_interruptores(doc)
    sobre, falhas = fiacao.redesenhar(doc, linhas, apagar=True)
    conectar_eletrodutos.reprojetar_lideres(doc)        # ligação dos risquinhos sobre a curva
    pior, invasoes = conectar_eletrodutos.verificar_pontas(doc)   # na borda, sem entrar
    pior = max(pior, 0.0) if invasoes == 0 else 999
    ajustar_textos(doc)
    probl = mover_letras_retorno.mover(doc)             # letra de comando acima do retorno
    reais = sobreposicao_real(doc)
    import verificar_tronco
    cruz, max_bocas = verificar_tronco.main()            # tronco só nas bolas; máx. 8 bocas
    import verificar_cruzamentos                         # nenhum eletroduto sobre risquinho/texto
    cruz_txt = verificar_cruzamentos.verificar(doc)
    if sobre or falhas or probl or reais or pior > 0.01 or cruz or max_bocas > 8 or cruz_txt:
        sys.exit("Conferência falhou — desenho NÃO foi salvo.")
    R(doc.Save)
    print("Salvo:", doc.FullName)
    if ativo_antes.lower() != OUT.lower():
        anterior = find_doc(acad, ativo_antes)
        if anterior is not None:
            R(anterior.Activate)                         # devolve a janela que estava ativa


def corrigir_interruptores(doc):
    """Gira cada interruptor da planta conforme a parede (círculo encostado na face, fora da
    parede). Idempotente."""
    ms = doc.ModelSpace
    n = 0
    for par, k, pos, letra, circ in INTERRUPTORES:
        alvo = face(par, k, pos)
        for i in range(R(lambda: ms.Count)):
            e = R(ms.Item, i)
            if e.ObjectName == "AcDbBlockReference" and e.EffectiveName == "ADCE_INTS1":
                p = e.InsertionPoint
                if math.dist((p[0], p[1]), alvo) < 0.5:
                    rot = math.radians(ROT[par])
                    if abs(e.Rotation - rot) > 1e-6:
                        R(setattr, e, "Rotation", rot)
                        n += 1
    print(f"  interruptores girados para encostar na face da parede: {n}")


def ajustar_textos(doc):
    """Reaplica o alinhamento de textos cuja geometria não foi ajustada pelo AutoCAD."""
    ms = doc.ModelSpace
    n = 0
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.ObjectName != "AcDbText" or e.Alignment == 0:
            continue
        p, q = e.TextAlignmentPoint, e.InsertionPoint
        if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6:
            al = e.Alignment
            R(setattr, e, "Alignment", 0)
            R(setattr, e, "Alignment", al)
            R(setattr, e, "TextAlignmentPoint", P(p[0], p[1]))
            n += 1
    resta = sum(1 for i in range(R(lambda: ms.Count))
                if (lambda e: e.ObjectName == "AcDbText" and e.Alignment != 0 and
                    abs(e.TextAlignmentPoint[0] - e.InsertionPoint[0]) < 1e-6 and
                    abs(e.TextAlignmentPoint[1] - e.InsertionPoint[1]) < 1e-6)(R(ms.Item, i)))
    print(f"  textos com alinhamento reaplicado: {n}  |  ainda desajustados: {resta}")
    return resta


def sobreposicao_real(doc):
    """Confere sobreposição com as caixas REAIS do AutoCAD (planta: TEXTO e TEXTO ELETRICO)."""
    ms = doc.ModelSpace
    cx = []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        if e.ObjectName == "AcDbText" and e.Layer in ("TEXTO", "TEXTO ELETRICO"):
            (a, b, _), (c, d2, _) = e.GetBoundingBox()
            cx.append(((a, b, c, d2), e.TextString))
    ruins = [(s1, s2) for k, (r1, s1) in enumerate(cx) for r2, s2 in cx[k + 1:]
             if not (r1[2] <= r2[0] or r2[2] <= r1[0] or r1[3] <= r2[1] or r2[3] <= r1[1])]
    print(f"  sobreposição pelas caixas reais: {len(ruins)} {ruins[:10] if ruins else ''}")
    return len(ruins)


if __name__ == "__main__":
    main()
