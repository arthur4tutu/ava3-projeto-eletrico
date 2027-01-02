"""Etapa 7 — ENTRADA EDP, DIAGRAMA UNIFILAR e DIAGRAMA TRIFILAR (espinha de peixe).

Lê o _eletrodutos.dxf (e o _circuitos.json ao lado) e desenha os diagramas num lugar vazio, no
padrão do AVA3 do Arthur (QDLF - APT):
  - entrada pela norma EDP ES: categoria pela CARGA INSTALADA, sem fator de demanda, e a
    validação I_P < I_D < I_C do alimentador (FCA 1,00; FCT 0,94);
  - unifilar: padrão de entrada, disjuntor geral, DR e um ramo por circuito;
  - trifilar com a espinha de peixe: barras A, B, C, um ponto por costela, 220 V em duas costelas
    vizinhas (A-B, B-C ou C-A) com um disjuntor só, reservas A, B, C (3 de cada) embaixo.
Só salva se TODOS os circuitos aparecerem uma vez em cada diagrama e na fase do quadro.

Uso:  python3 entrada.py saida/<nome>_eletrodutos.dxf   ->  _entrada.dxf, _entrada.txt e figuras
"""
import json
import math
import os
import sys
from collections import Counter

import ezdxf
from ezdxf.enums import TextEntityAlignment as AL
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
import normas

FCT, I0_3, AREA_CABO, ELETRODUTO = normas.FCT, normas.I0_3C, normas.AREA_CABO, normas.ELETRODUTO
CATEGORIAS = normas.CATEGORIAS    # categoria, carga até (W), disjuntor, polos, entrada mm², terra mm²
LAY, LAY_A, LAY_B, LAY_C = "ELTEX00", "ELAUX00", "ELAUX01", "ELAUX02"
POLOS = {1: "unipolar", 2: "bipolar", 3: "tripolar"}
SISTEMA = {1: "MONOFÁSICO", 2: "BIFÁSICO", 3: "TRIFÁSICO"}


def cabos(ent):
    """("4x#25t(16)mm2", "(3F+N+Tp)"): o alimentador como se escreve no desenho."""
    n, t = ent["polos"], ent["terra"] or "?????"
    return f"{n + 1}x#{ent['fio']}t({t})mm2", f"({n if n > 1 else ''}F+N+Tp)"


def reservas(n):
    """3 lugares de reserva por fase; no monofásico, 4 (NBR 5410, Tab. 59, até 30 circuitos)."""
    return max(4, 3 * n)


def br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def mil(v):
    return f"{v:,}".replace(",", ".")


def fases_de(circs):
    """"A", "AB" ou "ABC": as fases que os circuitos usam."""
    return "".join(sorted(set("".join(c["fase"] for c in circs))))


def entrada(circs):
    """Padrão de entrada e alimentador pela carga instalada, com as fases já divididas."""
    total, n = sum(c["W"] for c in circs), len(fases_de(circs))
    cat = next((c for c in CATEGORIAS if c[3] == n and total <= c[1]), None)
    if cat is None:
        raise SystemExit(f"Carga {total} W acima da tabela da EDP ({CATEGORIAS[-1][1] // 1000} kW) — conferir a norma.")
    nome, ate, Id, polos, fio, terra = cat
    # U e D: a corrente da fase mais carregada (soma dos I_P dos circuitos dela); T: carga equilibrada
    por_fase = {k: sum(c["W"] / c["V"] for c in circs if k in c["fase"]) for k in fases_de(circs)}
    pior = max(por_fase, key=por_fase.get)
    Ip = total / (math.sqrt(3) * 220) if polos == 3 else por_fase[pior]
    # condutores carregados (Tab. 46): F+N = 2; 2F+N e 3F = 3
    I0 = (normas.I0_2C if polos == 1 else I0_3).get(fio)
    Ic = I0 * FCT if I0 else None
    area = (polos + 1) * AREA_CABO[fio] + (AREA_CABO[terra] if terra else 0)
    return dict(cat=nome, ate=ate, Id=Id, polos=polos, fio=fio, terra=terra, Ip=Ip, I0=I0, Ic=Ic, pior=pior,
                ok=(Ic is not None and Ip < Id < Ic), area=area,
                tubo=next(n for n, a in ELETRODUTO if a >= area), total=total)


def texto_entrada(e):
    i = [c[0] for c in CATEGORIAS].index(e["cat"])
    faixa = f"{CATEGORIAS[i - 1][1] // 1000} a" if i and e["total"] > CATEGORIAS[i - 1][1] else "até"
    n = e["polos"]
    t = str(e["terra"]) if e["terra"] else "?????"
    L = [f"MEMORIAL - ENTRADA (NORMA EDP ES, CATEGORIA {e['cat']}: {faixa} {e['ate'] // 1000} kW)",
         f"Carga instalada (sem fator de demanda) = {mil(e['total'])} W",
         *(["I_P = P / (√3 × V)", f"I_P = {mil(e['total'])} / (√3 × 220) = {br(e['Ip'])} A"] if n == 3 else
           ["I_P = P / V", f"I_P = {mil(e['total'])} / 127 = {br(e['Ip'])} A"] if n == 1 else
           ["I_P = soma dos I_P dos circuitos da fase mais carregada",
            f"I_P (fase {e['pior']}) = {br(e['Ip'])} A"]),
         f"Padrão {e['cat']}: disjuntor {e['Id']} A {POLOS[n]}, condutor {e['fio']} mm², terra {t} mm²"]
    if e["I0"]:
        L += ["I_C = I0 × FCA × FCT  (alimentador sozinho, " + ("2" if n == 1 else "3") + " condutores carregados, 35 °C)",
              f"I_C = {br(e['I0'], 0)} × 1,00 × {br(FCT)} = {br(e['Ic'])} A",
              f"I_P < I_D < I_C:  {br(e['Ip'])} < {e['Id']} < {br(e['Ic'])}  " + ("OK" if e["ok"] else "NÃO PASSA")]
    else:
        L += [f"I_C: falta o I0 de {e['fio']} mm² (3 condutores carregados) em normas/"]
    at = f" + {br(AREA_CABO[e['terra']])}" if e["terra"] else ""
    util = dict(ELETRODUTO)[e["tubo"]]
    L += [f"Eletroduto (40 %): {n + 1} × {br(AREA_CABO[e['fio']])}{at} = {br(e['area'])} mm² ≤ {br(util)} → ø{e['tubo']}",
          "Queda de tensão do alimentador: falta o comprimento medidor-QD (?????)"]
    return L


# ------------------------------------------------------------------ espinha de peixe
def espinha(circs):
    """Distribui os circuitos nas costelas. Costela i = fase F[i % n] (F = A, AB ou ABC); cada lado leva 1 polo.
    Devolve (nº de costelas, {(lado, costela): circuito}) com o menor nº de costelas possível."""
    filas = {k: [c for c in circs if c["fase"] == k] for k in ("A", "B", "C", "AB", "BC", "AC")}
    if sum(map(len, filas.values())) != len(circs):
        raise SystemExit("Circuito com fase desconhecida no quadro.")
    polos = sum(len(c["fase"]) for c in circs)
    F = fases_de(circs)

    def tenta(R):
        slots = [(lado, i) for i in range(R) for lado in (0, 1)]
        pos, visto = {}, set()

        def anda(k, resta, ocup, vazios):
            while k < len(slots) and slots[k] in ocup:
                k += 1
            if k == len(slots):
                return not any(resta.values())
            chave = (k, tuple(resta.values()), frozenset(s for s in ocup if s[1] >= slots[k][1]))
            if chave in visto:
                return False
            visto.add(chave)
            lado, i = slots[k]
            esta = F[i % len(F)]
            par = "".join(sorted(esta + F[(i + 1) % len(F)])) if len(F) > 1 else esta
            op = [t for t in dict.fromkeys((par, esta)) if resta[t]]
            # o de menor número primeiro: a espinha fica na ordem do quadro
            op.sort(key=lambda t: filas[t][len(filas[t]) - resta[t]]["n"])
            for t in op:
                if len(t) == 2 and i + 1 >= R:
                    continue
                pos[(lado, i)] = filas[t][len(filas[t]) - resta[t]]
                novo = ocup | {(lado, i)} | ({(lado, i + 1)} if len(t) == 2 else set())
                if anda(k + 1, {**resta, t: resta[t] - 1}, novo, vazios):
                    return True
                del pos[(lado, i)]
            return vazios > 0 and anda(k + 1, resta, ocup | {(lado, i)}, vazios - 1)
        ok = anda(0, {t: len(v) for t, v in filas.items()}, frozenset(), 2 * R - polos)
        return dict(pos) if ok else None
    for R in range((polos + 1) // 2, polos + 4):
        p = tenta(R)
        if p is not None:
            return R, p
    raise SystemExit("Não achei como distribuir os circuitos na espinha de peixe.")


def nome_circuito(c):
    t = c["tipo"]
    if t.startswith("Ilum"):
        return "ILUMINAÇÃO EXTERNA" if "externa" in t else "ILUMINAÇÃO"
    if t.startswith("TUG"):
        return "TOMADAS"
    t = t.replace("TUE", "").strip().upper()
    return "AR COND." if t.startswith("AR ") else t


# ------------------------------------------------------------------ desenho
class Folha:
    """Desenha em unidades do AVA3 (cm), com origem (x0, y0) no canto de cima à esquerda."""

    def __init__(self, doc, origem, esc):
        self.ms, (self.x0, self.y0), self.e = doc.modelspace(), origem, esc
        self.estilo = "ROMANS" if "ROMANS" in doc.styles else "Standard"
        self.usados = {"unifilar": [], "espinha": []}
        self.folha = "?/?"                     # nº da prancha nos títulos (o prancha.py preenche)

    def p(self, x, y):
        return (self.x0 + x * self.e, self.y0 + y * self.e)

    def linha(self, x1, y1, x2, y2, lay=LAY, **k):
        self.ms.add_line(self.p(x1, y1), self.p(x2, y2), dxfattribs={"layer": lay, **k})

    def ret(self, x1, y1, x2, y2, lay=LAY, **k):
        if k.get("linetype") == "CENTER":        # traço do AVA3 (100 cm), seja qual for o LTSCALE do arquivo
            doc = self.ms.doc
            pat = next((t.value for t in doc.linetypes.get("CENTER").pattern_tags.tags if t.code == 40), 2.0)
            k["ltscale"] = 100 / ((pat or 2.0) * (doc.header.get("$LTSCALE", 1) or 1))
        self.ms.add_lwpolyline([self.p(x1, y1), self.p(x2, y1), self.p(x2, y2), self.p(x1, y2)],
                               close=True, dxfattribs={"layer": lay, **k})

    def circ(self, x, y, r, lay=LAY):
        self.ms.add_circle(self.p(x, y), r * self.e, dxfattribs={"layer": lay})

    def ponto(self, x, y, r=1.9, lay=LAY):
        # ponto cheio como no AVA3: polilinha com espessura (abre igual em qualquer CAD)
        self.ms.add_lwpolyline([(*self.p(x - r / 2, y), 1), (*self.p(x + r / 2, y), 1)], format="xyb", close=True,
                               dxfattribs={"layer": lay, "const_width": r * self.e})

    def arco(self, x, y, r, a, b, lay=LAY):
        self.ms.add_arc(self.p(x, y), r * self.e, a, b, dxfattribs={"layer": lay})

    def txt(self, s, x, y, h, al=AL.LEFT, lay=LAY, estilo=None, cabe=None):
        w = 1.0
        if cabe:                               # largura REAL da romans.shx: estreita para caber
            from casa_layout import largura_romans
            w = min(1.0, cabe / largura_romans(s, h, self.estilo, self.ms.doc))
        self.ms.add_text(s, height=h * self.e, dxfattribs={
            "layer": lay, "style": estilo or self.estilo, "width": w}) \
            .set_placement(self.p(x, y), align=al)

    def titulo(self, n, s, x, y):
        self.circ(x, y, 8.4)
        self.txt(str(n), x, y + 4.0, 3.5, AL.MIDDLE_CENTER)
        self.txt(self.folha, x, y - 4.2, 2.9, AL.MIDDLE_CENTER)
        self.linha(x - 8.4, y, x + 84, y)
        self.linha(x + 8.3, y + 1.1, x + 84, y + 1.1)
        self.txt(s, x + 10, y + 2.6, 4.2, AL.LEFT)
        self.txt("SEM ESCALA", x + 10, y - 4.1, 1.8, AL.LEFT)


def disj_geral(f, x, y, Id, polos=3):
    """disjuntor geral do unifilar do AVA3 (meia-volta + 1 traço por polo); liga em x-9,4 e x+9,4"""
    f.arco(x, y, 9.4, 0, 180)
    for dx in {1: (0,), 2: (-1.1, 1.1), 3: (-2.2, 0, 2.2)}[polos]:
        f.linha(x + dx, y + 5.4, x + dx, y + 13)
    f.txt("ABC"[:polos], x, y + 15, 4.2, AL.CENTER)
    f.txt(f"{Id}A", x + 12, y + 2.2, 4.2)


def unifilar(f, circs, ent, x, y, n_des=2):
    passo, n = 23.7, len(circs)
    larg, alt = 352, 58.5 + n * passo + 30
    ym = y - 131.0
    f.txt("QDLF - APT", x, y + 5, 5.3)
    f.ret(x, y, x + larg, y - alt, linetype="CENTER")
    for lab, bx in (("Tp", x + 3), ("N", x + larg - 22)):
        f.ret(bx, y - 11, bx + 18.3, y - 13.4)
        f.txt(lab, bx + 9, y - 9, 2.4, AL.CENTER)
        for dx in (2.8, 15.5):
            f.ponto(bx + dx, y - 12.2, 0.9)
            if lab == "N":                       # neutro: barra sobre isoladores
                f.arco(bx + dx, y - 11.7, 2.4, 20, 160)
                f.arco(bx + dx, y - 12.7, 2.4, 200, 340)
    # geral do quadro + DR
    f.linha(x, ym, x + 27, ym)
    disj_geral(f, x + 36.4, ym, ent["Id"], ent["polos"])
    f.linha(x + 45.8, ym, x + 66, ym)
    f.ret(x + 66, ym + 4.2, x + 78.3, ym - 4.2)
    f.txt("DR", x + 72.15, ym, 4.4, AL.MIDDLE_CENTER)
    f.linha(x + 72.15, ym + 4.2, x + 72.15, ym + 9.7)
    f.linha(x + 68.3, ym + 9.7, x + 76, ym + 9.7)
    bar = x + 113.5
    f.linha(x + 78.3, ym, bar, ym)
    f.txt(f"#{ent['fio']}mm2", x + 81, ym - 7.6, 4.2)
    f.linha(bar, y - 41, bar, y - 58.5 - (n - 1) * passo - 17)
    for i, c in enumerate(circs):
        yy = y - 58.5 - i * passo
        cx = x + 179.5
        f.linha(bar, yy, cx - 11.5, yy)
        f.circ(cx - 9.5, yy, 2.0)
        f.circ(cx + 9.5, yy, 2.0)
        f.arco(cx, yy, 9.7, 19.8, 160.2)
        for dx in ((0,) if len(c["fase"]) == 1 else (-0.9, 0.9)):
            f.linha(cx + dx, yy + 5.6, cx + dx, yy + 13.7)
        f.txt(c["fase"], cx, yy + 14.6, 4.2, AL.CENTER)
        f.txt(f"{c['Id']}A", cx + 14, yy + 3.2, 4.1)
        f.txt(f"#{c['fio']:g}mm2".replace(".", ","), cx + 39, yy + 3.4, 4.2, cabe=31)
        f.linha(cx + 11.5, yy, cx + 70, yy)
        f.txt(f"{c['n']:02d}-{nome_circuito(c)} {c['W']}W", cx + 75, yy - 1.5, 4.2,
              cabe=x + larg - 5 - cx - 75)
        f.usados["unifilar"].append((c["n"], c["fase"]))
    f.txt(f"CARGA INSTALADA TOTAL: {ent['total']}W", x + larg / 2, y - alt + 14, 4.2, AL.CENTER)
    f.titulo(n_des, "DIAGRAMA UNIFILAR", x + 96, y - alt - 28)

    # padrão de entrada EDP, à esquerda do quadro
    t = str(ent["terra"]) if ent["terra"] else "?????"
    bx, by = x - 205, ym
    f.txt("REDE EDP", bx - 75, by + 3.5, 4.2, cabe=35)
    f.txt("127V" if ent["polos"] == 1 else "127/220V", bx - 75, by - 7.5, 4.2)
    f.linha(bx - 75, by, bx + 14, by)
    f.txt(f"#{ent['fio']}mm2", bx - 36, by + 3.5, 4.2, cabe=33)
    f.ret(bx, by + 34, bx + 92, by - 26, linetype="CENTER")
    f.txt("PADRÃO DE ENTRADA EDP", bx, by + 46, 4.2)
    f.txt(f"CATEGORIA {ent['cat']} - {SISTEMA[ent['polos']]}", bx, by + 38, 4.2)
    f.ret(bx + 14, by + 9, bx + 32, by - 9)
    f.circ(bx + 23, by, 7)
    f.txt("kWh", bx + 23, by, 3.4, AL.MIDDLE_CENTER)
    f.linha(bx + 32, by, bx + 48, by)
    disj_geral(f, bx + 57.4, by, ent["Id"], ent["polos"])
    f.linha(bx + 66.8, by, x, by)
    tubo, (cabo, quais) = f"%%c{ent['tubo']}", cabos(ent)
    f.txt(cabo, bx + 97, by + 3.5, 4.2, cabe=60)
    f.txt(tubo, x - 4, by + 3.5, 4.2, AL.RIGHT, cabe=36)
    f.txt(quais, bx + 100, by - 7.5, 4.2)
    f.linha(bx + 23, by - 9, bx + 23, by - 40)                       # aterramento
    for k, w in enumerate((7, 4.6, 2.2)):
        f.linha(bx + 23 - w, by - 40 - 2.4 * k, bx + 23 + w, by - 40 - 2.4 * k)
    f.txt(f"#{t}mm2 (COBRE NU)", bx + 33, by - 42, 4.2)
    return alt + 40


def trifilar(f, circs, ent, x, y, n_des=3):
    R, pos = espinha(circs)
    passo = 11.47
    y1 = y - 125.6                                  # 1ª costela
    F = fases_de(circs)
    res = reservas(len(F))
    alt = 125.6 + (R + res) * passo + 14
    larg = 214
    cN, cA, cB, cC, cT = x + 84.1, x + 99, x + 114.3, x + 129.6, x + 144.8
    xe, xd = x + 70.4, x + 158.8                    # eixo dos disjuntores, esquerda e direita
    eixo = (cA, cB, cC)[:len(F)]
    f.txt("QDLF - APT", x + 1, y + 5, 5.3)
    f.ret(x, y, x + larg, y - alt, linetype="CENTER")
    for lab, cx in (("N", cN), *zip(F, eixo), ("Tp", cT)):
        f.txt(lab, cx, y + 32, 5.3, AL.CENTER)
    f.ret(x + 77, y + 12.3, x + 151, y + 10)        # cabo de entrada
    f.linha(x + 151, y + 10, x + larg, y + 10)
    cabo, quais = cabos(ent)
    f.txt(cabo, x + 154, y + 11.5, 2.5, cabe=36)
    f.txt(f"%%c{ent['tubo']}", x + larg, y + 11.5, 2.5, AL.RIGHT, cabe=20)
    f.txt(quais, x + 162, y + 5, 2.5)
    # terra -> barra Tp
    f.linha(cT, y + 29, cT, y - 27)
    f.linha(cT, y - 27, x + 170.6, y - 27)
    f.ret(x + 166.3, y - 25.2, x + 195, y - 28.8)
    f.ponto(x + 170.6, y - 27, 0.9)
    f.ponto(x + 189.7, y - 27, 0.9)
    f.txt("Tp", x + 179, y - 22.5, 2.5, AL.CENTER)
    # disjuntor residual
    f.ret(x + 78, y - 69, x + 135.6, y - 88)
    f.txt("DISJUNTOR RESIDUAL", x + 106.8, y - 76, 2.5, AL.MIDDLE_CENTER)
    f.txt("ACOPLADO", x + 106.8, y - 81.8, 2.5, AL.MIDDLE_CENTER)
    f.txt("2P" if len(F) == 1 else "380V-4P", x + 138, y - 76.5, 2.5)
    f.txt(f"{ent['Id']}A-30mA/ DISJUNTOR {ent['Id']}A - 10KA", x + 138, y - 82.7, 2.5)
    # neutro -> barra N
    f.linha(cN, y + 29, cN, y - 69)
    f.linha(cN, y - 88, cN, y - 101.7)
    f.linha(cN, y - 101.7, x + 61.7, y - 101.7)
    f.ret(x + 23, y - 99.8, x + 61.7, y - 103.6)
    f.txt("N", x + 15.6, y - 104.3, 2.5)
    for dx in (28.8, 55.9):
        f.ponto(x + dx, y - 101.7, 0.9)
        f.arco(x + dx, y - 101.2, 3.2, 25.9, 154.1)
        f.arco(x + dx, y - 102.2, 3.2, 205.9, 334.1)
    # fases
    fim = y1 - (R + res - 1) * passo - 8
    for cx, lay in zip(eixo, (LAY_A, LAY_B, LAY_C)):
        f.linha(cx, y + 29, cx, y - 69, lay)
        f.linha(cx, y - 88, cx, fim, lay)
    f.ret(x + 94, y - 108.6, x + 135, y - 110.3)
    f.linha(x + 135, y - 110.3, x + 190, y - 110.3)
    f.txt("BARRA COBRE(10x3mm2)", x + 139.5, y - 108.6, 2.5)

    def polo(lado, yy):
        cx = xe if lado == 0 else xd
        f.circ(cx - 8.6, yy, 1.0)
        f.circ(cx + 8.6, yy, 1.0)
        f.arco(cx, yy - 12.1, 17.3, 56.6, 123.4)
        s = -1 if lado == 0 else 1
        f.linha(cx + s * 9.6, yy, cx + s * 16.5, yy)                 # ponta do circuito
        f.linha(cx - s * 9.6, yy, eixo[int(round((y1 - yy) / passo)) % len(F)], yy)   # até o ponto
        return cx, s
    for i in range(R):
        yy = y1 - i * passo
        f.ponto(eixo[i % len(F)], yy)
        for lado in (0, 1):
            c = pos.get((lado, i))
            if c is None:
                continue
            cx, s = polo(lado, yy)
            al = AL.MIDDLE_RIGHT if lado == 0 else AL.MIDDLE_LEFT
            ax, aal = (cx + 11.5, AL.LEFT) if lado == 0 else (cx - 11.5, AL.RIGHT)
            if len(c["fase"]) == 1:
                fases = F[i % len(F)]
                f.linha(cx, yy + 3, cx, yy + 7.5)
                f.txt(str(c["n"]), cx + s * 18.5, yy, 2.5, al)
                f.txt(f"{c['Id']}A", ax, yy + 1.8, 2.5, aal)
            else:
                fases = "".join(sorted(F[i % len(F)] + F[(i + 1) % len(F)]))
                y2 = yy - passo
                polo(lado, y2)
                f.linha(cx, yy + 7.5, cx, y2 + 3)                    # um disjuntor só (2 polos ligados)
                f.linha(cx + s * 16.5, yy, cx + s * 20.4, yy)        # laço em U
                f.linha(cx + s * 16.5, y2, cx + s * 20.4, y2)
                f.linha(cx + s * 20.4, yy, cx + s * 20.4, y2)
                f.txt(str(c["n"]), cx + s * 22.5, (yy + y2) / 2, 2.5, al)
                f.txt(f"{c['Id']}A", ax, y2 + 1.8, 2.5, aal)
            f.usados["espinha"].append((c["n"], fases))
    livres = 2 * R - sum(len(c["fase"]) for c in circs)
    for i in range(R, R + res):                     # reservas: 3 de cada fase
        yy = y1 - i * passo
        f.ponto(eixo[i % len(F)], yy)
    f.linha(x + 88, y1 - R * passo + 3, x + 85, y1 - R * passo + 3)
    f.linha(x + 85, y1 - R * passo + 3, x + 85, y1 - (R + res - 1) * passo - 3)
    f.linha(x + 85, y1 - (R + res - 1) * passo - 3, x + 88, y1 - (R + res - 1) * passo - 3)
    f.txt("RESERVAS", x + 82, y1 - (R + res // 2) * passo, 2.5, AL.MIDDLE_RIGHT)
    f.titulo(n_des, "DIAGRAMA TRIFILAR" if len(F) == 3 else "DIAGRAMA MULTIFILAR", x + 98, y - alt - 28)
    return R, livres


def conferir(circs, usados):
    certo = Counter((c["n"], c["fase"]) for c in circs)
    for nome, lista in usados.items():
        if Counter(lista) != certo:
            raise SystemExit(f"NÃO SALVO: {nome} não bate com o quadro: falta {list((certo - Counter(lista)))}, "
                             f"sobra {list((Counter(lista) - certo))}")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    ent_dxf = sys.argv[1]
    base = ent_dxf[:-len("_eletrodutos.dxf")] if ent_dxf.endswith("_eletrodutos.dxf") \
        else os.path.splitext(ent_dxf)[0]
    tr = base + "_circuitos_tracado.json"           # bitolas depois do traçado, se houver
    circs = json.load(open(tr if os.path.exists(tr) else base + "_circuitos.json", encoding="utf-8"))
    circs.sort(key=lambda c: c["n"])
    total = sum(c["W"] for c in circs)
    ent = entrada(circs)
    if ent["I0"] and not ent["ok"]:
        raise SystemExit("NÃO SALVO: o alimentador não passa em I_P < I_D < I_C.\n" + "\n".join(texto_entrada(ent)))

    from circuitos import lugar_livre, unidade_m
    doc = ezdxf.readfile(ent_dxf)
    if "ELETRODUTOS" not in doc.layers:     # planta de fora não traz a layer do AVA3
        doc.layers.add("ELETRODUTOS", color=51)
    m = unidade_m(doc)
    esc = m / 100.0
    for nome, cor in ((LAY, 2), (LAY_A, 1), (LAY_B, 2), (LAY_C, 3)):
        if nome not in doc.layers:
            doc.layers.add(nome, color=cor)
    if "ARIAL" not in doc.styles:           # √, ², ≤ e → não existem na ROMANS (.shx)
        doc.styles.add("ARIAL", font="arial.ttf")
    if "CENTER" not in doc.linetypes:
        doc.linetypes.add("CENTER", pattern=[2.0, 1.25, -0.25, 0.25, -0.25], description="Center ____ _ ____")
    # embaixo do quadro de cargas (ou no primeiro lugar vazio)
    ms = doc.modelspace()
    q = [t.dxf.insert for t in ms.query(f'TEXT[layer=="{LAY}"]') if t.dxf.text == "QUADRO DE CARGAS"]
    se = [t.dxf.insert for t in ms.query(f'TEXT[layer=="{LAY}"]') if t.dxf.text == "SEM ESCALA"]
    alt_u = max(560, 50 + 88.5 + 23.7 * len(circs) + 45)   # moldura do unifilar + título (cresce com os circuitos)
    larg, alt = 980 * esc, alt_u * esc
    ini = (q[0].x, se[0].y - 30 * esc) if q and se else (0, 0)
    ox, oy = lugar_livre(doc, m, ini[0], ini[1], larg=larg, alt=alt)
    f = Folha(doc, (ox, oy), esc)
    unifilar(f, circs, ent, 290, -50)
    R, livres = trifilar(f, circs, ent, 740, -50)
    for i, l_ in enumerate(texto_entrada(ent)):
        f.txt(l_, 5, -290 - 9 * i, 4.5 if i == 0 else 3.6, estilo="ARIAL")
    conferir(circs, f.usados)
    grupos = {k: [c["n"] for c in circs if c["fase"] == k] for k in ("A", "B", "C", "AB", "BC", "AC")}
    carga = {k: sum(c["W"] / len(c["fase"]) for c in circs if k in c["fase"]) for k in fases_de(circs)}
    assert abs(sum(carga.values()) - total) < 1e-6
    rel = texto_entrada(ent) + ["", "ESPINHA DE PEIXE — circuitos por grupo"] + \
        [f"  {k} = {', '.join(map(str, v)) or '-'}" for k, v in grupos.items()] + \
        [f"  {len(circs)} circuitos em {R} costelas ({livres} lugares livres) + {reservas(ent['polos'])} reservas",
         "  Carga por fase: " + "  ".join(f"{k} = {mil(round(v))} W" for k, v in carga.items()) +
         f"  | meta = {mil(total)} / {len(carga)} = {mil(round(total / len(carga)))} W",
         "  Conferido: todos os circuitos aparecem 1 vez, na fase do quadro."]
    print("\n".join(rel))
    open(base + "_entrada.txt", "w", encoding="utf-8").write("\n".join(rel) + "\n")
    doc.saveas(base + "_entrada.dxf")
    from pontos_na_planta import _png_cad
    for nome, (a, b, c, d) in (("unifilar", (0, -alt_u, 660, 0)), ("trifilar", (720, -520, 980, 0))):
        _png_cad(base + "_entrada.dxf", f"{base}_{nome}.png", (*f.p(a, b), *f.p(c, d)), m, recorte=True)
    print(f"Salvo: {base}_entrada.dxf, _entrada.txt, _unifilar.png e _trifilar.png")


if __name__ == "__main__":
    main()
