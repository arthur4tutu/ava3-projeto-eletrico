"""Etapa 4 — CIRCUITOS (Arthur + Claude, 11/12/2026).

Lê o DXF gerado pelo pontos_na_planta.py (<nome>_pontos.dxf), onde cada ponto guarda no
XDATA "AVA3PONTO" o que ele é (luz, tomada, interruptor, luz de jardim, cômodo, W), e:

  1. divide os pontos em circuitos (regras do CLAUDE.md):
     - iluminação separada de tomada;
     - circuito de 127 V SEMPRE abaixo de 1270 W (10 A x 127 V; I_P < I_D);
     - cada banheiro com circuito próprio de tomada; cozinha, área de serviço e garagem
       (áreas molhadas) em circuitos só delas;
     - luzes do mesmo cômodo no mesmo circuito; jardim em circuito próprio;
  2. dá a letra de comando de cada luz (a, b, c... sem pular nenhuma, inclusive o "l");
  3. dimensiona cada circuito pela regra do IFES:  I_P < I_D < I_C,  I_C = I0 x FCA x FCT;
  4. reparte entre as fases A, B e C (127 V = fase-neutro), equilibrando;
  5. escreve no desenho: nº | letra nas luminárias, nº nas tomadas, "-nº- letra" nos
     interruptores; e monta o QUADRO DE CARGAS ao lado da planta (layer ELTEX00);
  6. grava o memorial de cálculo (fórmula primeiro, depois os números) e um CSV.

Uso:  python3 circuitos.py saida/<nome>_pontos.dxf
Saída: <nome>_circuitos.dxf, <nome>_circuitos.png, <nome>_quadro.csv, <nome>_memorial.txt
O DXF de pontos não é alterado.
"""
import csv
import json
import math
import os
import sys
import unicodedata

import ezdxf
from ezdxf.enums import TextEntityAlignment as AL
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
import normas

APP = "AVA3PONTO"
V = 127
LIMITE_W = 1270                       # 10 A x 127 V (decisão do Arthur)
I0, FCT = normas.ate(normas.I0_2C, 10), normas.FCT        # circuitos da casa: até 10 mm²
DISJ = [d for d in normas.DISJUNTORES if d <= 63]
# pior caso da regra dos eletrodutos (Arthur, 01/01/2027): 4 circuitos juntos; 2 chuveiros juntos
FCA_PADRAO, FCA_CHUVEIRO = normas.fca(4), normas.fca(2)
LAYER_TEXTO = "TEXTO ELETRICO"
LAYER_QUADRO = "ELTEX00"

INTIMA = ("QUARTO", "SUITE", "DORM", "BANH", "WC", "LAVABO", "CIRC", "CORREDOR", "HALL")
BANHEIRO = ("BANH", "WC", "LAVABO")
MOLHADA = ("COZINHA", "COPA", "SERVICO", "LAVAND", "GARAGEM")
LETRAS = "abcdefghijklmnopqrstuvwxyz"


def sa(t):
    t = unicodedata.normalize("NFKD", t or "")
    return "".join(ch for ch in t if not unicodedata.combining(ch)).upper()


def tem(nome, chaves):
    return any(k in sa(nome) for k in chaves)


# ----------------------------------------------------------------------------- leitura
def ler_pontos(doc):
    pts = []
    for e in doc.modelspace().query("INSERT"):
        if not e.has_xdata(APP):
            continue
        info = json.loads(e.get_xdata(APP)[0][1])
        info["ref"] = e
        info["x"], info["y"] = e.dxf.insert.x, e.dxf.insert.y
        info["rot"] = math.radians(e.dxf.rotation)
        pts.append(info)
    return pts


def unidade_m(doc):
    """Quantas unidades do desenho dá 1 metro (cm = 100, mm = 1000, m = 1)."""
    u = doc.header.get("$INSUNITS", 5)
    return {1: 39.37, 4: 1000.0, 5: 100.0, 6: 1.0}.get(u, 100.0)


# ----------------------------------------------------------------------------- divisão
def ordem_por_proximidade(comodos, centro):
    """Ordena os cômodos em sequência de vizinhos (o mais perto do anterior), começando
    pelo mais perto do 1º; assim cada circuito junta cômodos que ficam lado a lado."""
    if not comodos:
        return []
    resto = list(comodos)
    atual = resto.pop(0)
    seq = [atual]
    while resto:
        cx, cy = centro[atual]
        prox = min(resto, key=lambda n: math.hypot(centro[n][0] - cx, centro[n][1] - cy))
        resto.remove(prox)
        seq.append(prox)
        atual = prox
    return seq


def empacotar(itens):
    """itens = [(rotulo, W, [pontos])]: junta em circuitos com soma < LIMITE_W, na ordem.
    Um item sozinho acima do limite é quebrado ponto a ponto."""
    circs, atual, soma = [], [], 0
    for rot, w, pts in itens:
        if w >= LIMITE_W:
            for p in pts:
                if soma + p["W"] >= LIMITE_W and atual:
                    circs.append(atual)
                    atual, soma = [], 0
                atual.append((rot, [p]))
                soma += p["W"]
            continue
        if soma + w >= LIMITE_W and atual:
            circs.append(atual)
            atual, soma = [], 0
        atual.append((rot, pts))
        soma += w
    if atual:
        circs.append(atual)
    return circs


def dividir(pts):
    centro = {}
    for p in pts:
        centro.setdefault(p["comodo"], []).append((p["x"], p["y"]))
    centro = {k: (sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v))
              for k, v in centro.items()}

    pts = [p for p in pts if p["tipo"] != "qd"]          # o QD não é carga
    luzes = [p for p in pts if p["tipo"] == "luz"]
    jardim = [p for p in pts if p["tipo"] == "jardim"]
    tugs = [p for p in pts if p["tipo"] in ("tug", "int+tug")]

    circuitos = []

    def por_comodo(lista, filtro):
        nomes = [n for n in dict.fromkeys(p["comodo"] for p in lista) if filtro(n)]
        nomes = ordem_por_proximidade(nomes, centro)
        return [(n, sum(p["W"] for p in lista if p["comodo"] == n),
                 [p for p in lista if p["comodo"] == n]) for n in nomes]

    def add(tipo, grupos, fio, fca, curva):
        for g in grupos:
            circuitos.append({"tipo": tipo, "comodos": list(dict.fromkeys(r for r, _ in g)),
                              "pontos": [p for _, ps in g for p in ps], "fio_min": fio,
                              "fca": fca, "curva": curva})

    # iluminação: social, depois íntima (como no AVA3: "iluminação área íntima")
    zona = {p["comodo"]: p["zona"] for p in pts if p.get("zona")}
    if zona:
        # casa com hall de entrada: cada circuito fica dentro de UMA rota do quadro
        grupos_l = [lambda n, z=z: zona.get(n) == z for z in ("social", "molhado", "intimo")]
        grupos_t = [lambda n, z=z: zona.get(n) == z for z in ("social", "intimo", "molhado")]
    else:
        grupos_l = [lambda n: not tem(n, INTIMA), lambda n: tem(n, INTIMA)]
        grupos_t = grupos_l
    for fz_ in grupos_l:
        add("Iluminação", empacotar(por_comodo(luzes, fz_)), 1.5, FCA_PADRAO, "B")
    # jardim: circuito próprio, abaixo de 1270 W, fio 1,5 como toda iluminação
    # (Arthur, 11/12/2026: "o certo seria dividir e deixar iluminação 1,5 mm"; o 2,5 do
    # circuito 16 do AVA3 foi atalho da época). Só sobe a bitola se I_C não passar.
    for n in dict.fromkeys(p["comodo"] for p in jardim):
        add("Iluminação externa", empacotar(por_comodo(jardim, lambda x, n=n: x == n)), 1.5,
            FCA_PADRAO, "B")
    # tomadas secas: social, depois íntima
    seca = lambda n: not tem(n, BANHEIRO + MOLHADA)
    for fz_ in grupos_t:
        add("TUG", empacotar(por_comodo(tugs, lambda n, fz_=fz_: seca(n) and fz_(n))), 2.5,
            FCA_PADRAO, "B")
    # áreas molhadas (cozinha, serviço, garagem): só delas, curva C
    add("TUG", empacotar(por_comodo(tugs, lambda n: tem(n, MOLHADA))), 2.5, FCA_PADRAO, "C")
    # banheiros: cada um no seu circuito, curva C (circuitos 10 e 12 do AVA3)
    for n in dict.fromkeys(p["comodo"] for p in tugs if tem(p["comodo"], BANHEIRO)):
        add("TUG", empacotar(por_comodo(tugs, lambda x, n=n: x == n)), 2.5, FCA_PADRAO, "C")

    # TUEs: cada uma no seu circuito, curva C. 220 V = bipolar (2 fases). Chuveiro em
    # eletroduto próprio (FCA 0,80); ar e máquina com o FCA padrão.
    for p in [q for q in pts if q["tipo"] == "tue"]:
        sub = p.get("sub", "tue")
        nome = {"chuveiro": "TUE chuveiro", "ar": f"TUE ar {p.get('btu', '')} BTU".replace("  ", " "),
                "maquina": "TUE máq. lavar"}.get(sub, f"TUE {sub}")
        circuitos.append({"tipo": nome, "comodos": [p["comodo"]], "pontos": [p], "fio_min": 2.5,
                          "fca": FCA_CHUVEIRO if sub == "chuveiro" else FCA_PADRAO, "curva": "C",
                          "V": p.get("V", 127),
                          # chuveiro 5400 W: disjuntor 32 A 2P (CLAUDE.md, "Bitolas e circuitos
                          # já definidos") — 25 A ficaria a 98 % da carga
                          "disj_min": 32 if sub == "chuveiro" and p["W"] == 5400 else 0})

    for i, c in enumerate(circuitos, 1):
        c["n"] = i
        c["W"] = sum(p["W"] for p in c["pontos"])
        for p in c["pontos"]:
            p["circ"] = i
    return circuitos


def dimensionar(c):
    """I_P = P / V ;  I_C = I0 x FCA x FCT ;  I_P < I_D < I_C (sobe a bitola se precisar)."""
    c["V"] = c.get("V", V)
    c["Ip"] = c["W"] / c["V"]
    for fio in [f for f in I0 if f >= c["fio_min"]]:
        ic = I0[fio] * c["fca"] * FCT
        cand = [d for d in DISJ if c["Ip"] < d < ic and d >= c.get("disj_min", 0)]
        if cand:
            c["fio"], c["Ic"], c["Id"] = fio, ic, cand[0]
            return c
    raise SystemExit(f"Circuito {c['n']}: nenhuma bitola até 10 mm² atende")


def padrao(circuitos):
    """Nº de fases da casa: a menor categoria da EDP que serve (U, D ou T), com as fases já divididas.
    U (fase + neutro) não tem 220 V; em U e D a fase mais carregada tem de dar I_P < disjuntor."""
    from entrada import entrada
    total, motivo = sum(c["W"] for c in circuitos), ""
    for n in (1, 2, 3):
        if n == 1 and any(c["V"] == 220 for c in circuitos):
            motivo = "tem circuito de 220 V"
            continue
        carga = fases(circuitos, "ABC"[:n])
        cats = [c for c in normas.CATEGORIAS if c[3] == n and total <= c[1]]
        if n == 3:
            break
        if cats and len(circuitos) >= n:
            e = entrada(circuitos)
            if e["ok"]:
                break
            motivo = f"na {e['cat']}, I_P = {e['Ip']:.2f} A não fica abaixo de {e['Id']} A".replace(".", ",")
    menor = next((c for c in normas.CATEGORIAS if total <= c[1]), None)
    if menor and menor[3] < n:
        print(f"Entrada: pela carga seria {menor[0]}, mas {motivo}: passa para {n} fases.")
    return carga


def fases(circuitos, nomes="ABC"):
    """127 V = fase-neutro (1 fase); 220 V = fase-fase (metade da potência em cada fase,
    como no quadro do caderno). Maior carga primeiro, sempre onde está mais leve."""
    carga = dict.fromkeys(nomes, 0)
    pares = ("AB", "BC", "CA") if len(nomes) == 3 else ("AB",)
    for c in sorted(circuitos, key=lambda c: (-(c["V"] == 220), -c["W"])):
        if c["V"] == 220:
            par = min(pares, key=lambda pq: (max(carga[pq[0]], carga[pq[1]]),
                                                         carga[pq[0]] + carga[pq[1]], pq))
            c["fase"] = "".join(sorted(par))
            c["por_fase"] = {par[0]: c["W"] // 2, par[1]: c["W"] - c["W"] // 2}
        else:
            f = min(carga, key=lambda k: (carga[k], k))
            c["fase"] = f
            c["por_fase"] = {f: c["W"]}
        for k, w in c["por_fase"].items():
            carga[k] += w
    return carga


def letras(circuitos, pts):
    """Uma letra por comando, na ordem dos circuitos de iluminação: cômodo com 2 luzes =
    1 letra; jardim = 1 letra por tipo (arandelas / balizadores / espetos)."""
    i = 0
    cmd = {}
    for c in circuitos:
        if not c["tipo"].startswith("Ilumina"):
            continue
        for p in c["pontos"]:
            chave = (p["comodo"], p.get("sub", "luz"))
            if chave not in cmd:
                # o "l" minúsculo da ROMANS é só um risco e some ao lado da linha da luminária
                # (Arthur, 22/12/2026: "Quarto 2 não tem letra na lâmpada"): escreve L maiúsculo
                cmd[chave] = LETRAS[i % 26].replace("l", "L")
                i += 1
            p["letra"] = cmd[chave]
    # interruptores: a letra das luzes do cômodo que ele comanda; circuito = o das luzes
    for p in pts:
        if p["tipo"] not in ("int", "int+tug"):
            continue
        alvo = p.get("comanda", p["comodo"])
        ls = sorted({v for (n, _), v in cmd.items() if n == alvo}, key=str.lower)
        p["letra"] = ",".join(ls) if ls else "?"
        luz = next((q for q in pts if q.get("comodo") == alvo
                    and q["tipo"] in ("luz", "jardim") and "circ" in q), None)
        p["circ_cmd"] = luz["circ"] if luz else None
    return cmd


# ----------------------------------------------------------------------------- desenho
def escrever(doc, pts, circuitos, m):
    ms = doc.modelspace()
    if LAYER_TEXTO not in doc.layers:
        doc.layers.add(LAYER_TEXTO, color=152)
    esc = m / 100.0
    textos = []          # caixas já ocupadas (x, y, meia-largura, meia-altura)

    def livre(x, y, w, h):
        return all(abs(x - a) > (w + b) or abs(y - c) > (h + d) for a, c, b, d in textos)

    def txt(s, x, y, h, cor=None, al=AL.MIDDLE_CENTER):
        at = {"layer": LAYER_TEXTO}
        if cor:
            at["color"] = cor
        ms.add_text(s, height=h, dxfattribs=at).set_placement((x, y), align=al)
        textos.append((x, y, 0.45 * h * len(s), 0.6 * h))

    # textos que já existem (potências) entram como ocupados
    for t in ms.query(f'TEXT[layer=="{LAYER_TEXTO}"]'):
        p = t.dxf.align_point if t.dxf.hasattr("align_point") else t.dxf.insert
        textos.append((p.x, p.y, 0.45 * t.dxf.height * len(t.dxf.text), 0.6 * t.dxf.height))

    for p in pts:
        x, y, r = p["x"], p["y"], p["rot"]
        nx, ny = math.cos(r), math.sin(r)
        if p["tipo"] == "luz":
            R = 0.25 * 71.144 * esc
            h = 5.4 * esc
            txt(str(p["circ"]), x - R * 0.33, y + R * 0.42, h)
            txt(p["letra"], x + R * 0.33, y + R * 0.42, h)
        elif p["tipo"] == "jardim":
            h = 5.75 * esc
            s = f"{p['circ']} {p['letra']}"
            for dx, dy in ((0, 0.22 * m), (0, -0.30 * m), (0.30 * m, 0), (-0.30 * m, 0)):
                if livre(x + dx, y + dy, 0.45 * h * len(s), 0.6 * h):
                    txt(s, x + dx, y + dy, h)
                    break
            else:
                txt(s, x, y + 0.22 * m, h)
        elif p["tipo"] in ("tug", "int+tug", "tue"):
            # nº do circuito (ciano) fora do triângulo, ao lado da ponta
            h = 9.64 * esc
            s = str(p["circ"])
            base = 0.20 * m
            for lado in (1, -1):
                tx = x + nx * base - ny * lado * 0.16 * m
                ty = y + ny * base + nx * lado * 0.16 * m
                if livre(tx, ty, 0.45 * h * len(s), 0.6 * h):
                    break
            txt(s, tx, ty, h, cor=4)
        if p["tipo"] in ("int", "int+tug"):
            h = 5.75 * esc
            s = f"-{p['circ_cmd'] or '?'}- {p['letra']}"
            dist = 0.62 if p["tipo"] == "int+tug" else 0.24
            for lado in (0, 1, -1):
                tx = x + nx * dist * m - ny * lado * 0.18 * m
                ty = y + ny * dist * m + nx * lado * 0.18 * m
                if livre(tx, ty, 0.45 * h * len(s), 0.6 * h):
                    break
            txt(s, tx, ty, h)


def lugar_livre(doc, m, x0, y0, larg, alt):
    """Procura, andando para a direita (e depois para baixo), um retângulo vazio do
    desenho para o quadro de cargas — nada de quadro em cima de outra coisa."""
    from ezdxf import bbox
    caixas = []
    for e in doc.modelspace():
        try:
            b = bbox.extents([e], fast=True)
        except Exception:
            continue
        if b.has_data:
            caixas.append((b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y))

    def vazio(x, y):
        return all(bx1 < x or bx0 > x + larg or by1 < y - alt or by0 > y
                   for bx0, by0, bx1, by1 in caixas)
    for j in range(0, 40):
        for i in range(0, 60):
            x, y = x0 + i * 1.0 * m, y0 - j * 2.0 * m
            if vazio(x, y):
                return (x, y)
    return (x0, y0)


def quadro(doc, circuitos, carga, m, origem, fator=1.0):
    """Quadro de cargas no padrão do AVA3 (layer ELTEX00), sem escala. Devolve (largura, altura)."""
    from casa_layout import largura_romans
    ms = doc.modelspace()
    if LAYER_QUADRO not in doc.layers:
        doc.layers.add(LAYER_QUADRO, color=2)
    esc = m / 100.0 * fator
    h = 9.0 * esc
    cols = [("CIRC.", 32), ("DESCRIÇÃO / LOCAL", 330), ("TENSÃO", 52), ("POT. (W)", 58),
            ("I_P (A)", 52), ("FIO (mm²)", 60), ("TERRA", 48), ("FCA", 40), ("I_C (A)", 52),
            ("DISJ.", 55)] + [(f"{k} (W)", 50) for k in carga]
    lin_h = 18 * esc
    x0, y0 = origem
    larg = sum(w for _, w in cols) * esc
    linhas = [[c[0] for c in cols]]
    for c in circuitos:
        locais = ", ".join(n.split(" - ")[-1].strip().title() for n in c["comodos"])
        desc = f"{c['tipo']} - {locais}"
        fa = {k: str(c["por_fase"].get(k, "")) for k in carga}
        linhas.append([str(c["n"]), desc, f"{c['V']} V", str(c["W"]),
                       f"{c['Ip']:.2f}".replace(".", ","), f"{c['fio']:g}".replace(".", ","),
                       f"{c['fio']:g}".replace(".", ","),       # terra = fase (Tab. 58, até 16 mm²)
                       f"{c['fca']:.2f}".replace(".", ","), f"{c['Ic']:.2f}".replace(".", ","),
                       f"{c['Id']} A {c['curva']}", *fa.values()])
    total = sum(c["W"] for c in circuitos)
    # disjuntor geral (entrada EDP), na linha do total
    try:
        from entrada import entrada
        ge = entrada(circuitos)
        g = [f"TOTAL / DISJUNTOR GERAL (EDP {ge['cat']})", {1: "127 V 1F", 2: "220 V 2F", 3: "220 V 3F"}[ge["polos"]], f"{ge['Ip']:.2f}".replace(".", ","),
             str(ge["fio"]), str(ge["terra"] or "?????"), "1,00", f"{ge['Ic']:.2f}".replace(".", ",") if ge["Ic"] else "?????",
             f"{ge['Id']} A"]
    except SystemExit as ex:
        print(f"  ! disjuntor geral fora do quadro: {ex}")
        g = ["TOTAL", "", "", "", "", "", "", ""]
    linhas.append(["", g[0], g[1], str(total), *g[2:],
                   *map(str, carga.values())])
    ms.add_text("QUADRO DE CARGAS", height=14 * esc, dxfattribs={"layer": LAYER_QUADRO}) \
        .set_placement((x0, y0 + 10 * esc), align=AL.BOTTOM_LEFT)
    n = len(linhas)
    for i in range(n + 1):
        y = y0 - i * lin_h
        ms.add_line((x0, y), (x0 + larg, y), dxfattribs={"layer": LAYER_QUADRO})
    x = x0
    for _, w in cols + [("", 0)]:
        ms.add_line((x, y0), (x, y0 - n * lin_h), dxfattribs={"layer": LAYER_QUADRO})
        x += w * esc
    for i, lin in enumerate(linhas):
        x = x0
        for (titulo, w), val in zip(cols, lin):
            al = AL.MIDDLE_LEFT if titulo.startswith("DESCR") else AL.MIDDLE_CENTER
            px = x + 4 * esc if al == AL.MIDDLE_LEFT else x + w * esc / 2
            # largura REAL da romans.shx: texto que passaria da célula é estreitado, nunca cortado
            real = largura_romans(val, h, "Standard", doc) if val else 0
            ms.add_text(val, height=h, dxfattribs={
                "layer": LAYER_QUADRO, "width": min(1.0, (w - 6) * esc / real) if real else 1.0}).set_placement(
                (px, y0 - (i + 0.5) * lin_h), align=al)
            x += w * esc
    ms.add_text("SEM ESCALA", height=8 * esc, dxfattribs={"layer": LAYER_QUADRO}).set_placement(
        (x0, y0 - n * lin_h - 14 * esc), align=AL.TOP_LEFT)
    return larg, n * lin_h


def memorial(circuitos, carga, destino):
    L = ["MEMORIAL DE CÁLCULO — CIRCUITOS (método do IFES: I_P < I_D < I_C)",
         f"Tabelas: {normas.NBR}", "", "Fórmulas:", "  I_P = P / V", f"  I_C = I0 x FCA x FCT   (FCT = {FCT:.2f}, {normas.TEMPERATURA_C} °C)".replace(".", ","),
         "  Disjuntor: menor valor comercial com I_P < I_D < I_C (mínimo 10 A)",
         f"  Limite por circuito de 127 V: abaixo de {LIMITE_W} W (10 A x 127 V)", ""]
    f = lambda v: f"{v:.2f}".replace(".", ",")
    for c in circuitos:
        L += [f"Circuito {c['n']} — {c['tipo']}: {', '.join(c['comodos'])}",
              f"  P = {c['W']} W  ({len(c['pontos'])} pontos)  | fase {c['fase']}",
              f"  I_P = P / V = {c['W']} / {c['V']} = {f(c['Ip'])} A",
              f"  I_C = I0 x FCA x FCT = {f(I0[c['fio']])} x {f(c['fca'])} x {f(FCT)} = {f(c['Ic'])} A"
              f"   (fio {c['fio']:g} mm²)".replace(".", ","),
              f"  {f(c['Ip'])} < {c['Id']} < {f(c['Ic'])}  OK  -> disjuntor {c['Id']} A curva {c['curva']}",
              ""]
    tot = sum(c["W"] for c in circuitos)
    L += ["Fases: " + ", ".join(f"{k} = {w} W" for k, w in carga.items()),
          f"Conferência: {' + '.join(carga)} = {sum(carga.values())} W = total {tot} W"]
    open(destino, "w", encoding="utf-8").write("\n".join(L) + "\n")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    ent = sys.argv[1]
    base = ent[:-len("_pontos.dxf")] if ent.endswith("_pontos.dxf") else os.path.splitext(ent)[0]
    doc = ezdxf.readfile(ent)
    m = unidade_m(doc)
    pts = ler_pontos(doc)
    if not pts:
        raise SystemExit("Nenhum ponto com XDATA AVA3PONTO — rode o pontos_na_planta.py de novo.")
    circuitos = dividir(pts)
    for c in circuitos:
        dimensionar(c)
    carga = padrao(circuitos)
    letras(circuitos, pts)
    escrever(doc, pts, circuitos, m)
    # cada ponto guarda o seu circuito/letra (o eletrodutos.py lê isso) e o quadro vai num
    # JSON ao lado (tensão, fio, FCA adotado de cada circuito)
    for p in pts:
        info = {k: v for k, v in p.items() if k not in ("ref", "x", "y", "rot")}
        p["ref"].set_xdata(APP, [(1000, json.dumps(info, ensure_ascii=False))])

    xs = [p["x"] for p in pts]
    ys = [p["y"] for p in pts]
    quadro(doc, circuitos, carga, m, lugar_livre(doc, m, max(xs) + 2.0 * m, max(ys),
                                                  larg=9.4 * m, alt=(len(circuitos) + 4) * 0.2 * m))

    print(f"{'Nº':>3} {'Tipo':<19} {'Local':<38} {'W':>5} {'I_P':>6} {'fio':>4} {'FCA':>5} "
          f"{'I_C':>6} {'disj':>7} fase")
    for c in circuitos:
        print(f"{c['n']:>3} {c['tipo']:<19} {', '.join(c['comodos'])[:38]:<38} {c['W']:>5} "
              f"{c['Ip']:>6.2f} {c['fio']:>4g} {c['fca']:>5.2f} {c['Ic']:>6.2f} "
              f"{str(c['Id']) + 'A ' + c['curva']:>7} {c['fase']}")
    tot = sum(c["W"] for c in circuitos)
    print("Fases: " + " ".join(f"{k}={w}" for k, w in carga.items()) + f"  |  {'+'.join(carga)} = "
          f"{sum(carga.values())} = total {tot}")
    assert sum(carga.values()) == tot
    assert all(c["W"] < LIMITE_W or c["V"] != 127 or c["Id"] > 10 for c in circuitos)

    sem_letra = [p for p in pts if p["tipo"] in ("int", "int+tug") and p["letra"] == "?"]
    if sem_letra:
        print(f"  ! {len(sem_letra)} interruptor(es) sem luz para comandar — conferir")

    doc.saveas(base + "_circuitos.dxf")
    with open(base + "_quadro.csv", "w", newline="", encoding="utf-8") as fcsv:
        w = csv.writer(fcsv, delimiter=";")
        w.writerow(["Circuito", "Tipo", "Local", "Tensão (V)", "Potência (W)", "I_P (A)",
                    "Fio (mm²)", "FCA", "FCT", "I_C (A)", "Disjuntor (A)", "Curva", "Fase"])
        for c in circuitos:
            w.writerow([c["n"], c["tipo"], ", ".join(c["comodos"]), c["V"], c["W"],
                        f"{c['Ip']:.2f}", c["fio"], c["fca"], FCT, f"{c['Ic']:.2f}", c["Id"],
                        c["curva"], c["fase"]])
    memorial(circuitos, carga, base + "_memorial.txt")
    json.dump([{k: c[k] for k in ("n", "tipo", "comodos", "V", "W", "fio", "fca", "Id", "curva", "fase")}
               for c in circuitos], open(base + "_circuitos.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    try:
        from pontos_na_planta import _png_cad
        _png_cad(base + "_circuitos.dxf", base + "_circuitos.png",
                 (min(xs) - 0.5 * m, min(ys) - 0.5 * m, max(xs) + 0.5 * m, max(ys) + 0.5 * m), m)
    except Exception as ex:                                     # a figura é só conferência
        print("  (figura não gerada:", ex, ")")
    print(f"Salvo: {base}_circuitos.dxf, _circuitos.png, _quadro.csv e _memorial.txt")


if __name__ == "__main__":
    main()
