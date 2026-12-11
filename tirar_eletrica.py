"""Faz a "planta do arquiteto" a partir de um DXF que já tem projeto elétrico (para teste).

Apaga as layers elétricas (eletrodutos, pontos, quadro de cargas, legenda elétrica) e os
textos/símbolos da layer TEXTO ELETRICO (as LINHAS dela ficam: no AVA3 a face da parede
da cozinha está nessa layer). O arquivo de entrada não é alterado.

Uso:  python3 tirar_eletrica.py referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf /tmp/AVA3_arquiteto.dxf
"""
import sys

import ezdxf

LAYERS = {"ELETRODUTOS", "PONTOS EXTERNOS", "ELTEX00", "ELTEX01", "PONTOS ELÉTRICOS", "ELAUX00",
          "ELAUX01", "ELAUX02", "SIMBOLO ELETRICO", "SIMBOLOS ELÉTRICOS", "ELETRICA"}

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    doc = ezdxf.readfile(sys.argv[1])
    ms = doc.modelspace()
    n = 0
    for e in list(ms):
        if e.dxf.layer in LAYERS or (e.dxf.layer == "TEXTO ELETRICO" and
                                     e.dxftype() in ("TEXT", "MTEXT", "INSERT", "HATCH", "CIRCLE", "ARC")):
            ms.delete_entity(e)
            n += 1
    doc.saveas(sys.argv[2])
    print(f"{n} entidades elétricas apagadas -> {sys.argv[2]}")
