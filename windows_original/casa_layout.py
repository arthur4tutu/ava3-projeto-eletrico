"""Geometria da casa de teste (8 m x 10 m) e utilitários COM (pywin32).

Coordenadas dos cômodos em METROS; no desenho tudo é convertido para cm
(mesma unidade do AVA3: "COTAS DADAS EM cm").
"""
import math
import time

import pythoncom
import pywintypes
from win32com.client import VARIANT

# ---------------------------------------------------------------- arquivos
OUT = r"C:\CAD\casa_teste.dwg"
AVA3_COPIA = (r"C:\Users\Tavar\AppData\Local\Temp\claude\C--CAD"
              r"\baa12d17-84ea-4c1d-b373-08ab569ab20d\scratchpad\ava3_copia.dwg")

# deslocamento aplicado ao que vem do AVA3: a moldura da prancha 01/04
# começa em (100255, -8064) lá; aqui passa a começar em (0, 0)
OFFSET_AVA3 = (-100255.0, 8064.0)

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


# ---------------------------------------------------------------- COM helpers
BUSY = (-2147418111, -2147417846)


def R(fn, *a, tries=60):
    """Chama no AutoCAD repetindo enquanto ele estiver ocupado."""
    for i in range(tries):
        try:
            return fn(*a)
        except pywintypes.com_error as e:
            if e.hresult in BUSY and i < tries - 1:
                time.sleep(0.25)
                continue
            raise
        except AttributeError:
            # com o AutoCAD ocupado o pywin32 às vezes falha ao ler a typeinfo
            if i < tries - 1:
                time.sleep(0.25)
                continue
            raise


def P(x, y, z=0.0):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, (float(x), float(y), float(z)))


def objs(lst):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, list(lst))


def find_doc(acad, path):
    for i in range(R(lambda: acad.Documents.Count)):
        d = R(acad.Documents.Item, i)
        if R(lambda: d.FullName).lower() == path.lower():
            return d
    return None


class Draw:
    """Desenha no Model Space de UM documento específico (nunca no ActiveDocument)."""

    def __init__(self, doc):
        self.doc = doc
        self.ms = doc.ModelSpace

    def _lay(self, e, layer):
        R(setattr, e, "Layer", layer)
        return e

    def line(self, p1, p2, layer):
        return self._lay(R(self.ms.AddLine, P(*p1), P(*p2)), layer)

    def pline(self, pts, layer, closed=False, width=0.0):
        flat = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(c) for p in pts for c in p])
        e = R(self.ms.AddLightWeightPolyline, flat)
        if closed:
            R(setattr, e, "Closed", True)
        if width:
            R(setattr, e, "ConstantWidth", float(width))
        return self._lay(e, layer)

    def circle(self, c, r, layer):
        return self._lay(R(self.ms.AddCircle, P(*c), float(r)), layer)

    def arc(self, c, r, a1, a2, layer):
        return self._lay(R(self.ms.AddArc, P(*c), float(r), math.radians(a1), math.radians(a2)), layer)

    # estilo de texto usado no AVA3 para cada layer
    ESTILO = {"TEXTO": "80X50", "ELTEX00": "T80", "ELTEX01": "T120"}

    def text(self, s, p, h, layer, align="mc", rot=0.0, style=None):
        e = R(self.ms.AddText, s, P(*p), float(h))
        st = style or self.ESTILO.get(layer)
        if st:
            R(setattr, e, "StyleName", st)
        codes = {"l": 0, "ml": 9, "mc": 10, "mr": 11, "c": 1}
        if align != "l":
            R(setattr, e, "Alignment", codes[align])
            R(setattr, e, "TextAlignmentPoint", P(*p))
        if rot:
            R(setattr, e, "Rotation", math.radians(rot))
        return self._lay(e, layer)

    def block(self, name, p, scale, rot_deg, layer):
        e = R(self.ms.InsertBlock, P(*p), name, float(scale), float(scale), float(scale),
              math.radians(rot_deg))
        return self._lay(e, layer)
