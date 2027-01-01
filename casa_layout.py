"""Geometria da casa (lida do JSON por casa.py) e utilitários de desenho em DXF (ezdxf).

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

import casa

# ---------------------------------------------------------------- arquivos
PASTA = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(PASTA, "saida")
OUT = os.path.join(SAIDA, f"{casa.SLUG}.dxf")

PAREDE = 15.0  # espessura das paredes em cm (igual ao AVA3)

# ---------------------------------------------------------------- casa (lida do JSON)
# cômodos, paredes e portas vêm do arquivo da casa (casa.py; padrão: casas/casa_teste.json)
COMODOS, PAREDES_H, PAREDES_V, PORTAS = casa.COMODOS, casa.PAREDES_H, casa.PAREDES_V, casa.PORTAS
LARGURA, ALTURA = casa.LARGURA, casa.ALTURA

# origem da planta (canto inferior esquerdo da casa, eixo das paredes), em cm.
# Posição padrão (330, 470). Casa maior que o espaço livre à esquerda do quadro de cargas:
# a planta anda para a esquerda e/ou para baixo só o necessário. Limites da área da planta:
#   x: borda da moldura + 30 cm  ...  quadro de cargas (x 1349) - cota da direita (85 cm)
#   y: títulos e nota do alimentador embaixo (até 215 cm abaixo da casa)  ...  moldura - 25 cm
BASE_PADRAO = (330.0, 470.0)
_X_MIN, _X_MAX = 20.0 + 30.0 + PAREDE / 2, 1349.0 - 85.0
_Y_MIN, _Y_MAX = 20.0 + 215.0, 1765.0 - 25.0 - PAREDE / 2


def _base():
    w, h = LARGURA * 100.0, ALTURA * 100.0
    x = min(BASE_PADRAO[0], _X_MAX - w)
    y = min(BASE_PADRAO[1], _Y_MAX - h)
    if x < _X_MIN or y < _Y_MIN:
        raise SystemExit(f"A planta ({LARGURA:g} x {ALTURA:g} m) não cabe na prancha: o máximo é "
                         f"{(_X_MAX - _X_MIN) / 100:.2f} x {(_Y_MAX - _Y_MIN) / 100:.2f} m.")
    return (x, y)


BASE = _base()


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
# Nomes das layers do AVA3. PONTOS ELÉTRICOS (140) e QUADROS_E_CAIXAS (4) com as cores do AVA3
# (CLAUDE.md); as demais ainda são provisórias
# (as entidades da fiação têm cor própria: azul 143, amarelo 52, texto 152, como no AVA3).
LAYERS = {
    "0": 7, "PAREDES": 7, "Portas": 8, "TEXTO": 7, "COTAS": 1, "PONTOS ELÉTRICOS": 140,
    "QUADROS_E_CAIXAS": 4, "ELETRODUTOS": 7, "ELETRODUTO PISO": 5, "TEXTO ELETRICO": 4,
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
# Fonte usada para MEDIR os textos (planejamento e conferência de sobreposição). Fica na
# pasta fontes/ para a medida ser a mesma em qualquer PC: sem ela, cada sistema trocava o
# romans.shx por uma fonte diferente (no Linux DejaVu; no Windows outra mais larga) e o
# mesmo JSON dava desenhos diferentes — no Windows a conferência falhava.
FONTE_MEDIDA = "DejaVuSansCondensed.ttf"
fonts.font_manager.scan_folder(__import__("pathlib").Path(PASTA) / "fontes")
_FONTES = {}
# Largura REAL no AutoCAD: fontes/romans.lff é a Roman Simplex de Hershey (a mesma desenhada
# pelo romans.shx do AutoCAD; versão do LibreCAD, domínio público + GPLv2). Use onde o texto
# precisa CABER num espaço (célula da tabela, caixa do carimbo, cômodo). A DejaVu acima continua
# na medida do planejamento, para não mudar o resto do desenho.
FONTE_ROMANS = "romans.lff"
# True: TODO texto (planejamento e conferência) é medido na largura real do AutoCAD
MEDIR_COM_ROMANS = False
FOLGA_ROMANS = 1.35  # calibrado pelo print do AutoCAD do Arthur (quadro de cargas): +23% a +33%


def largura_romans(s, h, estilo="Standard", doc=None):
    larg = 1.0
    if doc is not None and estilo in doc.styles:
        larg = doc.styles.get(estilo).dxf.get("width", 1.0) or 1.0
    if FONTE_ROMANS not in _FONTES:
        _FONTES[FONTE_ROMANS] = fonts.make_font(FONTE_ROMANS, 1.0)
    return _FONTES[FONTE_ROMANS].text_width(s) * h * larg * FOLGA_ROMANS


def largura_texto(s, h, estilo="Standard", doc=None):
    if MEDIR_COM_ROMANS:
        return largura_romans(s, h, estilo, doc)
    larg = 1.0
    if doc is not None and estilo in doc.styles:
        larg = doc.styles.get(estilo).dxf.get("width", 1.0) or 1.0
    if FONTE_MEDIDA not in _FONTES:
        _FONTES[FONTE_MEDIDA] = fonts.make_font(FONTE_MEDIDA, 1.0)
    return _FONTES[FONTE_MEDIDA].text_width(s) * h * larg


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
    rot_g = e.dxf.get("rotation", 0.0)
    if (e.dxf.get("text_generation_flag", 0) & 6) == 6:
        # "de trás para frente" + "de cabeça para baixo" = girar 180°: com rotação 180 o
        # texto aparece NORMAL no AutoCAD (nomes de cômodo do arquiteto no AVA3)
        rot_g += 180.0
    rot = math.radians(rot_g % 360.0)
    if abs(rot) < 1e-9:
        return (x0, y1, x0 + w, y2)
    c, sn = math.cos(rot), math.sin(rot)
    px, py = (x, y)
    cantos = [(px + (a - px) * c - (b - py) * sn, py + (a - px) * sn + (b - py) * c)
              for a, b in ((x0, y1), (x0 + w, y1), (x0 + w, y2), (x0, y2))]
    return (min(p[0] for p in cantos), min(p[1] for p in cantos),
            max(p[0] for p in cantos), max(p[1] for p in cantos))


def caixa_texto_real(e):
    """Caixa do TEXT com a largura REAL da ROMANS do AutoCAD (largura_romans). A caixa_texto
    mede com a fonte estreita e, no nome do cômodo (h 18), dava ~40 % a menos: grupo de
    risquinhos e eletroduto passavam por cima do nome no AutoCAD."""
    r = caixa_texto(e)
    estilo = e.dxf.get("style", "Standard") or "Standard"
    fonte = ""
    try:
        if e.doc is not None and estilo in e.doc.styles:
            fonte = (e.doc.styles.get(estilo).dxf.get("font", "") or "").lower()
    except Exception:
        pass
    if estilo.upper() != "ROMANS" and "romans" not in fonte:
        # só a ROMANS tem a largura medida e calibrada no AutoCAD do Arthur (no AVA3 o
        # STANDARD também usa romans.shx: mesma largura)
        return r
    try:
        wr = largura_romans(e.dxf.text, e.dxf.height, estilo, e.doc)
    except Exception:
        return r
    w = r[2] - r[0]
    rot_g = e.dxf.get("rotation", 0.0) + (180.0 if (e.dxf.get("text_generation_flag", 0) & 6) == 6 else 0.0)
    if wr <= w or min(rot_g % 360.0, 360.0 - rot_g % 360.0) > 1e-6:
        return r
    extra = wr - w
    h = e.dxf.get("halign", 0)
    if h in (1, 4):
        return (r[0] - extra / 2, r[1], r[2] + extra / 2, r[3])
    if h == 2:
        return (r[0] - extra, r[1], r[2], r[3])
    return (r[0], r[1], r[2] + extra, r[3])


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
