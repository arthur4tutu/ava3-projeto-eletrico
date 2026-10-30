"""Move a letra de comando de cada retorno para CIMA do meio-traço (padrão '17 a' do AVA3).

Só altera a posição das letras dos grupos de risquinhos (TEXTO ELETRICO, cor 152, uma letra).
Posição calculada pela geometria real: x do meio-traço (linha vertical em ELETRODUTOS que sobe
da linha-base) e caixas reais dos textos, para não encostar no nº do circuito.
"""
from casa_layout import caixa_texto, mover_texto, ponto_texto

FOLGA_V = 1.5   # acima do topo do meio-traço
FOLGA_H = 0.6   # distância mínima até o nº do circuito


def sobrepoe(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def mover(doc):
    ms = doc.modelspace()
    letras, numeros, textos, verticais = [], [], [], []
    for e in ms.query("TEXT"):
        if e.dxf.layer not in ("TEXTO ELETRICO", "TEXTO"):
            continue
        textos.append(e)
        s = e.dxf.text
        if e.dxf.layer == "TEXTO ELETRICO" and e.dxf.get("color", 256) == 152:
            if len(s) == 1 and s.isalpha():
                letras.append(e)
            elif s.isdigit() and abs(e.dxf.height - 5.75) < 0.01:
                numeros.append(e)
    for e in ms.query("LINE"):
        if e.dxf.layer == "ELETRODUTOS":
            a, b = e.dxf.start, e.dxf.end
            if abs(a[0] - b[0]) < 1e-6:
                verticais.append((a[0], min(a[1], b[1]), max(a[1], b[1])))

    movidas = []
    for L in letras:
        lx, ly = ponto_texto(L)
        # meio-traço: vertical de 6 (nasce na linha-base) mais próximo da letra
        cand = [v for v in verticais if abs((v[2] - v[1]) - 6.0) < 0.05]
        xr, y0, ytop = min(cand, key=lambda v: (v[0] - lx) ** 2 + (v[2] - ly) ** 2)
        # nº do circuito do mesmo agrupamento (acima do traço de fase, 5 à esquerda)
        num = min(numeros, key=lambda n: abs(ponto_texto(n)[0] - (xr - 5.0)) +
                  abs(ponto_texto(n)[1] - (ytop + 1.5 + 5.75 / 2)))
        nb = caixa_texto(num)
        cx = caixa_texto(L)
        larg = cx[2] - cx[0]
        x = xr - larg / 2                                   # centrada sobre o meio-traço
        if x < nb[2] + FOLGA_H:
            x = nb[2] + FOLGA_H                             # sem encostar no nº do circuito
        y = ytop + FOLGA_V + L.dxf.height / 2
        mover_texto(L, (x, y))
        sobe = ytop + FOLGA_V - caixa_texto(L)[1]           # letras com perna (g): sobe mais
        if sobe > 0:
            y += sobe
            mover_texto(L, (x, y))
        movidas.append((L, num, (lx, ly), (x, y), xr, ytop))

    # conferência com as caixas reais
    print(f"  letras de comando movidas: {len(movidas)}")
    probl = 0
    for L, num, antes, depois, xr, ytop in movidas:
        cb = caixa_texto(L)
        folga = cb[1] - ytop
        sobre = [t.dxf.text for t in textos if t is not L and sobrepoe(cb, caixa_texto(t))]
        if sobre or folga < FOLGA_V - 1e-6:
            probl += 1
            print(f"   ! '{L.dxf.text}' C{num.dxf.text}: base {folga:+.2f} acima do meio-traço, "
                  f"sobre outro texto: {sobre or 'nenhum'}")
    print(f"  letras acima do meio-traço, sem encostar em texto: {len(movidas) - probl} "
          f"de {len(movidas)}  |  problemas: {probl}")
    return probl
