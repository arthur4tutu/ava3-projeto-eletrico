"""Etapa 1e — SOMENTE LEITURA: textos da planta da prancha elétrica (nomes, áreas, tags de pontos)."""
import collections

import win32com.client as w

AVA3 = r"C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg"
BOX = (100440, -7820, 101520, -6400)


def main():
    acad = w.GetActiveObject("AutoCAD.Application")
    doc = next(acad.Documents.Item(i) for i in range(acad.Documents.Count)
               if acad.Documents.Item(i).FullName.lower() == AVA3.lower())
    ms = doc.ModelSpace
    by = collections.defaultdict(list)
    door = collections.Counter()
    for i in range(ms.Count):
        e = ms.Item(i)
        if e.ObjectName in ("AcDbText", "AcDbMText"):
            p = e.InsertionPoint
            if BOX[0] < p[0] < BOX[2] and BOX[1] < p[1] < BOX[3]:
                by[(e.Layer, round(e.Height, 1))].append(e.TextString)
        elif e.Layer in ("Portas", "ESQUADRIAS", "PAREDES") and e.ObjectName != "AcDbBlockReference":
            try:
                mn, mx = e.GetBoundingBox()
            except Exception:
                continue
            if BOX[0] < mn[0] < BOX[2] and BOX[1] < mn[1] < BOX[3]:
                door[(e.Layer, e.ObjectName)] += 1
    for k, v in sorted(by.items(), key=lambda kv: -len(kv[1])):
        print(k, len(v), v[:25])
    print(door)
    # exemplos de arcos de porta
    n = 0
    for i in range(ms.Count):
        e = ms.Item(i)
        if e.Layer == "Portas" and e.ObjectName == "AcDbArc":
            c = e.Center
            if BOX[0] < c[0] < BOX[2] and BOX[1] < c[1] < BOX[3]:
                print("ARC porta r=%.1f" % e.Radius, "c=(%.0f,%.0f)" % (c[0], c[1]))
                n += 1
                if n > 8:
                    break
    print("DBMOD:", doc.GetVariable("DBMOD"))


if __name__ == "__main__":
    main()
