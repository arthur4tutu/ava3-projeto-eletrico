"""SOMENTE LEITURA (cópia do AVA3 via ObjectDBX): geometria exata da fiação.

Extrai, em janelas pequenas, linhas/polilinhas/textos com layer, cor e medidas,
para copiar o padrão dos risquinhos F/N/T/R, numeração e eletrodutos.
"""
import collections
import math
import sys

import win32com.client as w

from casa_layout import AVA3_COPIA

JANELAS = {
    "grupo '5' (F N T) suíte": (100720, -6845, 100762, -6812),
    "grupo '17 5 7' suíte": (100727, -6900, 100790, -6875),
    "retorno '17 a'": (100735, -6965, 100800, -6945),
    "luminária suíte (17 a 160W)": (100600, -6875, 100650, -6850),
}


def main():
    acad = w.GetActiveObject("AutoCAD.Application")
    x = acad.GetInterfaceObject("ObjectDBX.AxDbDocument.26")
    x.Open(AVA3_COPIA)
    ms = x.ModelSpace
    ents = []
    for i in range(ms.Count):
        e = ms.Item(i)
        try:
            (a, b, _), (c, d, _) = e.GetBoundingBox()
        except Exception:
            continue
        ents.append((e, a, b, c, d))
    lay_color = {x.Layers.Item(i).Name: x.Layers.Item(i).Color for i in range(x.Layers.Count)}

    for nome, (X1, Y1, X2, Y2) in JANELAS.items():
        print(f"\n=== {nome} ===")
        for e, a, b, c, d in ents:
            if a < X1 or c > X2 or b < Y1 or d > Y2:
                continue
            on = e.ObjectName
            col = e.color if e.color != 256 else f"BYLAYER({lay_color[e.Layer]})"
            if on == "AcDbLine":
                p, q = e.StartPoint, e.EndPoint
                print(f"  LINE  {e.Layer:<16} cor={col} ({p[0]-X1:6.2f},{p[1]-Y1:6.2f})->"
                      f"({q[0]-X1:6.2f},{q[1]-Y1:6.2f}) L={e.Length:.2f}")
            elif on == "AcDbPolyline":
                cc = e.Coordinates
                pts = [(round(cc[k] - X1, 2), round(cc[k + 1] - Y1, 2)) for k in range(0, len(cc), 2)]
                print(f"  PLINE {e.Layer:<16} cor={col} {pts}")
            elif on in ("AcDbText", "AcDbMText"):
                p = e.InsertionPoint
                print(f"  TEXT  {e.Layer:<16} cor={col} ({p[0]-X1:6.2f},{p[1]-Y1:6.2f}) h={e.Height:.2f} "
                      f"est={e.StyleName} '{e.TextString}'")
            elif on == "AcDbBlockReference":
                p = e.InsertionPoint
                print(f"  BLOCO {e.Layer:<16} {e.EffectiveName} ({p[0]-X1:.2f},{p[1]-Y1:.2f}) "
                      f"esc={e.XScaleFactor:.2f}")
            else:
                print(f"  {on} {e.Layer} cor={col}")

    # cores/tipos das linhas longas de eletroduto (azul x amarelo)
    print("\n=== eletrodutos longos na planta (layer, cor, tipo) ===")
    cnt = collections.Counter()
    for e, a, b, c, d in ents:
        if not (100440 < a and c < 101520 and -7830 < b and d < -6390):
            continue
        if e.ObjectName in ("AcDbLine", "AcDbPolyline", "AcDbSpline") and max(c - a, d - b) > 60:
            col = e.color if e.color != 256 else f"BYLAYER({lay_color[e.Layer]})"
            cnt[(e.Layer, str(col), e.ObjectName, e.Linetype)] += 1
    for k, v in cnt.most_common():
        print("  ", k, v)


if __name__ == "__main__":
    main()
