"""Etapas 2 e 3 — prancha no padrão do AVA3 e planta baixa da casa teste (em DXF).

Versão Linux do criar_casa_teste.py do Windows. O que mudou:
- não há cópia do AVA3 neste PC: moldura, legenda e carimbo são desenhados por simbolos.py
  com as mesmas regiões e textos da versão Windows; os blocos ADCE são recriados com o mesmo
  nome;
- paredes: união dos retângulos menos os vãos das portas com shapely (no Windows era
  AddRegion + Boolean + Explode).
Paredes (15 cm), portas, nome e área de cada cômodo e cotas gerais iguais ao original.
"""
from shapely.geometry import box
from shapely.ops import unary_union

import casa
import simbolos
from casa_layout import (COMODOS, PAREDE, PAREDES_H, PAREDES_V, PORTAS, Draw, area, br, cm,
                         novo_documento, perimetro)


# escala da planta: informada a cada desenho (normalmente 1:25 ou 1:50), campo "escala_planta"
# do JSON. Não escolher sozinho: enquanto não for informada, a planta mostra "ESC. ?????".
ESCALA_PLANTA = casa.ESCALA_PLANTA


def desenhar_paredes(d):
    h = PAREDE / 2
    regs = []
    for y, x1, x2 in PAREDES_H:
        (a, b), (c, _) = cm(x1, y), cm(x2, y)
        regs.append(box(a - h, b - h, c + h, b + h))
    for x, y1, y2 in PAREDES_V:
        (a, b), (_, e) = cm(x, y1), cm(x, y2)
        regs.append(box(a - h, b - h, a + h, e + h))
    vaos = []
    for ori, k, c, larg, _ in PORTAS:
        if ori == "H":
            (a, b), (e, _) = cm(c - larg / 2, k), cm(c + larg / 2, k)
            vaos.append(box(a, b - h - 1, e, b + h + 1))
        else:
            (a, b), (_, e) = cm(k, c - larg / 2), cm(k, c + larg / 2)
            vaos.append(box(a - h - 1, b, a + h + 1, e))
    paredes = unary_union(regs).difference(unary_union(vaos))
    partes = list(getattr(paredes, "geoms", [paredes]))
    n = 0
    for p in partes:
        for anel in [p.exterior, *p.interiors]:
            pts = list(anel.coords)[:-1]
            d.pline(pts, "PAREDES", closed=True)
            n += len(pts)
    print(f"  paredes: {len(partes)} trechos, {n} lados (espessura {PAREDE:.0f} cm), "
          f"{len(vaos)} vãos")


def desenhar_portas(d):
    h = PAREDE / 2
    for ori, k, c, larg, lado in PORTAS:
        r = larg * 100
        if ori == "H":
            hx, hy = cm(c - larg / 2, k)
            hy += lado * h
            d.line((hx, hy), (hx, hy + lado * r), "Portas")
            d.arc((hx, hy), r, *((0, 90) if lado > 0 else (270, 360)), "Portas")
        else:
            hx, hy = cm(k, c - larg / 2)
            hx += lado * h
            d.line((hx, hy), (hx + lado * r, hy), "Portas")
            d.arc((hx, hy), r, *((0, 90) if lado > 0 else (90, 180)), "Portas")
    print(f"  portas: {len(PORTAS)}")


def rotular_comodos(d):
    total = 0
    for nome, pts, lab in COMODOS:
        a = area(pts)
        total += a
        x, y = cm(*lab)
        d.text(nome, (x, y + 12), 18, "TEXTO")
        d.text(f"A = {br(a)} m²", (x, y - 14), 10, "TEXTO")
        print(f"  {nome:<16} área {br(a):>6} m²  perímetro {br(perimetro(pts)):>6} m")
    print(f"  total {br(total)} m² (casa {br(casa.LARGURA)} x {br(casa.ALTURA)} = "
          f"{br(casa.LARGURA * casa.ALTURA)} m²)")


def cotas_e_titulo(d, doc):
    x0, y0 = cm(0, 0)
    x1, y1 = cm(casa.LARGURA, casa.ALTURA)
    h = PAREDE / 2
    estilo = {"dimtxt": 12.0, "dimasz": 8.0, "dimexe": 5.0, "dimexo": 5.0, "dimgap": 3.0,
              "dimtxsty": "ROMANS", "dimdec": 0, "dimlfac": 1.0}
    for p1, p2, dist in (((x0 - h, y0 - h), (x1 + h, y0 - h), -(70 - h)),
                         ((x1 + h, y0 - h), (x1 + h, y1 + h), -(70 - h))):
        dim = d.ms.add_aligned_dim(p1=p1, p2=p2, distance=dist, override=estilo,
                                   dxfattribs={"layer": "COTAS"})
        dim.render()
    xm = (x0 + x1) / 2
    d.text("PLANTA BAIXA - PONTOS ELÉTRICOS", (xm, y0 - 150), 18, "TEXTO")
    d.text(f"{casa.NOME} {br(casa.LARGURA)} x {br(casa.ALTURA)} m  -  COTAS EM cm  -  "
           f"ESC. {ESCALA_PLANTA or '?????'}",
           (xm, y0 - 178), 10, "TEXTO")


def criar():
    """Documento novo com a prancha e a planta baixa (etapas 2 e 3)."""
    print("Etapa 2 - novo desenho (padrão AVA3: layers, estilos, blocos, moldura, legenda, carimbo)")
    doc = novo_documento()
    simbolos.criar_blocos(doc)
    simbolos.desenhar_prancha(doc)
    print("Etapa 3 - planta baixa")
    d = Draw(doc)
    desenhar_paredes(d)
    desenhar_portas(d)
    rotular_comodos(d)
    cotas_e_titulo(d, doc)
    return doc


if __name__ == "__main__":
    import os
    from casa_layout import SAIDA
    os.makedirs(SAIDA, exist_ok=True)
    caminho = os.path.join(SAIDA, f"{casa.SLUG}_planta.dxf")
    criar().saveas(caminho)
    print("Salvo:", caminho)
