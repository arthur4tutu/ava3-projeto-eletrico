"""Utilitários de conexão com o AutoCAD em execução (comtypes + pyautocad).

Todas as funções operam sobre um documento passado explicitamente,
nunca sobre o ActiveDocument implícito, para não tocar em outros desenhos.
"""
import math
import time

from comtypes import COMError
from comtypes.automation import IDispatch, VT_DISPATCH, _vartype_to_ctype
from ctypes import POINTER
from pyautocad import Autocad, APoint, aDouble

# comtypes não sabe desempacotar SAFEARRAY de objetos (ex.: GetAttributes)
_vartype_to_ctype.setdefault(VT_DISPATCH, POINTER(IDispatch))

RPC_RETRY = (-2147418111, -2147417846)  # call rejected / server busy


def call(fn, *args, tries=40):
    """Chama algo no COM repetindo enquanto o AutoCAD estiver ocupado."""
    for i in range(tries):
        try:
            return fn(*args)
        except COMError as e:
            if e.hresult in RPC_RETRY and i < tries - 1:
                time.sleep(0.25)
                continue
            raise


def app():
    return Autocad(create_if_not_exists=False).app


def find_doc(acad, path):
    docs = call(lambda: acad.Documents)
    for i in range(call(lambda: docs.Count)):
        d = call(docs.Item, i)
        if call(lambda: d.FullName).lower() == path.lower():
            return d
    return None


class Drawer:
    """Desenha entidades no Model Space de um documento específico."""

    def __init__(self, doc):
        self.doc = doc
        self.ms = call(lambda: doc.ModelSpace)
        self.layer = "0"

    def add_layer(self, name, color):
        lay = call(self.doc.Layers.Add, name)
        call(setattr, lay, "Color", color)
        return lay

    def _set(self, ent, layer=None):
        call(setattr, ent, "Layer", layer or self.layer)
        return ent

    def line(self, p1, p2, layer=None):
        return self._set(call(self.ms.AddLine, APoint(*p1), APoint(*p2)), layer)

    def pline(self, pts, width=0.0, closed=False, layer=None):
        flat = aDouble(*[c for p in pts for c in p])
        pl = call(self.ms.AddLightWeightPolyline, flat)
        if width:
            call(setattr, pl, "ConstantWidth", width)
        if closed:
            call(setattr, pl, "Closed", True)
        return self._set(pl, layer)

    def rect(self, x1, y1, x2, y2, layer=None, width=0.0):
        return self.pline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], width, True, layer)

    def circle(self, c, r, layer=None):
        return self._set(call(self.ms.AddCircle, APoint(*c), r), layer)

    def arc(self, c, r, a1_deg, a2_deg, layer=None):
        return self._set(call(self.ms.AddArc, APoint(*c), r,
                              math.radians(a1_deg), math.radians(a2_deg)), layer)

    def text(self, s, p, h, align="mc", layer=None, rot=0.0):
        """align: ml (meio-esquerda), mc (meio-centro), mr (meio-direita)."""
        t = call(self.ms.AddText, s, APoint(*p), h)
        codes = {"ml": 9, "mc": 10, "mr": 11}
        call(setattr, t, "Alignment", codes[align])
        call(setattr, t, "TextAlignmentPoint", APoint(*p))
        if rot:
            call(setattr, t, "Rotation", math.radians(rot))
        return self._set(t, layer)


def poly_area(pts):
    s = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def poly_perimeter(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1]))


def br(v, nd=2):
    """Formata número no padrão brasileiro (vírgula decimal)."""
    return f"{v:.{nd}f}".replace(".", ",")
