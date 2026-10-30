"""Etapa 1c — SOMENTE LEITURA: quadro de cargas (ELTEX00) e geometria do unifilar."""
import collections

from cad_util import app, call, find_doc

AVA3 = r"C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg"
UNI = ("ELAUX00", "ELAUX01", "ELAUX02", "ELTRIBAR", "ELTRIDIS", "ETRIBNT", "ELTEX01",
       "ELETRICA", "CIRCUITO", "QUADROS_E_CAIXAS", "SOMENTE_FIACAO")


def pt(p):
    return f"({p[0]:.1f},{p[1]:.1f})"


def main():
    doc = find_doc(app(), AVA3)
    ms = doc.ModelSpace
    rows = []
    geo = collections.defaultdict(list)
    for i in range(ms.Count):
        e = call(ms.Item, i)
        lay, on = e.Layer, e.ObjectName
        if lay == "ELTEX00" and on in ("AcDbText", "AcDbMText"):
            p = e.InsertionPoint
            rows.append((round(-p[1]), round(p[0]), e.Height, e.TextString))
        elif lay in UNI or (lay == "ELTEX00"):
            if on == "AcDbLine":
                geo[lay].append(f"LINE {pt(e.StartPoint)}-{pt(e.EndPoint)}")
            elif on == "AcDbPolyline":
                c = e.Coordinates
                geo[lay].append(f"PLINE n={len(c)//2} "
                                f"{[round(v,1) for v in c[:8]]}")
            elif on == "AcDbCircle":
                geo[lay].append(f"CIRCLE {pt(e.Center)} r={e.Radius:.1f}")
            elif on == "AcDbArc":
                geo[lay].append(f"ARC {pt(e.Center)} r={e.Radius:.1f}")
            elif on in ("AcDbText", "AcDbMText"):
                geo[lay].append(f"TEXT {pt(e.InsertionPoint)} h={e.Height:.1f} {e.TextString!r}")
            else:
                geo[lay].append(on)
    print("== QUADRO DE CARGAS (ELTEX00), por linha ==")
    rows.sort()
    line, cur = [], None
    for y, x, h, s in rows:
        if cur is None or abs(y - cur) > 4:
            if line:
                print(f"y={-cur:<7}", " | ".join(t for _, t in sorted(line)))
            line, cur = [], y
        line.append((x, s))
    if line:
        print(f"y={-cur:<7}", " | ".join(t for _, t in sorted(line)))
    for lay in UNI + ("ELTEX00",):
        g = geo.get(lay, [])
        if lay == "ELTEX00":
            g = [s for s in g if not s.startswith("TEXT")]
        print(f"\n== {lay} ({len(g)}) ==")
        for s in g[:45]:
            print("  ", s)


if __name__ == "__main__":
    main()
