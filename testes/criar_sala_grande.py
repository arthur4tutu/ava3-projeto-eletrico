"""Cria testes/sala_grande.dxf: planta inventada para testar cômodo com 3 luzes ou mais.
Sala de 8,00 x 5,40 m (43,2 m2 = 640 W), 2 quartos, banheiro, circulação e cozinha. Desenho em cm.

    python3 testes/criar_sala_grande.py
"""
import os

import ezdxf

E = 15                                        # parede
COMODOS = {"SALA": (0, 0, 800, 540), "CIRCULAÇÃO": (0, 555, 800, 665), "QUARTO 1": (0, 680, 330, 980),
           "BANHEIRO": (345, 680, 525, 980), "QUARTO 2": (540, 680, 800, 980), "COZINHA": (815, 0, 1115, 400)}
# (eixo da parede, posição da 1ª face, início do vão, largura, abre para: +1 = x/y crescente)
PORTAS = [("h", -15, 100, 80, 1), ("h", 540, 60, 80, 1), ("h", 665, 200, 80, 1), ("h", 665, 400, 70, 1),
          ("h", 665, 600, 80, 1), ("v", 800, 200, 80, 1)]

doc = ezdxf.new("R2010", setup=True)
doc.header["$INSUNITS"] = 5
for nome, cor in (("PAREDES", 7), ("PORTAS", 1), ("TEXTO", 2)):
    doc.layers.add(nome, color=cor)
ms = doc.modelspace()


def parede(eixo, pos, a, b):
    """Linha de parede de a até b, aberta nos vãos das portas daquela parede."""
    vaos = sorted((v, v + larg) for ex, p, v, larg, _ in PORTAS if ex == eixo and pos in (p, p + E) and a <= v < b)
    for u, w in zip([a] + [v[1] for v in vaos], [v[0] for v in vaos] + [b]):
        if w > u:
            ms.add_line(*(((u, pos), (w, pos)) if eixo == "h" else ((pos, u), (pos, w))), dxfattribs={"layer": "PAREDES"})


for x0, y0, x1, y1 in COMODOS.values():
    for eixo, pos, a, b in (("h", y0, x0, x1), ("h", y1, x0, x1), ("v", x0, y0, y1), ("v", x1, y0, y1)):
        parede(eixo, pos, a, b)
for eixo, pos, a, b in (("h", -E, -E, 1130), ("v", 1130, -E, 415), ("h", 415, 815, 1130), ("v", 815, 415, 995),
                        ("h", 995, -E, 815), ("v", -E, -E, 995)):           # contorno de fora
    parede(eixo, pos, a, b)
for eixo, pos, v, larg, s in PORTAS:
    face = pos + E
    for u in (v, v + larg):                                                 # batentes
        ms.add_line(*(((u, pos), (u, face)) if eixo == "h" else ((pos, u), (face, u))), dxfattribs={"layer": "PAREDES"})
    if eixo == "h":
        ms.add_line((v, face), (v, face + larg), dxfattribs={"layer": "PORTAS"})
        ms.add_arc((v, face), larg, 0, 90, dxfattribs={"layer": "PORTAS"})
    else:
        ms.add_line((face, v), (face + larg, v), dxfattribs={"layer": "PORTAS"})
        ms.add_arc((face, v), larg, 0, 90, dxfattribs={"layer": "PORTAS"})
for nome, (x0, y0, x1, y1) in COMODOS.items():
    ms.add_text(nome, height=14, dxfattribs={"layer": "TEXTO"}).set_placement(
        ((x0 + x1) / 2, y0 + (y1 - y0) * 0.72), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
doc.saveas(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sala_grande.dxf"))
