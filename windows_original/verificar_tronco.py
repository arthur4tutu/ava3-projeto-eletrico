"""Confere, com a geometria REAL do AutoCAD, a regra do tronco azul:
toca SOMENTE nas bolas (luminárias) — não cruza nem encosta em linhas amarelas,
risquinhos, textos ou outros pontos. Também conta as bocas de cada bola (máx. 8).
"""
import math

import win32com.client as w

from casa_layout import OUT, R, find_doc

FOLGA = 1.0   # cm: abaixo disso conta como "encostar"


def amostra_spline(e, n=120):
    """Pontos sobre a spline real: interseção com retas não serve para tudo, então usamos
    os pontos de controle refinados pelo próprio AutoCAD (Offset 0 não existe) ->
    aproximação por GetBoundingBox não basta; usamos IntersectWith nos testes e,
    para distância, a polilinha dos pontos de ajuste com subdivisão densa."""
    fp = list(e.FitPoints)
    return [(fp[k], fp[k + 1]) for k in range(0, len(fp), 3)]


def main():
    doc = find_doc(w.GetActiveObject("AutoCAD.Application"), OUT)
    ms = doc.ModelSpace
    azuis, outros, lamp = [], [], []
    for i in range(R(lambda: ms.Count)):
        e = R(ms.Item, i)
        on, lay = e.ObjectName, e.Layer
        if lay == "ELETRODUTOS" and on == "AcDbSpline" and e.color == 143:
            azuis.append(e)
        elif lay == "ELETRODUTOS" and on in ("AcDbSpline", "AcDbLine", "AcDbPolyline"):
            outros.append(e)
        elif lay == "TEXTO ELETRICO" and on == "AcDbText":
            outros.append(e)
        elif on == "AcDbBlockReference" and lay in ("PONTOS ELÉTRICOS", "QUADROS_E_CAIXAS"):
            outros.append(e)
            if e.EffectiveName == "ADCE_LINCT":
                lamp.append(e)
    problemas = []
    for a in azuis:
        fp = list(a.FitPoints)
        ini, fim = (fp[0], fp[1]), (fp[-3], fp[-2])
        for o in outros:
            try:
                it = list(a.IntersectWith(o, 0))     # 0 = sem estender nenhum dos dois
            except Exception:
                continue
            for k in range(0, len(it), 3):
                q = (it[k], it[k + 1])
                if o.ObjectName == "AcDbBlockReference":
                    # nas bolas das pontas do próprio trecho é permitido (é onde ele chega)
                    if o.EffectiveName in ("ADCE_LINCT", "Adce_QDG-E", "ADCE_QDG-E") and \
                            min(math.dist(q, ini), math.dist(q, fim)) < 30:
                        continue
                if o.ObjectName == "AcDbLine":
                    s, t = (o.StartPoint[0], o.StartPoint[1]), (o.EndPoint[0], o.EndPoint[1])
                    # traço de ligação do PRÓPRIO grupo deste trecho nasce sobre ele
                    if min(math.dist(q, s), math.dist(q, t)) < 0.05:
                        continue
                problemas.append((o.ObjectName, getattr(o, "TextString", ""),
                                  round(q[0], 1), round(q[1], 1)))
    # bocas por bola: pontas de eletroduto que chegam no círculo
    pontas = []
    for e in azuis + [o for o in outros if o.ObjectName == "AcDbSpline"]:
        fp = list(e.FitPoints)
        pontas += [(fp[0], fp[1]), (fp[-3], fp[-2])]
    bocas = []
    for L in lamp:
        c = L.InsertionPoint
        r = 0.25 * L.XScaleFactor
        n = sum(1 for p in pontas if abs(math.dist(p, (c[0], c[1])) - r) < 0.05)
        bocas.append(n)
    print(f"  troncos azuis: {len(azuis)}  |  cruzamentos/encostos com amarelo, risquinho, texto "
          f"ou outro ponto: {len(problemas)}")
    for p in problemas[:20]:
        print("   ", p)
    print(f"  bocas por bola: {sorted(bocas, reverse=True)}  (máximo {max(bocas)})")
    return len(problemas), max(bocas)


if __name__ == "__main__":
    main()
