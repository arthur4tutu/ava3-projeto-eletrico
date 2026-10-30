"""Geometria da casa de teste (8 m x 10 m) e utilitários de desenho em DXF (ezdxf).

Versão Linux do casa_layout.py do Windows (guardado em windows_original/): a geometria é a
MESMA; o que muda é que, em vez de controlar o AutoCAD por COM, o desenho é escrito num DXF.
Coordenadas dos cômodos em METROS; no desenho tudo é convertido para cm
(mesma unidade do AVA3: "COTAS DADAS EM cm").
"""
import math
import os

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts

# ---------------------------------------------------------------- arquivos
PASTA = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(PASTA, "saida")
OUT = os.path.join(SAIDA, "casa_teste.dxf")

# origem da planta (canto inferior esquerdo da casa, eixo das paredes), em cm
BASE = (330.0, 470.0)
PAREDE = 15.0  # espessura das paredes em cm (igual ao AVA3)

# ---------------------------------------------------------------- cômodos (m)
def _r(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


COMODOS = [
    # nome, polígono, ponto do rótulo
    ("SALA", _r(0, 0, 4, 5), (2.0, 2.9)),
    ("COZINHA", _r(4, 0, 8, 3), (6.0, 1.7)),
    ("ÁREA DE SERVIÇO", _r(6, 3, 8, 6), (7.0, 4.9)),
    ("CIRCULAÇÃO", [(0, 5), (4, 5), (4, 3), (6, 3), (6, 6), (8, 6), (8, 7), (0, 7)], (1.6, 6.1)),
    ("QUARTO 1", _r(0, 7, 3, 10), (1.5, 8.7)),
    ("QUARTO 2", _r(3, 7, 6, 10), (4.5, 8.7)),
    ("BANHEIRO", _r(6, 7, 8, 10), (7.0, 8.7)),
]

# eixos das paredes (m): horizontais (y, x1, x2) e verticais (x, y1, y2)
PAREDES_H = [(0, 0, 8), (10, 0, 8), (3, 4, 8), (5, 0, 4), (6, 6, 8), (7, 0, 8)]
PAREDES_V = [(0, 0, 10), (8, 0, 10), (4, 0, 5), (6, 3, 6), (3, 7, 10), (6, 7, 10)]

# portas: (orientação da parede, coordenada da parede, centro do vão, largura, lado da abertura)
PORTAS = [
    ("H", 0, 2.0, 0.9, +1),   # entrada (sala)
    ("V", 4, 1.5, 0.8, +1),   # sala -> cozinha
    ("H", 5, 3.0, 0.8, +1),   # sala -> circulação
    ("H", 3, 5.0, 0.8, +1),   # cozinha -> circulação
    ("H", 3, 7.0, 0.8, +1),   # cozinha -> área de serviço
    ("V", 8, 4.5, 0.8, -1),   # área de serviço -> externo
    ("H", 7, 2.2, 0.8, +1),   # quarto 1
    ("H", 7, 5.2, 0.8, +1),   # quarto 2
    ("H", 7, 7.0, 0.7, +1),   # banheiro
]


def cm(x, y):
    """Converte coordenada da casa (m) para o desenho (cm)."""
    return (BASE[0] + x * 100.0, BASE[1] + y * 100.0)


def area(pts):
    s = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))
    return abs(s) / 2


def perimetro(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1]))


def br(v, nd=2):
    return f"{v:.{nd}f}".replace(".", ",")


# ---------------------------------------------------------------- layers e estilos
# Nomes das layers do AVA3. As cores do AVA3 não estão neste PC; estas são provisórias
# (as entidades da fiação têm cor própria: azul 143, amarelo 52, texto 152, como no AVA3).
LAYERS = {
    "0": 7, "PAREDES": 7, "Portas": 8, "TEXTO": 7, "COTAS": 1, "PONTOS ELÉTRICOS": 7,
    "QUADROS_E_CAIXAS": 7, "ELETRODUTOS": 7, "ELETRODUTO PISO": 5, "TEXTO ELETRICO": 4,
    "ELAUX00": 8, "ELAUX01": 8, "ELAUX02": 7, "ELTEX00": 7, "ELTEX01": 7, "ELTRIDIS": 7,
    "ETRIBNT": 7, "ELETRICA": 7, "FORMATO": 7, "LEGENDA": 7, "PRANCHA": 7,
}
# estilos de texto do AVA3 (as fontes do AVA3 não estão aqui: todos em romans.shx, que foi a
# substituta usada no Windows quando a fonte original faltava)
ESTILOS = {"80X50": 0.8, "T80": 0.8, "T120": 1.0, "ROMANS": 1.0}


def novo_documento():
    doc = ezdxf.new("R2018", setup=True, units=5)   # 5 = centímetros (INSUNITS)
    for nome, cor in LAYERS.items():
        if nome not in doc.layers:
            doc.layers.add(nome, color=cor)
    for nome, larg in ESTILOS.items():
        doc.styles.add(nome, font="romans.shx").dxf.width = larg
    doc.header["$LTSCALE"] = 10.0
    return doc


# ---------------------------------------------------------------- caixa REAL dos textos
_ALINH = {"l": TextEntityAlignment.LEFT, "ml": TextEntityAlignment.MIDDLE_LEFT,
          "mc": TextEntityAlignment.MIDDLE_CENTER, "mr": TextEntityAlignment.MIDDLE_RIGHT,
          "c": TextEntityAlignment.CENTER}
_DESCE = set("gjpqyQ,;()[]{}|_Çç")
_ACENTO = set("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜ")
_FONTES = {}


def largura_texto(s, h, estilo="Standard", doc=None):
    larg = 1.0
    fonte = "romans.shx"
    if doc is not None and estilo in doc.styles:
        st = doc.styles.get(estilo)
        larg = st.dxf.get("width", 1.0) or 1.0
        fonte = st.dxf.get("font", fonte) or fonte
    if fonte not in _FONTES:
        _FONTES[fonte] = fonts.make_font(fonte, 1.0)
    return _FONTES[fonte].text_width(s) * h * larg


def caixa_texto(e):
    """Caixa (x1, y1, x2, y2) do TEXT, medida com a fonte (equivale ao GetBoundingBox do
    AutoCAD): largura real das letras, perna (g, vírgula) e acento das maiúsculas."""
    s, h = e.dxf.text, e.dxf.height
    w = largura_texto(s, h, e.dxf.get("style", "Standard"), e.doc)
    halign, valign = e.dxf.get("halign", 0), e.dxf.get("valign", 0)
    if halign == 0 and valign == 0:
        x, y = e.dxf.insert[0], e.dxf.insert[1]
    else:
        x, y = e.dxf.align_point[0], e.dxf.align_point[1]
    x0 = {0: x, 1: x - w / 2, 2: x - w, 4: x - w / 2}.get(halign, x)
    base = {0: y, 1: y, 2: y - h / 2, 3: y - h}[valign]
    y1 = base - (0.29 * h if any(c in _DESCE for c in s) else 0.0)
    y2 = base + h * (1.25 if any(c in _ACENTO for c in s) else 1.0)
    rot = math.radians(e.dxf.get("rotation", 0.0))
    if abs(rot) < 1e-9:
        return (x0, y1, x0 + w, y2)
    c, sn = math.cos(rot), math.sin(rot)
    px, py = (x, y)
    cantos = [(px + (a - px) * c - (b - py) * sn, py + (a - px) * sn + (b - py) * c)
              for a, b in ((x0, y1), (x0 + w, y1), (x0 + w, y2), (x0, y2))]
    return (min(p[0] for p in cantos), min(p[1] for p in cantos),
            max(p[0] for p in cantos), max(p[1] for p in cantos))


def ponto_texto(e):
    """Ponto de alinhamento do texto (o TextAlignmentPoint do AutoCAD)."""
    if e.dxf.get("halign", 0) == 0 and e.dxf.get("valign", 0) == 0:
        p = e.dxf.insert
    else:
        p = e.dxf.align_point
    return (p[0], p[1])


def mover_texto(e, p):
    e.set_placement(p, align=e.get_align_enum())


# ---------------------------------------------------------------- desenho
class Draw:
    """Desenha no Model Space de UM documento (mesmos métodos do Draw da versão Windows)."""

    def __init__(self, doc):
        self.doc = doc
        self.ms = doc.modelspace()

    def line(self, p1, p2, layer):
        return self.ms.add_line(p1, p2, dxfattribs={"layer": layer})

    def pline(self, pts, layer, closed=False, width=0.0):
        at = {"layer": layer}
        if width:
            at["const_width"] = float(width)
        return self.ms.add_lwpolyline(pts, close=closed, dxfattribs=at)

    def circle(self, c, r, layer):
        return self.ms.add_circle(c, float(r), dxfattribs={"layer": layer})

    def arc(self, c, r, a1, a2, layer):
        return self.ms.add_arc(c, float(r), a1, a2, dxfattribs={"layer": layer})

    # estilo de texto usado no AVA3 para cada layer
    ESTILO = {"TEXTO": "80X50", "ELTEX00": "T80", "ELTEX01": "T120"}

    def text(self, s, p, h, layer, align="mc", rot=0.0, style=None):
        st = style or self.ESTILO.get(layer, "ROMANS")
        e = self.ms.add_text(s, height=float(h), rotation=float(rot),
                             dxfattribs={"layer": layer, "style": st})
        e.set_placement(p, align=_ALINH[align])
        return e

    def block(self, name, p, scale, rot_deg, layer):
        s = float(scale)
        return self.ms.add_blockref(name, p, dxfattribs={
            "layer": layer, "xscale": s, "yscale": s, "zscale": s, "rotation": float(rot_deg)})
