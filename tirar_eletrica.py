"""Faz a "planta do arquiteto" a partir de um DXF que já tem projeto elétrico (para teste).

Apaga as layers elétricas (eletrodutos, pontos, quadro de cargas, legenda elétrica) e os
textos/símbolos da layer TEXTO ELETRICO (as LINHAS dela ficam: no AVA3 a face da parede
da cozinha está nessa layer). O arquivo de entrada não é alterado.

Uso:  python3 tirar_eletrica.py referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf /tmp/AVA3_arquiteto.dxf
"""
import sys

import ezdxf
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)

LAYERS = {"ELETRODUTOS", "PONTOS EXTERNOS", "ELTEX00", "ELTEX01", "PONTOS ELÉTRICOS", "ELAUX00",
          "ELAUX01", "ELAUX02", "SIMBOLO ELETRICO", "SIMBOLOS ELÉTRICOS", "ELETRICA",
          # diagramas (unifilar, trifilar), títulos deles e legenda do Arthur
          "02", "ETRIBNT", "ELTRIDIS", "ELTRIBAR", "CARLING", "LEGENDA", "None", "Iluminação"}

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    doc = ezdxf.readfile(sys.argv[1])
    ms = doc.modelspace()
    n = 0
    from ezdxf import bbox

    def miudo(e, lim):
        try:
            b = bbox.extents([e], fast=True)
            return b.has_data and max(b.size.x, b.size.y) <= lim
        except Exception:
            return False
    dr = [e.dxf.insert for e in ms.query('MTEXT[layer=="02"]') if e.plain_text().strip() == "DR"]
    for e in list(ms):
        # TXT_0: sobras do desenho elétrico do Arthur (bolinha cheia do paralelo, interruptor,
        # tracinhos) — só peças miúdas; texto de arquitetura nessa layer fica
        sobra = e.dxf.layer == "TXT_0" and (
            (e.dxftype() in ("HATCH", "INSERT", "CIRCLE") and miudo(e, 40)) or
            (e.dxftype() == "LINE" and miudo(e, 5)))
        # caixinha do DR do unifilar dele, desenhada na layer 0 (só peças de até 15 cm ao lado do "DR")
        if e.dxf.layer == "0" and e.dxftype() in ("LINE", "LWPOLYLINE") and miudo(e, 15):
            c = bbox.extents([e], fast=True).center
            sobra = any(abs(c.x - q.x) < 15 and abs(c.y - q.y) < 15 for q in dr)
        if sobra or e.dxf.layer in LAYERS or (e.dxf.layer == "TEXTO ELETRICO" and
                                              e.dxftype() in ("TEXT", "MTEXT", "INSERT", "HATCH", "CIRCLE", "ARC")):
            ms.delete_entity(e)
            n += 1
    doc.saveas(sys.argv[2])
    print(f"{n} entidades elétricas apagadas -> {sys.argv[2]}")
