"""Move a letra de comando de cada retorno para CIMA do meio-traço (padrão '17 a' do AVA3).

Só altera a posição das letras dos grupos de risquinhos (TEXTO ELETRICO, cor 152, uma letra).
Posição calculada pela geometria real: x do meio-traço (linha vertical em ELETRODUTOS que sobe
da linha-base) e caixas reais dos textos (GetBoundingBox), para não encostar no nº do circuito.
"""
import win32com.client as w

from casa_layout import OUT, P, R, find_doc

FOLGA_V = 1.5   # acima do topo do meio-traço
FOLGA_H = 0.6   # distância mínima até o nº do circuito


def caixa(e):
    (x1, y1, _), (x2, y2, _) = e.GetBoundingBox()
    return (x1, y1, x2, y2)


def sobrepoe(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def main():
    doc = find_doc(w.GetActiveObject("AutoCAD.Application"), OUT)
    if mover(doc) == 0:
        R(doc.Save)
        print("Salvo:", doc.FullName)
    else:
        print("NÃO salvei — revisar.")


def mover(doc):
    ms = doc.ModelSpace
    letras, numeros, textos, verticais = [], [], [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        on, lay = e.ObjectName, e.Layer
        if on == "AcDbText" and lay in ("TEXTO ELETRICO", "TEXTO"):
            textos.append(e)
            s = e.TextString
            if lay == "TEXTO ELETRICO" and e.color == 152:
                if len(s) == 1 and s.isalpha():
                    letras.append(e)
                elif s.isdigit() and abs(e.Height - 5.75) < 0.01:
                    numeros.append(e)
        elif on == "AcDbLine" and lay == "ELETRODUTOS":
            a, b = e.StartPoint, e.EndPoint
            if abs(a[0] - b[0]) < 1e-6:
                verticais.append((a[0], min(a[1], b[1]), max(a[1], b[1])))

    movidas = []
    for L in letras:
        p = L.TextAlignmentPoint
        lx, ly = p[0], p[1]
        # meio-traço: vertical de 6 (nasce na linha-base) mais próximo da letra
        cand = [v for v in verticais if abs((v[2] - v[1]) - 6.0) < 0.05]
        xr, y0, ytop = min(cand, key=lambda v: (v[0] - lx) ** 2 + (v[2] - ly) ** 2)
        # nº do circuito do mesmo agrupamento (acima do traço de fase, 5 à esquerda)
        num = min(numeros, key=lambda n: abs(n.TextAlignmentPoint[0] - (xr - 5.0)) +
                  abs(n.TextAlignmentPoint[1] - (ytop + 1.5 + 5.75 / 2)))
        nb = caixa(num)
        cx = caixa(L)
        larg = cx[2] - cx[0]
        x = xr - larg / 2                                   # centrada sobre o meio-traço
        if x < nb[2] + FOLGA_H:
            x = nb[2] + FOLGA_H                             # sem encostar no nº do circuito
        y = ytop + FOLGA_V + L.Height / 2
        R(setattr, L, "TextAlignmentPoint", P(x, y))
        sobe = ytop + FOLGA_V - caixa(L)[1]                 # letras com perna (g): sobe mais
        if sobe > 0:
            y += sobe
            R(setattr, L, "TextAlignmentPoint", P(x, y))
        movidas.append((L, num, (lx, ly), (x, y), xr, ytop))

    # conferência com as caixas reais
    print(f"  letras de comando movidas: {len(movidas)}")
    probl = 0
    for L, num, antes, depois, xr, ytop in movidas:
        cb = caixa(L)
        folga = cb[1] - ytop
        sobre = [t.TextString for t in textos if t is not L and sobrepoe(cb, caixa(t))]
        if sobre or folga < FOLGA_V - 1e-6:
            probl += 1
        print(f"   '{L.TextString}' C{num.TextString}: ({antes[0]:.1f},{antes[1]:.1f}) -> "
              f"({depois[0]:.1f},{depois[1]:.1f})  base real da letra {folga:+.2f} acima do "
              f"meio-traço (x da letra {cb[0]:.1f}..{cb[2]:.1f}, traço em {xr:.1f})  |  "
              f"sobre outro texto: {sobre or 'nenhum'}")
    print(f"  problemas: {probl}")
    return probl


if __name__ == "__main__":
    main()
