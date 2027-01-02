"""QUEDA DE TENSÃO de cada circuito, do QD até o ponto mais longe (método do curso).

    dV  = 2 x I_P x L x (R x cos + X x sen) / 1000        (L em m; R e X em ohm/km)
    dV% = dV x 100 / V <= 4 %                             (NBR 5410, 6.2.7.2)

O comprimento sai do desenho (eletrodutos.py): eletrodutos no teto, subida do QD e descida até a altura
do ponto. A carga toda é contada no ponto mais longe, que é o pior caso. A subida e a descida dependem do
PÉ-DIREITO, que só o projetista informa (--pe-direito). Sem ele, não inventa: diz até que pé-direito
cada circuito passa.

    python3 queda.py      confere a conta com os exemplos do caderno
"""
import normas

LIMITE = 4.0                                  # %
PADRAO, RESISTIVO = (0.90, 0.44), (1.00, 0.00)      # cos, sen: padrão do curso; chuveiro
H_QD = 1.50                                   # alturas do projeto (docs/regras/pontos.md), em m
H_ARANDELA = 2.50


def br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def altura(bloco, tipo):
    """Altura do ponto (m); None = no teto."""
    if tipo == "luz":
        return None
    nome = bloco.upper()
    return 0.30 if nome.startswith("ADCE_TB") else 2.00 if nome.startswith("ADCE_TA") else 1.30


def fator(c, cos_sen=None):
    """Volts por metro de circuito."""
    cos, sen = cos_sen or (RESISTIVO if "chuveiro" in c["tipo"] else PADRAO)
    r, x = normas.RX[c["fio"]]
    return 2 * c["W"] / c["V"] * (r * cos + x * sen) / 1000


def analisar(circs, caminhos, pe_direito=None):
    """caminhos: {nº: [(metros fixos, nº de vezes que o pé-direito entra, ponto)]}: L = fixos + n x pé-direito.
    Devolve, por circuito: L, dV e dV% no ponto mais longe (com pé-direito), e o maior pé-direito que passa."""
    saida = []
    for n in sorted(circs):
        c = circs[n]
        if not caminhos.get(n):
            raise SystemExit(f"Queda de tensão: não achei o caminho do circuito {n} no desenho.")
        k = fator(c)
        l_max = LIMITE / 100 * c["V"] / k
        item = dict(n=n, L_max=l_max, pd_max=min((l_max - a) / v for a, v, _ in caminhos[n]))
        if pe_direito:
            L, ponto = max((a + v * pe_direito, p) for a, v, p in caminhos[n])
            item.update(L=L, ponto=ponto, dV=k * L, pct=k * L * 100 / c["V"])
        else:
            # o ponto que limita: o que deixa o menor pé-direito
            a, v, ponto = min(caminhos[n], key=lambda t: (l_max - t[0]) / t[1])
            item.update(fixo=a, vezes=v, ponto=ponto)
        saida.append(item)
    return saida


def texto(circs, itens, pe_direito=None):
    L = ["QUEDA DE TENSÃO POR CIRCUITO (limite 4 %, NBR 5410, 6.2.7.2)", "",
         "dV = 2 x I_P x L x (R x cos + X x sen) / 1000        dV% = dV x 100 / V",
         "cos = 0,90 e sen = 0,44 (padrão do curso); chuveiro: cos = 1 e sen = 0.",
         "L = do QD ao ponto mais longe, com a carga toda nele (pior caso).", ""]
    for i in itens:
        c = circs[i["n"]]
        r, x = normas.RX[c["fio"]]
        cos, sen = RESISTIVO if "chuveiro" in c["tipo"] else PADRAO
        L.append(f"Circuito {i['n']} - {c['tipo']} ({c['W']} W, {c['V']} V, {br(c['fio'], 1)} mm²), até {i['ponto']}")
        if pe_direito:
            L += [f"  dV = 2 x {br(c['W'] / c['V'])} x {br(i['L'], 1)} x ({br(r)} x {br(cos)} + {br(x)} x {br(sen)}) / 1000"
                  f" = {br(i['dV'])} V",
                  f"  dV% = {br(i['dV'])} x 100 / {c['V']} = {br(i['pct'])} %  " + ("OK" if i["pct"] <= LIMITE else "NÃO PASSA")]
        else:
            sinal = "-" if i["fixo"] < 0 else "+"
            L += [f"  L = {i['vezes']} x pé-direito {sinal} {br(abs(i['fixo']), 1)} m     L máximo = {br(i['L_max'], 1)} m",
                  f"  passa até o pé-direito de {br(i['pd_max'])} m"]
        L.append("")
    pior = min(itens, key=lambda i: i["pd_max"])
    if pe_direito:
        ruins = [str(i["n"]) for i in itens if i["pct"] > LIMITE]
        alto = max(itens, key=lambda i: i["pct"])
        L.append(f"QUEDA: pé-direito {br(pe_direito)} m. " + (
            f"Não passa: circuito(s) {', '.join(ruins)}." if ruins else
            f"Todos passam; o maior é o circuito {alto['n']}, com {br(alto['pct'])} %."))
    else:
        L.append(f"QUEDA: pé-direito não informado. Todos os circuitos passam até {br(pior['pd_max'])} m de pé-direito "
                 f"(limite do circuito {pior['n']}).")
    return L


if __name__ == "__main__":
    # exemplos 1 e 2 do caderno do Arthur (cos 0,92, sen 0,39, 2,5 mm²)
    for w, v, metros, dv, pct in ((1200, 127, 20, 3.11, 2.45), (2000, 220, 10, 1.49, 0.68)):
        d = fator(dict(W=w, V=v, fio=2.5, tipo="TUG"), (0.92, 0.39)) * metros
        assert abs(d - dv) < 0.01 and abs(d * 100 / v - pct) < 0.01, (d, dv)
    # com e sem pé-direito têm de concordar: no limite achado, a queda é 4 %
    cs = {1: dict(W=880, V=127, fio=1.5, tipo="Iluminação")}
    pd = analisar(cs, {1: [(10.0, 2, "x")]})[0]["pd_max"]
    assert abs(analisar(cs, {1: [(10.0, 2, "x")]}, pd)[0]["pct"] - LIMITE) < 1e-9
    print("Queda de tensão conferida com os exemplos do caderno.")
