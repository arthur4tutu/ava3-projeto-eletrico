"""Etapa 1b — SOMENTE LEITURA: atributos dos blocos ADCE, legenda, carimbo, extensões."""
import collections
import sys

from cad_util import app, call, find_doc
from comtypes.client import GetBestInterface as best

AVA3 = r"C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg"


def main():
    doc = find_doc(app(), AVA3)
    ms = doc.ModelSpace
    xs, ys = [], []
    by_layer_text = collections.defaultdict(list)
    for i in range(ms.Count):
        e = call(ms.Item, i)
        on = e.ObjectName
        if on == "AcDbBlockReference":
            p = e.InsertionPoint
            xs.append(p[0]); ys.append(p[1])
            if e.EffectiveName.upper().startswith("ADCE") and e.HasAttributes:
                atts = {a.TagString: a.TextString for a in map(best, e.GetAttributes())}
                print(f"BLK {e.EffectiveName:<20} lay={e.Layer:<18} ({p[0]:.0f},{p[1]:.0f}) "
                      f"esc={e.XScaleFactor:.1f} rot={e.Rotation:.2f} {atts}")
        elif on in ("AcDbText", "AcDbMText"):
            p = e.InsertionPoint
            xs.append(p[0]); ys.append(p[1])
            by_layer_text[e.Layer].append((round(p[0]), round(p[1]), round(e.Height, 1),
                                           e.TextString))
        elif on == "AcDbLine":
            p = e.StartPoint
            xs.append(p[0]); ys.append(p[1])
    print(f"\nExtensão aprox.: x {min(xs):.0f}..{max(xs):.0f}  y {min(ys):.0f}..{max(ys):.0f}")
    for lay in ("FORMATO", "PRANCHA", "LEGENDA", "TEXTO ELETRICO", "ELTEX00", "TXT_1", "TXT_2"):
        lst = by_layer_text.get(lay, [])
        hs = collections.Counter(t[2] for t in lst)
        print(f"\n== textos layer {lay} ({len(lst)}) alturas={dict(hs.most_common(5))}")
        for t in sorted(lst, key=lambda t: (-t[1], t[0]))[:70]:
            print("  ", t)
    # textos dos blocos de legenda
    for bn in ("ADCE_TM_2P", "ADCE_LINCT", "ADCE_INTS1", "ADCE_TA_2PT", "ADCE_TB_2P", "Adce_QDG-E"):
        b = doc.Blocks.Item(bn)
        defs = [(b.Item(j).TagString, b.Item(j).PromptString, b.Item(j).TextString)
                for j in range(b.Count) if b.Item(j).ObjectName == "AcDbAttributeDefinition"]
        print(f"\nATTDEF {bn}: {defs}")
    print("\nDBMOD:", doc.GetVariable("DBMOD"))


if __name__ == "__main__":
    main()
