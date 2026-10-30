"""Etapa 1d — SOMENTE LEITURA: molduras das pranchas e regiões (planta, quadro, legenda, carimbo)."""
import collections

import win32com.client as w

AVA3 = r"C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg"


def main():
    acad = w.GetActiveObject("AutoCAD.Application")
    doc = next(acad.Documents.Item(i) for i in range(acad.Documents.Count)
               if acad.Documents.Item(i).FullName.lower() == AVA3.lower())
    ms = doc.ModelSpace
    big = []
    lay_ext = {}
    for i in range(ms.Count):
        e = ms.Item(i)
        try:
            mn, mx = e.GetBoundingBox()
        except Exception:
            continue
        L = e.Layer
        a = lay_ext.get(L)
        lay_ext[L] = (mn[0], mn[1], mx[0], mx[1]) if a is None else (
            min(a[0], mn[0]), min(a[1], mn[1]), max(a[2], mx[0]), max(a[3], mx[1]))
        dx, dy = mx[0] - mn[0], mx[1] - mn[1]
        if max(dx, dy) > 400 and e.ObjectName in ("AcDbLine", "AcDbPolyline"):
            big.append((e.Layer, e.ObjectName, round(mn[0]), round(mn[1]), round(mx[0]), round(mx[1])))
    print("== ENTIDADES GRANDES (molduras) ==")
    for b in sorted(big, key=lambda b: (b[2], b[3])):
        print("  ", b)
    print("\n== EXTENSÃO POR LAYER ==")
    for L, a in sorted(lay_ext.items()):
        print(f"  {L:<22} x {a[0]:>9.0f}..{a[2]:<9.0f} y {a[1]:>8.0f}..{a[3]:<8.0f}")
    print("\nDBMOD:", doc.GetVariable("DBMOD"))


if __name__ == "__main__":
    main()
