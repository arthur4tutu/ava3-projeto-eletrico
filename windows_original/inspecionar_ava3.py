"""Etapa 1 — inspeção SOMENTE LEITURA do AVA3: blocos, layers, carimbo/legenda."""
import collections
import json
import sys

from cad_util import app, call, find_doc

AVA3 = r"C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg"


def main():
    acad = app()
    doc = find_doc(acad, AVA3)
    if doc is None:
        sys.exit("AVA3 não está aberto no AutoCAD.")
    print("Desenho:", doc.FullName, "| modificado antes da leitura (DBMOD):",
          doc.GetVariable("DBMOD"))
    print("INSUNITS:", doc.GetVariable("INSUNITS"), "| LTSCALE:", doc.GetVariable("LTSCALE"),
          "| DIMSCALE:", doc.GetVariable("DIMSCALE"))

    # ---- layers
    print("\n== LAYERS ==")
    layers = {}
    for i in range(doc.Layers.Count):
        L = doc.Layers.Item(i)
        layers[L.Name] = dict(color=L.Color, ltype=L.Linetype, lw=L.Lineweight,
                              on=L.LayerOn, frozen=L.Freeze)
    # ---- contagem de entidades por layer/tipo + inserções de blocos
    ms = doc.ModelSpace
    per_layer = collections.Counter()
    per_type = collections.Counter()
    inserts = collections.defaultdict(list)
    xmin = ymin = 1e18
    xmax = ymax = -1e18
    for i in range(ms.Count):
        e = call(ms.Item, i)
        per_layer[e.Layer] += 1
        per_type[e.ObjectName] += 1
        if e.ObjectName == "AcDbBlockReference":
            p = e.InsertionPoint
            inserts[e.EffectiveName].append(dict(
                x=round(p[0], 2), y=round(p[1], 2), layer=e.Layer,
                sx=round(e.XScaleFactor, 3), rot=round(e.Rotation, 3)))
        try:
            mn, mx = e.GetBoundingBox()
            xmin, ymin = min(xmin, mn[0]), min(ymin, mn[1])
            xmax, ymax = max(xmax, mx[0]), max(ymax, mx[1])
        except Exception:
            pass
    for name, d in sorted(layers.items()):
        print(f"  {name:<30} cor={d['color']:<4} lt={d['ltype']:<12} ents={per_layer.get(name, 0)}")
    print("\n== TIPOS DE ENTIDADE ==")
    for t, n in per_type.most_common():
        print(f"  {t:<30} {n}")
    print(f"\nExtensão do Model Space: ({xmin:.1f},{ymin:.1f}) a ({xmax:.1f},{ymax:.1f})")

    # ---- definições de blocos
    print("\n== BLOCOS INSERIDOS ==")
    for name, lst in sorted(inserts.items(), key=lambda kv: -len(kv[1])):
        b = doc.Blocks.Item(name)
        kinds = collections.Counter(b.Item(j).ObjectName for j in range(b.Count))
        texts = [b.Item(j).TextString for j in range(b.Count)
                 if b.Item(j).ObjectName in ("AcDbText", "AcDbMText")]
        lays = collections.Counter(x["layer"] for x in lst)
        print(f"  {name:<28} x{len(lst):<4} layers={dict(lays)} escalas={sorted({x['sx'] for x in lst})}")
        print(f"      conteúdo={dict(kinds)} textos={texts[:6]}")

    with open("ava3_inspecao.json", "w", encoding="utf-8") as f:
        json.dump(dict(layers=layers, inserts=inserts,
                       extents=[xmin, ymin, xmax, ymax]), f, ensure_ascii=False, indent=1)
    print("\nDBMOD depois da leitura:", doc.GetVariable("DBMOD"))


if __name__ == "__main__":
    main()
