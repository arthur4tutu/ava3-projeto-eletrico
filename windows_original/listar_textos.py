"""Lista (somente leitura) todos os textos do desenho ativo no AutoCAD em execução.

Percorre Model Space e todos os layouts de Paper Space, coletando:
  - TEXT / MTEXT soltos
  - Atributos (ATTRIB) de blocos inseridos
  - TEXT / MTEXT / ATTDEF dentro das definições dos blocos inseridos (recursivo)
Nada é modificado no desenho.
"""
import csv
import sys
import time

import comtypes.client
from comtypes import COMError
from comtypes.automation import IDispatch, VT_DISPATCH, _vartype_to_ctype
from ctypes import POINTER
from pyautocad import Autocad

# comtypes não sabe desempacotar SAFEARRAY de objetos (usado por GetAttributes)
_vartype_to_ctype.setdefault(VT_DISPATCH, POINTER(IDispatch))

RPC_RETRY = (-2147418111, -2147417846)  # call rejected / server busy


def com(fn, *args, tries=20):
    """Chama uma propriedade/método COM repetindo se o AutoCAD estiver ocupado."""
    for i in range(tries):
        try:
            return fn(*args)
        except COMError as e:
            if e.hresult in RPC_RETRY and i < tries - 1:
                time.sleep(0.25)
                continue
            raise


def iter_collection(coll):
    n = com(lambda: coll.Count)
    for i in range(n):
        yield best(com(coll.Item, i))


def best(obj):
    return comtypes.client.GetBestInterface(obj)


def clean(s):
    return " ".join(str(s).split())


def main():
    acad = Autocad(create_if_not_exists=False)
    doc = acad.doc
    print(f"Desenho: {doc.FullName}", file=sys.stderr)

    rows = []
    visited_blocks = set()

    def walk(container, space, block_path):
        for ent in iter_collection(container):
            try:
                kind = com(lambda: ent.ObjectName)
            except COMError:
                continue
            if kind in ("AcDbText", "AcDbMText"):
                rows.append((space, block_path, "TEXT" if kind == "AcDbText" else "MTEXT",
                             "", clean(com(lambda: ent.TextString)), com(lambda: ent.Layer)))
            elif kind == "AcDbAttributeDefinition" and block_path:
                rows.append((space, block_path, "ATTDEF", com(lambda: ent.TagString),
                             clean(com(lambda: ent.TextString)), com(lambda: ent.Layer)))
            elif kind == "AcDbBlockReference":
                name = com(lambda: ent.EffectiveName)
                path = f"{block_path}/{name}" if block_path else name
                if com(lambda: ent.HasAttributes):
                    for att in com(ent.GetAttributes) or ():
                        att = best(att)
                        val = clean(att.TextString)
                        if val:
                            rows.append((space, path, "ATTRIB", att.TagString, val, att.Layer))
                # textos fixos dentro da definição do bloco (cada definição uma vez)
                if name not in visited_blocks:
                    visited_blocks.add(name)
                    try:
                        bdef = best(com(doc.Blocks.Item, name))
                        if not com(lambda: bdef.IsXRef):
                            walk(bdef, space, path)
                    except COMError:
                        pass

    for layout in iter_collection(doc.Layouts):
        lname = com(lambda: layout.Name)
        print(f"Lendo layout: {lname}", file=sys.stderr)
        walk(com(lambda: layout.Block), lname, "")

    out = "textos_desenho.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Espaco", "Bloco", "Tipo", "Tag", "Texto", "Layer"])
        w.writerows(rows)

    for r in rows:
        tag = f" [{r[3]}]" if r[3] else ""
        blk = f" <{r[1]}>" if r[1] else ""
        print(f"{r[0]:<10} {r[2]:<6}{blk}{tag}: {r[4]}")
    print(f"\nTotal: {len(rows)} textos. Salvo em {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
