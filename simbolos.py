"""Blocos dos pontos elétricos, legenda, moldura e carimbo da prancha.

Os blocos ADCE do AVA3 (AutoCAD Electrical) não estão neste PC. Aqui eles são recriados com o
MESMO NOME e a geometria básica de cada símbolo, em unidade de bloco (inseridos com as mesmas
escalas da versão Windows: tomadas e interruptor 81, luminária 71,144, QD 54). No AutoCAD, um
INSERT do AVA3 com o mesmo nome redefine os blocos e o desenho passa a usar os originais.

Regras que a geometria respeita (CLAUDE.md):
- luminária: círculo (caixa de passagem); a linha do meio separa nº/letra (cima) da potência;
- tomada: triângulo com a base na face da parede e o vértice para dentro do cômodo
  (baixa = vazio, média = meio preenchido, alta = cheio + círculo);
- interruptor: círculo ENCOSTADO na face da parede (ponto de inserção na face), todo dentro
  do cômodo;
- QD: retângulo encostado na parede.
"""
import os

import ezdxf

import casa
from casa_layout import Draw, br, largura_romans

LUMINARIA_R = 0.25          # raio do círculo da luminária (unidade do bloco)


# blocos ORIGINAIS do AVA3 (CLAUDE.md: "usar os blocos ADCE ORIGINAIS"); se o arquivo de
# referência não estiver na pasta, usa a geometria simplificada de criar_blocos_simples
REF_AVA3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "referencia",
                        "AVA3_RESIDENCIAL_2026_ARTHUR.dxf")
BLOCOS_AVA3 = ["ADCE_LINCT", "ADCE_INTS1", "ADCE_TB_2P", "ADCE_TM_2P", "ADCE_TA_2PT", "Adce_QDG-E"]


def criar_blocos(doc):
    if not os.path.isfile(REF_AVA3):
        print("  ! referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf não encontrado: blocos simplificados")
        return criar_blocos_simples(doc)
    from ezdxf.addons import Importer
    ref = ezdxf.readfile(REF_AVA3)
    imp = Importer(ref, doc)
    imp.import_blocks(BLOCOS_AVA3)
    imp.finalize()
    # interruptor PARALELO (three-way) = o mesmo círculo do ADCE_INTS1, PREENCHIDO (CLAUDE.md)
    (cx, cy), r = next(((e.dxf.center[0], e.dxf.center[1]), e.dxf.radius)
                       for e in doc.blocks["ADCE_INTS1"] if e.dxftype() == "CIRCLE")
    b = doc.blocks.new("ADCE_INTP1")
    b.add_circle((cx, cy), r)
    h = b.add_hatch(color=256)
    h.paths.add_edge_path().add_arc((cx, cy), r, 0, 360)


def criar_blocos_simples(doc):
    b = doc.blocks.new("ADCE_LINCT")
    b.add_circle((0, 0), LUMINARIA_R)
    b.add_line((-LUMINARIA_R, 0), (LUMINARIA_R, 0))

    b = doc.blocks.new("ADCE_INTS1")
    b.add_circle((0.06, 0), 0.06)
    b.add_line((0.06 - 0.0424, -0.0424), (0.06 + 0.0424, 0.0424))

    # interruptor paralelo (three-way): mesmo círculo, dois traços internos
    b = doc.blocks.new("ADCE_INTP1")
    b.add_circle((0.06, 0), 0.06)
    b.add_line((0.06 - 0.0424, -0.0424), (0.06 + 0.0424, 0.0424))
    b.add_line((0.06 - 0.0424, 0.0424), (0.06 + 0.0424, -0.0424))

    tri = [(0, -0.09), (0.16, 0), (0, 0.09)]
    b = doc.blocks.new("ADCE_TB_2P")
    b.add_lwpolyline(tri, close=True)

    b = doc.blocks.new("ADCE_TM_2P")
    b.add_lwpolyline(tri, close=True)
    h = b.add_hatch(color=256)
    h.paths.add_polyline_path([(0, -0.09), (0.08, -0.045), (0.08, 0.045), (0, 0.09)])

    b = doc.blocks.new("ADCE_TA_2PT")
    b.add_lwpolyline(tri, close=True)
    b.add_circle((0.1, 0), 0.1)
    h = b.add_hatch(color=256)
    h.paths.add_polyline_path(tri)

    b = doc.blocks.new("Adce_QDG-E")
    b.add_lwpolyline([(-0.5, 0), (0.5, 0), (0.5, 0.25), (-0.5, 0.25)], close=True)
    h = b.add_hatch(color=256)
    h.paths.add_polyline_path([(-0.5, 0), (0.5, 0), (-0.5, 0.25)])


# ------------------------------------------------------------------ prancha
MOLDURA = (0.0, 0.0, 2580.0, 1785.0)
LEG_BOX = (2075.0, 1154.0, 2517.0, 1729.0)     # mesma região da legenda do AVA3 (deslocada)
CAR_BOX = (2003.0, 24.0, 2553.0, 854.0)        # mesma região do carimbo do AVA3 (deslocada)

# campos do carimbo (CLAUDE.md: IFES Campus Vitória, Técnico em Eletrotécnica, campo ART, em
# toda folha; ESCALA: INDICADAS = cada desenho mostra a sua). Valores não informados ficam "?????"
# Campos vêm de "carimbo" no JSON da casa.
_C = casa.CARIMBO
CARIMBO = [
    ("TÍTULO", f"{casa.NOME} - PLANTA, QUADRO DE CARGAS E UNIFILAR"),
    ("OBRA", f"{casa.NOME} {br(casa.LARGURA)} x {br(casa.ALTURA)} m"),
    ("PROJETO", _C.get("projeto") or "?????"),
    ("RESPONSÁVEL", _C.get("responsavel") or "?????"),
    ("ART", _C.get("art") or "?????"),
    ("ESCALA", "INDICADAS"),
    ("DATA", _C.get("data") or "?????"),
    ("PRANCHA", _C.get("prancha") or "01/01"),
]


def desenhar_prancha(doc):
    d = Draw(doc)
    x1, y1, x2, y2 = MOLDURA
    d.pline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], "FORMATO", closed=True)
    m = 20.0
    d.pline([(x1 + m, y1 + m), (x2 - m, y1 + m), (x2 - m, y2 - m), (x1 + m, y2 - m)], "FORMATO",
            closed=True, width=1.0)
    desenhar_legenda(d)
    desenhar_carimbo(d)


def desenhar_legenda(d):
    x1, y1, x2, y2 = LEG_BOX
    d.pline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], "LEGENDA", closed=True)
    d.text("LEGENDA", ((x1 + x2) / 2, y2 - 22), 14, "LEGENDA", style="T120")
    d.line((x1, y2 - 42), (x2, y2 - 42), "LEGENDA")

    def leg_txt(txt, xt, y):
        # altura 7, ou menor se o texto (na largura real do romans) passaria da borda
        w = largura_romans(txt, 1.0, d.ESTILO.get("LEGENDA", "ROMANS"), d.doc)
        d.text(txt, (xt, y), min(7.0, (x2 - 8 - xt) / w), "LEGENDA", align="ml")
    itens = [
        ("ADCE_LINCT", 71.144, "PONTO DE LUZ NO TETO / CAIXA DE PASSAGEM (MÁX. 8 BOCAS)"),
        ("ADCE_INTS1", 81, "INTERRUPTOR SIMPLES (1,30 m)"),
        ("ADCE_INTP1", 81, "INTERRUPTOR PARALELO / THREE-WAY (1,30 m)"),
        ("ADCE_TB_2P", 81, "TOMADA BAIXA 2P+T (0,30 m) 127 V"),
        ("ADCE_TM_2P", 81, "TOMADA MÉDIA 2P+T (1,30 m) 127 V"),
        ("ADCE_TA_2PT", 81, "TOMADA ALTA 2P+T (2,00 m) 220 V"),
        ("Adce_QDG-E", 54, "QUADRO DE DISTRIBUIÇÃO (QDC) h = 1,50 m"),
    ]
    y = y2 - 70
    xs, xt = x1 + 40, x1 + 85
    for nome, esc, txt in itens:
        dx = {"ADCE_INTS1": -5, "ADCE_INTP1": -5, "ADCE_TB_2P": -6, "ADCE_TM_2P": -6, "ADCE_TA_2PT": -8}.get(nome, 0)
        d.block(nome, (xs + dx, y - (6 if nome == "Adce_QDG-E" else 0)), esc, 0, "LEGENDA")
        leg_txt(txt, xt, y)
        y -= 40
    # linhas de eletroduto (cores iguais às da fiação)
    for cor, lt, txt in ((143, "CONTINUOUS", "ELETRODUTO PRINCIPAL (TRONCO) - TETO, SPLINE"),
                         (52, "CONTINUOUS", "RAMAL (QD/LUMINÁRIA -> PONTO) - TETO, SPLINE"),
                         (143, "DASHED", "ELETRODUTO SUBTERRÂNEO (PISO EXTERNO)")):
        e = d.line((xs - 25, y), (xs + 25, y), "LEGENDA")
        e.dxf.color = cor
        e.dxf.linetype = lt
        leg_txt(txt, xt, y)
        y -= 34
    # risquinhos
    for k, (tk, txt) in enumerate((("F", "FASE"), ("N", "NEUTRO"), ("T", "TERRA"),
                                    ("R", "RETORNO"))):
        cx = x1 + 40
        e = d.line((cx - 12, y), (cx + 12, y), "LEGENDA")
        e.dxf.color = 52
        for a, b in {"F": [((cx, y - 6), (cx, y + 6))],
                     "N": [((cx, y - 6), (cx, y + 6)), ((cx - 2.9, y + 6), (cx, y + 6))],
                     "T": [((cx, y), (cx, y + 6)), ((cx - 2.4, y + 6), (cx + 2.4, y + 6))],
                     "R": [((cx, y), (cx, y + 6))]}[tk]:
            d.line(a, b, "LEGENDA").dxf.color = 52
        leg_txt(f"CONDUTOR {txt}", xt, y)
        y -= 28


def _caber_no_carimbo(d, valor, largura, y, passo, h=13.0, h_min=8.0):
    """Valor do campo do carimbo dentro da caixa: uma linha em altura 13 se couber; senão,
    duas linhas (quebra no espaço mais perto do meio); se ainda não couber, reduz a altura
    até 8. Devolve [(texto, y, altura)]."""
    def larg(t, hh):
        # largura real do romans.shx do AutoCAD (no AutoCAD o título passava da caixa)
        return largura_romans(t, hh, "ROMANS", d.doc)

    if larg(valor, h) <= largura:
        return [(valor, y - passo + 24, h)]
    espacos = [i for i, c in enumerate(valor) if c == " "]
    if espacos:
        meio = min(espacos, key=lambda i: abs(i - len(valor) / 2))
        linhas = [valor[:meio].strip(), valor[meio + 1:].strip()]
    else:
        linhas = [valor]
    while h > h_min and max(larg(t, h) for t in linhas) > largura:
        h -= 0.5
    if len(linhas) == 1:
        return [(linhas[0], y - passo + 24, h)]
    # duas linhas entre o nome do campo (y - 16) e a linha de baixo (y - passo)
    return [(linhas[0], y - passo / 2 + 2, h), (linhas[1], y - passo / 2 - h * 1.7 + 2, h)]


def desenhar_carimbo(d):
    x1, y1, x2, y2 = CAR_BOX
    d.pline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], "PRANCHA", closed=True, width=1.0)
    d.text("IFES - CAMPUS VITÓRIA", ((x1 + x2) / 2, y2 - 30), 18, "PRANCHA", style="T120")
    d.text("CURSO TÉCNICO EM ELETROTÉCNICA", ((x1 + x2) / 2, y2 - 56), 11, "PRANCHA")
    d.text("PROJETO DE INSTALAÇÕES ELÉTRICAS", ((x1 + x2) / 2, y2 - 80), 10, "PRANCHA")
    d.line((x1, y2 - 100), (x2, y2 - 100), "PRANCHA")
    y = y2 - 100
    passo = (y2 - 100 - y1) / len(CARIMBO)
    for campo, valor in CARIMBO:
        d.text(campo, (x1 + 12, y - 16), 8, "PRANCHA", align="ml")
        for txt, yy, h in _caber_no_carimbo(d, valor, x2 - x1 - 24, y, passo):
            d.text(txt, (x1 + 12, yy), h, "PRANCHA", align="ml")
        y -= passo
        if y > y1 + 1:
            d.line((x1, y), (x2, y), "PRANCHA")
