"""Gera um PNG de conferência do casa_teste.dwg (somente leitura).

Desenha linhas, arcos, círculos, polilinhas, textos e o conteúdo dos blocos
(expandindo a definição com escala/rotação/posição da inserção).
Uso: python render_png.py [saida.png] [xmin ymin xmax ymax]
"""
import math
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import win32com.client as w

from casa_layout import OUT, find_doc

PT_UNIT = 1.0
ACI = {1: "red", 2: "#c9a400", 3: "green", 4: "c", 5: "blue", 6: "m", 7: "black", 8: "gray", 9: "silver"}


def aci_rgb(c):
    """Aproximação da paleta ACI do AutoCAD (10..249)."""
    import colorsys
    if c in ACI:
        return ACI[c]
    if 10 <= c <= 249:
        h = ((c // 10) - 1) * 15 / 360.0
        sub = c % 10
        v = [1.0, 0.8, 0.6, 0.5, 0.3][sub // 2]
        s = 1.0 if sub % 2 == 0 else 0.5
        return colorsys.hsv_to_rgb(h, s, v * 0.85)
    return "dimgray"


def color(doc, e, inherit="black"):
    c = e.color
    if c == 256:  # ByLayer
        c = doc.Layers.Item(e.Layer).Color
    if c == 0:
        return inherit
    return aci_rgb(c)


def draw(doc, ax, ents, T, depth=0, inherit="black"):
    def tp(p):
        x, y = p[0], p[1]
        ox, oy, sx, sy, r = T
        xr, yr = x * sx, y * sy
        return (ox + xr * math.cos(r) - yr * math.sin(r), oy + xr * math.sin(r) + yr * math.cos(r))

    for e in ents:
        on = e.ObjectName
        col = color(doc, e, inherit)
        try:
            if on == "AcDbLine":
                a, b = tp(e.StartPoint), tp(e.EndPoint)
                ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=0.4)
            elif on == "AcDbPolyline":
                c = e.Coordinates
                vs = [(c[i], c[i + 1]) for i in range(0, len(c), 2)]
                if e.Closed:
                    vs.append(vs[0])
                pts = [tp(vs[0])]
                for j in range(len(vs) - 1):
                    b = e.GetBulge(j)
                    (x1, y1), (x2, y2) = vs[j], vs[j + 1]
                    if abs(b) > 1e-9:  # segmento em arco: amostra a curva
                        th = 4 * math.atan(b)              # ângulo do arco (+ = anti-horário)
                        ch = math.hypot(x2 - x1, y2 - y1)
                        ux, uy = (x2 - x1) / ch, (y2 - y1) / ch
                        dist = (ch / 2) / math.tan(th / 2)  # centro à esquerda da corda
                        ccx = (x1 + x2) / 2 - uy * dist
                        ccy = (y1 + y2) / 2 + ux * dist
                        r = math.hypot(x1 - ccx, y1 - ccy)
                        a0 = math.atan2(y1 - ccy, x1 - ccx)
                        for k in range(1, 17):
                            a = a0 + th * k / 16
                            pts.append(tp((ccx + r * math.cos(a), ccy + r * math.sin(a))))
                    else:
                        pts.append(tp((x2, y2)))
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=0.4)
            elif on in ("AcDbArc", "AcDbCircle"):
                c, r = e.Center, e.Radius
                a1, a2 = (e.StartAngle, e.EndAngle) if on == "AcDbArc" else (0, 2 * math.pi)
                if a2 < a1:
                    a2 += 2 * math.pi
                n = 24
                pts = [tp((c[0] + r * math.cos(a1 + (a2 - a1) * k / n),
                           c[1] + r * math.sin(a1 + (a2 - a1) * k / n))) for k in range(n + 1)]
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=0.4)
            elif on in ("AcDbText", "AcDbAttribute", "AcDbMText"):
                s = e.TextString
                if not s.strip():
                    continue
                if on == "AcDbText" and e.Alignment != 0:
                    p = tp(e.TextAlignmentPoint)
                    ha = {9: "left", 11: "right", 2: "right"}.get(e.Alignment, "center")
                    va = "center"
                else:
                    p, ha, va = tp(e.InsertionPoint), "left", "bottom"
                ax.text(p[0], p[1], s, fontsize=max(e.Height * T[2] * PT_UNIT * 0.8, 1.0), color=col,
                        ha=ha, va=va, rotation=math.degrees(e.Rotation + T[4]),
                        rotation_mode="anchor")
            elif on == "AcDbBlockReference" and depth < 3:
                p = tp(e.InsertionPoint)
                b = doc.Blocks.Item(e.Name)
                sub = (p[0], p[1], e.XScaleFactor * T[2], e.YScaleFactor * T[3], e.Rotation + T[4])
                draw(doc, ax, [b.Item(i) for i in range(b.Count)
                               if b.Item(i).ObjectName != "AcDbAttributeDefinition"], sub,
                     depth + 1, col)
                if e.HasAttributes:
                    draw(doc, ax, list(map(w.Dispatch, e.GetAttributes())), (0, 0, 1, 1, 0),
                         depth + 1, col)
            elif on == "AcDbSpline":
                n = e.NumberOfFitPoints
                c = e.FitPoints if n else e.ControlPoints
                pts = [tp((c[i], c[i + 1])) for i in range(0, len(c), 3)]
                lt = (e.Linetype + doc.Layers.Item(e.Layer).Linetype).upper()
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, lw=0.5,
                        ls="--" if "DASH" in lt else "-")
            elif on in ("AcDbAlignedDimension", "AcDbRotatedDimension"):
                p = tp(e.TextPosition)
                ax.text(p[0], p[1], f"{e.Measurement:.0f}", fontsize=e.TextHeight * PT_UNIT * 0.8,
                        ha="center", color=col)
        except Exception:
            pass


def main():
    acad = w.GetActiveObject("AutoCAD.Application")
    path = None
    if "--dbx" in sys.argv:  # abre um .dwg em segundo plano (somente leitura) via ObjectDBX
        k = sys.argv.index("--dbx")
        path = sys.argv.pop(k + 1)
        sys.argv.pop(k)
    out = sys.argv[1] if len(sys.argv) > 1 else "casa_teste.png"
    if path:
        doc = acad.GetInterfaceObject("ObjectDBX.AxDbDocument.26")
        doc.Open(path)
    else:
        doc = find_doc(acad, OUT)
    ms = doc.ModelSpace
    x1, y1, x2, y2 = map(float, sys.argv[2:6]) if len(sys.argv) > 5 else (0, 0, 2580, 1785)
    W = 24.0
    H = W * (y2 - y1) / (x2 - x1)
    fig = plt.figure(figsize=(W, H), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    global PT_UNIT
    PT_UNIT = W * 72 / (x2 - x1)   # pontos tipográficos por unidade do desenho
    ents = []
    for i in range(ms.Count):  # só o que cai na janela (desenhos grandes)
        e = ms.Item(i)
        try:
            (a, b, _), (c2, d2, _) = e.GetBoundingBox()
            if c2 < x1 or a > x2 or d2 < y1 or b > y2:
                continue
        except Exception:
            pass
        ents.append(e)
    draw(doc, ax, ents, (0, 0, 1, 1, 0))
    ax.set_aspect("equal")
    ax.set_xlim(x1, x2)
    ax.set_ylim(y1, y2)
    ax.axis("off")
    fig.savefig(out)
    print("PNG:", out)


if __name__ == "__main__":
    main()
