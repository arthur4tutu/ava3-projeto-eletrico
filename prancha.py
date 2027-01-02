"""Etapa 8 — PRANCHA A1: planta + quadro de cargas + unifilar + trifilar + legenda + carimbo, e PDF.

Lê o _entrada.dxf (com _circuitos.json e _eletrodutos.txt ao lado) e grava um DXF só com a folha,
no padrão da prancha 01/04 do AVA3 do Arthur, e o PDF em tamanho A1 real (841 x 594 mm).
  - legenda só com os símbolos que o desenho usa, com as frases dele;
  - carimbo copiado da referência (só leitura); dado que faltar sai como "?????";
  - a planta fica em tamanho REAL no DXF (cm) e a folha cresce ou diminui com a escala: em 1:50,
    1 mm no papel = 5 cm (plotagem 1/5). Sem --escala: plotagem 1/3 do AVA3 e "ESC. ?????".

Uso:  python3 prancha.py saida/<nome>_entrada.dxf --janela x0 y0 x1 y1 [--carimbo dados.json]
                         [--escala 1:30]
"""
import argparse
import json
import os
import re
import sys

import ezdxf
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment as AL
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)

# o casa_layout lê o .json da linha de comando como arquivo de casa: esconde o do carimbo dele
_ARGS, sys.argv = sys.argv, sys.argv[:1]
import circuitos                                                                    # noqa: E402
import entrada                                                                      # noqa: E402
import normas                                                                       # noqa: E402
from casa_layout import largura_romans                                              # noqa: E402
sys.argv = _ARGS

AQUI = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(AQUI, "referencia", "AVA3_RESIDENCIAL_2026_ARTHUR.dxf")
PLOT = 3.0                                     # medidas daqui: 3 unidades por mm (folha do AVA3)
A1 = (841.0, 594.0)
XD, YB = 102832.18, -8064.37                   # canto de baixo, à direita, da folha do AVA3
XE, YT = XD - A1[0] * PLOT, YB + A1[1] * PLOT
MARG_E, MARG = 25 * PLOT, 10 * PLOT            # margem de 25 mm à esquerda e 10 mm nas outras
CAR = (102264.0, -8036.0, 102804.0, -7215.0)   # carimbo na referência
XCAR = 102265.0
APP = "AVA3PONTO"
FALTA = "?????"

# texto que está no carimbo da referência -> campo do JSON
CAMPOS = {"CONDOMÍNIO RESIDENCIAL-TURMA N2": "obra", "???????EPP CNPJ: 0????": "proprietario",
          "RALF MAJEVSKI SANTOS CREA ??????????????": "autor", "?????": "endereco",
          "MAJEVSKI": "autoria_revisao", "??????": "data_revisao", "2026": "data",
          "DETALHE MALHA DE TERRA-NOTAS GERAIS": "titulo", "01/04": "prancha",
          "????????????????????????": "numero", "- ART Nº ????????????????????": "art",
          "Endereço: ???????????????????/": "rodape_rua", "COLINA DE LARANJEIRAS - SERRA": "endereco_rodape",
          "TEL.: (0xx27) ????????????": "telefone"}
PREFIXO = {"art": "- ART Nº ", "rodape_rua": "Endereço: ", "telefone": "TEL.: "}

# (bloco, frase do Arthur, escala na legenda, deslocamento até o centro da coluna)
LEGENDA = [
    ("ADCE_TB_2P", "Tomada de uso geral baixa, a 0.30m do piso acabado.", 81),
    ("ADCE_TM_2P", "Tomada de uso geral média, a 1.30m do piso acabado.", 81),
    ("ADCE_TA_2PT", "Tomada de uso específico alta, a 2.00m do piso acabado, 220 V", 81),
    ("ADCE_TM-IT1", "Tomada com interruptor de uma seção média, a 1.30m do piso acabado.", 81),
    ("ADCE_TM-IT2", "Tomada com interruptor de duas seções média, a 1.30m do piso acabado.", 81),
    ("ADCE_TM-IT3", "Tomada com interruptor de três seções média, a 1.30m do piso acabado.", 81),
    ("ADCE_TM-IT1P", "Tomada com interruptor paralelo média, a 1.30m do piso acabado.", 81),
    ("ADCE_INTS1", "Interruptor de uma seção, a 1.30m do piso acabado.", 81),
    ("ADCE_INTS3", "Interruptor de três seções, a 1.30m do piso acabado.", 81),
    ("ADCE_INTP1", "Interruptor paralelo de uma seção, a 1.30m do piso acabado.", 81),
    ("ADCE_LINCT", "Ponto de luz no teto.", 43.2),
    ("ADCE_CXINTER", "Caixa para interfone.", 54),
    ("ADCE_CP-ALV-70x70", "Caixa de passagem 70x70cm de alvenaria no piso.", 32.4),
    ("#continua", "Eletroduto embutido na alvenaria", 0),
    ("#tracejada", "Eletroduto embutido no chão", 0),
    ("Adce_QDG-E", "Quadro de distribuição geral embutido, a 1.50m do piso acabado.", 54),
    ("ADCE_FIOLG", "Fios:  Fase Neutro Retorno Terra Paralelo.", 54),
    ("ARANDELA_EXT", "Arandela externa parede", None),
    ("BALIZADOR_PISO", "Balizador de Piso embutido", None),
    ("ESPETO_JARDIM", "Projetor/espeto de jardim", None),
]


def caixa(e):
    try:
        b = bbox.extents([e], fast=True)
    except Exception:
        return None
    return (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y) if b.has_data else None


def dentro(b, j, f=1.0):
    return b[0] >= j[0] - f and b[1] >= j[1] - f and b[2] <= j[2] + f and b[3] <= j[3] + f


def info_ponto(e):
    return json.loads("".join(t.value for t in e.get_xdata(APP) if t.code == 1000))


def limpar(doc, janela):
    """Fica só a planta (o que está inteiro na janela); sai o resto do arquivo do arquiteto, as
    diagonais de conferência e os diagramas soltos, que são redesenhados na folha."""
    ms = doc.modelspace()
    for e in list(ms):
        b = caixa(e)
        if b is None or not dentro(b, janela) or e.dxf.layer in (
                "CONFERENCIA DIAGONAIS", "CONFERENCIA DIVISAS", circuitos.LAYER_QUADRO):
            ms.delete_entity(e)


def tres_secoes(doc):
    """O interruptor k,l,m do jardim vira o círculo dividido em 3 (o do ADCE_TM-IT3 do Arthur)."""
    n = 0
    for e in doc.modelspace().query('INSERT[name=="ADCE_INTS1"]'):
        if e.has_xdata(APP) and len((info_ponto(e).get("letra") or "").split(",")) == 3:
            if "ADCE_INTS3" not in doc.blocks:
                c = next(v for v in doc.blocks["ADCE_INTS1"] if v.dxftype() == "CIRCLE")
                bl, (cx, cy), r = doc.blocks.new("ADCE_INTS3"), c.dxf.center.vec2, c.dxf.radius
                bl.add_circle((cx, cy), r)
                for dx, dy in ((1, 0), (-0.7071, 0.7071), (-0.7071, -0.7071)):
                    bl.add_line((cx, cy), (cx + r * dx, cy + r * dy))
            e.dxf.name = "ADCE_INTS3"
            n += 1
    return n


def eh_parede(lay):
    return lay == "PAREDES" or lay.upper().endswith("-WALL")


def soltar_nomes(doc):
    """Nome de cômodo cortado por raminho/eletroduto anda para o lugar livre mais perto."""
    from casa_layout import caixa_texto_real
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    ms, obst = doc.modelspace(), []
    for e in ms:
        lay, t = e.dxf.layer, e.dxftype()
        if lay == "ELETRODUTOS" or lay in ("PAREDES", "Portas") or eh_parede(lay) or "DOOR" in lay.upper():
            if t == "LINE":
                obst.append((e, LineString([e.dxf.start.vec2, e.dxf.end.vec2])))
            elif t == "LWPOLYLINE":             # planta de fora: parede em polilinha
                p = [(x, y) for x, y in e.get_points("xy")]
                obst.append((e, LineString(p + p[:1] if e.closed else p)))
            elif t in ("SPLINE", "ARC"):
                obst.append((e, LineString([(v.x, v.y) for v in e.flattening(0.5)])))
        if t == "TEXT" or (t == "INSERT" and e.has_xdata(APP)):
            b = caixa_texto_real(e) if t == "TEXT" else caixa(e)
            if b:
                obst.append((e, box(*b)))
    movidos = []
    for e in ms.query('TEXT[layer=="TEXTO"]'):
        b = caixa_texto_real(e)
        eu = box(*b)
        if not any(o.dxf.layer == "ELETRODUTOS" and o.dxftype() == "LINE" and g.intersects(eu) for o, g in obst):
            continue
        perto = unary_union([g for o, g in obst if o is not e and g.distance(eu) < 160])
        ops = sorted(((dx, dy) for dx in range(-150, 151, 3) for dy in range(-150, 151, 3)),
                     key=lambda d: d[0] ** 2 + d[1] ** 2)
        for dx, dy in ops:
            novo = box(b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy)
            # o caminho do centro velho ao novo não atravessa parede: continua no mesmo cômodo
            rota = LineString([eu.centroid, novo.centroid]) if dx or dy else None
            if perto.distance(novo) > 2 and not (rota and any(
                    eh_parede(o.dxf.layer) and g.intersects(rota) for o, g in obst)):
                e.translate(dx, dy, 0)
                movidos.append(e.dxf.text)
                break
        else:
            print(f"  ! nome {e.dxf.text} cortado por raminho e sem lugar livre — conferir")
    return movidos


def carimbo(doc, ref, dados):
    from ezdxf.addons import Importer
    ents, lidos = [], set()
    for e in ref.modelspace():
        b = caixa(e)
        if b and dentro(b, CAR, 0):
            ents.append(e)
    antes = {e.dxf.handle for e in doc.modelspace()}
    imp = Importer(ref, doc)
    imp.import_entities(ents)
    imp.finalize()
    for e in doc.modelspace():
        if e.dxf.handle in antes or e.dxftype() not in ("TEXT", "MTEXT"):
            continue
        t = (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()).strip()
        campo = CAMPOS.get(t)
        if campo:
            novo = PREFIXO.get(campo, "") + str(dados.get(campo, FALTA))
            if e.dxftype() == "TEXT":
                e.dxf.text = novo
            else:
                e.text = novo
            lidos.add(campo)
            continue
        antes.add(e.dxf.handle)                 # rótulos dele: ficam como estão
    if set(CAMPOS.values()) - lidos:
        raise SystemExit(f"NÃO SALVO: campo do carimbo não encontrado: {set(CAMPOS.values()) - lidos}")
    return sorted(c for c in lidos if c not in dados), antes


def legenda(doc, y):
    ms = doc.modelspace()
    nomes = {e.dxf.name for e in ms.query("INSERT") if e.has_xdata(APP)}
    trac = any(e.dxf.linetype.upper() == "DASHED" for e in ms.query('SPLINE[layer=="ELETRODUTOS"]'))
    usa = nomes | {"#continua", "ADCE_FIOLG"} | ({"#tracejada"} if trac else set())
    sem = nomes - {n for n, *_ in LEGENDA}
    if sem:
        raise SystemExit(f"NÃO SALVO: símbolo do desenho sem frase na legenda: {sem}")
    x0, xc, x1, lin, cab = 102339.4, 102423.0, 102766.0, 25.9, 41.0
    meio = (x0 + xc) / 2
    linhas = [r for r in LEGENDA if r[0] in usa]
    L2, L1, LS = ({"layer": n} for n in ("TXT_2", "TXT_1", "LEGENDA"))
    for n in ("TXT_2", "TXT_1", "LEGENDA"):
        if n not in doc.layers:
            doc.layers.add(n, color=7)
    yf = y - cab - lin * len(linhas)
    for i in range(len(linhas) + 1):
        ms.add_line((x0, y - cab - lin * i), (x1, y - cab - lin * i), dxfattribs=L2)
    ms.add_line((x0, y), (x1, y), dxfattribs=L2)
    ms.add_line((x0, y), (x0, yf), dxfattribs=L2)
    ms.add_line((x1, y), (x1, yf), dxfattribs=L2)
    ms.add_line((xc, y - cab), (xc, yf), dxfattribs=L2)
    ms.add_text("L E G E N D A", height=16.2, dxfattribs={**L2, "style": "ROMANS"}).set_placement(
        ((x0 + x1) / 2, y - cab / 2), align=AL.MIDDLE_CENTER)
    for i, (nome, frase, esc) in enumerate(linhas):
        yy = y - cab - lin * (i + 0.5)
        w = min(1.0, (x1 - xc - 16) / largura_romans(frase, 5.4, "ROMANS"))
        ms.add_text(frase, height=5.4, dxfattribs={**L1, "style": "ROMANS", "width": w}).set_placement(
            (xc + 11, yy), align=AL.MIDDLE_LEFT)
        if nome[0] == "#":
            if nome == "#continua":
                ms.add_line((meio - 32, yy), (meio + 32, yy), dxfattribs=LS)
            else:                                    # traços desenhados: iguais em qualquer LTSCALE
                for k in range(8):
                    ms.add_line((meio - 30 + 8 * k, yy), (meio - 26 + 8 * k, yy), dxfattribs=LS)
            continue
        if esc is None:                              # símbolos do jardim: cabem na altura da linha
            b = bbox.extents(doc.blocks[nome], fast=True)
            esc = min(18.0 / b.size.y, 40.0 / b.size.x)
        e = ms.add_blockref(nome, (0, 0), dxfattribs={**LS, "xscale": esc, "yscale": esc, "zscale": esc})
        b = caixa(e)
        e.translate(meio - (b[0] + b[2]) / 2, yy - (b[1] + b[3]) / 2, 0)
    return yf, [r[0] for r in linhas]


def tabela_eletrodutos(f, txt, x, y):
    """Eletroduto de cada trecho do tronco (taxa de 40 %), do _eletrodutos.txt"""
    pad = re.compile(r"^\s+(.+?) -> (.+?)\s{2,}(\d+)\s+[\d.]+\s+([\d.]+)\s+(\S.*?)\s*$")
    linhas = [m.groups() for m in map(pad.match, open(txt, encoding="utf-8")) if m]
    if not linhas:
        raise SystemExit("NÃO SALVO: não achei os trechos no " + txt)
    cols, h, lin = (150, 52, 78, 62), 4.2, 11.0
    f.txt("ELETRODUTOS DO TRONCO (TAXA DE 40%)", x, y + 5, 5.3)
    corpo = [("TRECHO", "CIRC.", "CABOS (mm2)", "ELETROD.")] + \
        [(f"{a} - {b}", n, area.replace(".", ","), "%%c" + tubo) for a, b, n, area, tubo in linhas]
    for i, r in enumerate(corpo):
        xx = x
        for j, (v, w) in enumerate(zip(r, cols)):
            yy = y - lin * (i + 0.5)
            f.txt(v, xx + (4 if j == 0 else w / 2), yy, h, AL.MIDDLE_LEFT if j == 0 else AL.MIDDLE_CENTER)
            if j == 0 and i:                # nome comprido de cômodo: estreita até caber na coluna
                from casa_layout import caixa_texto_real
                t = f.ms.query("TEXT")[-1]
                c = caixa_texto_real(t)
                if c[2] - c[0] > w - 8:
                    t.dxf.width = (w - 8) / (c[2] - c[0])
            xx += w
    for i in range(len(corpo) + 1):
        f.linha(x, y - lin * i, x + sum(cols), y - lin * i)
    xx = x
    for w in (*cols, 0):
        f.linha(xx, y, xx, y - lin * len(corpo))
        xx += w
    return y - lin * len(corpo)


def sobreposicoes(doc, ignora):
    """Textos da parte nova da folha: nenhum em cima de outro nem saindo da margem (largura real)."""
    from casa_layout import caixa_texto_real
    def cx(t):
        """caixa real, contando o estreitamento (width) do próprio texto"""
        k, w = t.dxf.get("width", 1.0), t.dxf.get("width", 1.0)
        t.dxf.width = 1.0
        a = caixa_texto_real(t)
        t.dxf.width = w
        if k >= 1:
            return a
        d, h = (a[2] - a[0]) * (1 - k), t.dxf.get("halign", 0)
        e, r = (d / 2, d / 2) if h in (1, 4) else (d, 0) if h == 2 else (0, d)
        return (a[0] + e, a[1], a[2] - r, a[3])
    ts = [(t, cx(t)) for t in doc.modelspace().query("TEXT")
          if t.dxf.handle not in ignora and t.dxf.text.strip()]
    ruins = []
    lim = (XE + MARG_E, YB + MARG, XD - MARG, YT - MARG)
    for i, (t, a) in enumerate(ts):
        if not dentro(a, lim, 0):
            ruins.append(("fora da margem", t.dxf.text, tuple(round(v) for v in a)))
        for u, b in ts[i + 1:]:
            if min(a[2], b[2]) - max(a[0], b[0]) > 0.3 and min(a[3], b[3]) - max(a[1], b[1]) > 0.3:
                ruins.append(("texto sobre texto", t.dxf.text, u.dxf.text))
    return ruins


def folha_papel(doc, real):
    """Layout "PRANCHA A1" pronto para plotar em A1; real = caixa da folha no modelo."""
    if "PRANCHA A1" in doc.layouts:
        doc.layouts.delete("PRANCHA A1")
    lay = doc.layouts.new("PRANCHA A1")
    lay.page_setup(size=A1, margins=(0, 0, 0, 0), units="mm")
    x0, y0, x1, y1 = real
    lay.add_viewport(center=(A1[0] / 2, A1[1] / 2), size=A1,
                     view_center_point=((x0 + x1) / 2, (y0 + y1) / 2), view_height=y1 - y0, status=2)


def pdf(dxf, destino, png, real):
    """PDF vetorial em A1 real. Tronco azul, ramais em ocre (o amarelo some no papel), resto preto."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from fiacao import AZUL
    d = ezdxf.readfile(dxf)
    for s in d.styles:
        if "ARIAL" not in s.dxf.name.upper() and "ROMANS" in (s.dxf.font or "").upper():
            s.dxf.font = "romans_pt.lff"            # o mesmo traço da romans.shx do AutoCAD
    for lay in d.layers:
        lay.rgb = (0, 0, 0)
    for ents in [d.modelspace(), *(b for b in d.blocks if not b.is_any_layout)]:
        for e in ents:
            if not e.dxf.is_supported("color"):
                continue
            tubo = e.dxftype() == "SPLINE" and e.dxf.layer == "ELETRODUTOS"
            azul = tubo and e.dxf.color == AZUL
            e.dxf.color = 256
            e.dxf.discard("true_color")
            if tubo:
                e.rgb = (0, 60, 200) if azul else (176, 112, 0)
                e.dxf.lineweight = 50 if azul else 30
    fig = plt.figure(figsize=(A1[0] / 25.4, A1[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR,
                        lineweight_scaling=0.7)
    Frontend(RenderContext(d), MatplotlibBackend(ax, adjust_figure=False), config=cfg).draw_layout(
        d.modelspace(), finalize=False)
    ax.set_aspect("auto")
    ax.set_xlim(real[0], real[2])
    ax.set_ylim(real[1], real[3])
    ax.axis("off")
    fig.savefig(destino)
    fig.savefig(png, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--janela", nargs=4, type=float, required=True, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--carimbo")
    ap.add_argument("--escala")
    a = ap.parse_args()
    k = 1.0
    if a.escala:
        esc = re.fullmatch(r"1[:/](\d+)", a.escala.strip())
        if not esc:
            raise SystemExit("Escala no formato 1:50")
        a.escala = f"1:{esc.group(1)}"
        k = int(esc.group(1)) / 10 / PLOT            # quanto a folha cresce em volta da planta real
    base = a.dxf[:-len("_entrada.dxf")] if a.dxf.endswith("_entrada.dxf") else os.path.splitext(a.dxf)[0]
    dados = json.load(open(a.carimbo, encoding="utf-8")) if a.carimbo else {}
    circs = sorted(json.load(open(base + "_circuitos.json", encoding="utf-8")), key=lambda c: c["n"])
    ent = entrada.entrada(sum(c["W"] for c in circs))
    for c in circs:
        c["Ip"], c["Ic"] = c["W"] / c["V"], circuitos.I0[c["fio"]] * c["fca"] * circuitos.FCT
        c["por_fase"] = {k: c["W"] // len(c["fase"]) for k in c["fase"]}
    carga = {k: sum(c["por_fase"].get(k, 0) for c in circs) for k in "ABC"}

    doc, ref = ezdxf.readfile(a.dxf), ezdxf.readfile(REF)
    if circuitos.unidade_m(doc) != 100:
        raise SystemExit("A folha do AVA3 é em cm; esta planta está em outra unidade. Conferir com o Arthur.")
    ms = doc.modelspace()
    limpar(doc, a.janela)
    sem = {e.dxf.layer for e in ms if e.dxf.layer not in doc.layers}
    if sem:
        raise SystemExit(f"NÃO SALVO: layer usada e não criada (sumiria no papel): {sorted(sem)}")
    falta = [n for n in ("ADCE_FIOLG",) if n not in doc.blocks]
    if falta:
        from ezdxf.addons import Importer
        imp = Importer(ref, doc)
        imp.import_blocks(falta)
        imp.finalize()
    k3 = tres_secoes(doc)

    movidos = soltar_nomes(doc)

    # a planta vai para a esquerda da folha, com lugar para o título embaixo
    xi, yi, xs, ys = XE + MARG_E, YB + MARG, XD - MARG, YT - MARG
    corpo = [e for e in ms if caixa(e)]
    area = [e for e in corpo if e.dxftype() == "TEXT" and re.fullmatch(r"[\d.,]+ ?m[2²]", e.dxf.text.strip())]
    pl = [caixa(e) for e in corpo if e not in area]
    px0, py0 = min(b[0] for b in pl), min(b[1] for b in pl)
    px1, py1 = max(b[2] for b in pl), max(b[3] for b in pl)
    pw, ph = (px1 - px0) / k, (py1 - py0) / k        # tamanho da planta nas medidas da folha
    sobra = ys - yi - 45 - ph                        # altura livre embaixo da planta
    embaixo = sobra > 780                            # cabe o trifilar embaixo da planta
    larg_c = max(pw + 60, 720) if embaixo else max(1096, pw + 24)  # largura da coluna da planta
    xm = xi + larg_c
    if pw > larg_c - 20 or sobra < 65 or larg_c > 1200:
        raise SystemExit(f"NÃO SALVO: a planta ({px1 - px0:.0f} x {py1 - py0:.0f} cm) não cabe na folha A1 "
                         "nesta escala. O Arthur decide outra.")
    plx, ply = (xi + xm) / 2 - pw / 2, ys - 45 - ph  # canto de baixo da planta na folha
    ignora = {e.dxf.handle for e in ms}

    est = {"style": "ROMANS"}
    for n in (circuitos.LAYER_QUADRO, "ELAUX00", "ELAUX01", "ELAUX02"):
        if n not in doc.layers:
            doc.layers.add(n, color=2)
    for r in ((XE, YB, XD, YT), (xi, yi, xs, ys)):
        ms.add_lwpolyline([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], close=True,
                          dxfattribs={"layer": "0"})
    faltam, dele = carimbo(doc, ref, dados)
    folha = str(dados.get("prancha", FALTA))

    # planta: título
    f = entrada.Folha(doc, (0, 0), 1.5)
    f.folha = folha
    yb, tx = ply, plx + 20
    f.titulo(1, "PLANTA BAIXA - INSTALAÇÕES ELÉTRICAS", tx / 1.5, (yb - 40) / 1.5)
    for t in [t for t in ms.query("TEXT") if t.dxf.handle not in ignora and t.dxf.text == "SEM ESCALA"]:
        t.dxf.text, t.dxf.height = f"ESC. {a.escala or FALTA}", 5.4
        t.set_placement((tx + 15, yb - 50))
    # coluna do meio: quadro, unifilar, trifilar + tabela + memorial
    x0, x1 = xm + 14, XCAR - 14
    larg_q = 881 + 48
    fq = (x1 - x0) / larg_q
    yq = ys - 14 - 24 * fq
    lq, hq = circuitos.quadro(doc, circs, carga, 100, (x0, yq), fator=fq)
    assert lq <= x1 - x0 + 0.1
    eu = (x1 - x0) / 634
    f1 = entrada.Folha(doc, (x0, yq - hq - 62), eu)
    f1.folha = folha
    hu = entrada.unifilar(f1, circs, ent, 281, 0, 2) * eu
    yt = yq - hq - 62 - hu - 25
    mem = entrada.texto_entrada(ent)
    if embaixo:                                      # folha folgada: trifilar e tabela sob a planta
        topo = yb - 85
        et = min(1.6, (topo - yi - 14) / 462)
        f2 = entrada.Folha(doc, (xm - 214 * et, topo - 40 * et), et)
        f3 = entrada.Folha(doc, (xi + 14, topo - 20), (larg_c - 214 * et - 40) / 342)
        for i, l_ in enumerate(mem):                 # memorial no vazio embaixo do padrão de entrada
            f1.txt(l_, 5, -240 - 10 * i, 4.6 if i == 0 else 4.2, estilo="ARIAL")
        tabela_eletrodutos(f3, base + "_eletrodutos.txt", 0, 0)
    else:
        et = 1.3
        lado = x1 - x0 >= 342 * 1.25 + 214 * et + 20         # tabela e trifilar cabem lado a lado
        if not lado and sobra < 340:
            raise SystemExit("NÃO SALVO: a tabela de eletrodutos não cabe ao lado do trifilar nem sob a planta.")
        f2 = entrada.Folha(doc, (x1 - 214 * et if lado else (x0 + x1 - 214 * et) / 2, yt - 40 * et), et)
        f3 = entrada.Folha(doc, (x0, yt - 20) if lado else (xi + 34, yb - 110), 1.25)
        fim = tabela_eletrodutos(f3, base + "_eletrodutos.txt", 0, 0)
        mx, my = (0, fim - 24) if lado else (342 + 40, 0)    # planta larga: memorial ao lado da tabela
        for i, l_ in enumerate(mem):
            f3.txt(l_, mx, my - 9.5 * i, 4.4 if i == 0 else 3.8, estilo="ARIAL")
    f2.folha = folha
    entrada.trifilar(f2, circs, ent, 0, 0, 3)
    entrada.conferir(circs, {"unifilar": f1.usados["unifilar"], "espinha": f2.usados["espinha"]})

    # legenda e notas
    yl, simbolos = legenda(doc, ys - 14)
    notas = ["NOTAS", "- ELETRODUTOS FORA DA TABELA DO TRONCO SERÃO DE", "  %%c20 mm.",
             "- CONDUTORES NÃO COTADOS SERÃO DE 2,5 mm2.", "- TOMADAS NÃO COTADAS SERÃO DE 100 W.",
             "- FIAÇÃO DE ENTRADA: VER DIAGRAMA UNIFILAR E", "  QUADRO DE CARGAS.", f"- TABELAS DE CÁLCULO: {normas.NBR}."]
    for i, n in enumerate(notas):
        ms.add_text(n, height=7.2 if i == 0 else 5.4, dxfattribs={"layer": "TXT_1", **est}).set_placement(
            (102339.4, yl - 26 - 13 * i))
    if yl - 26 - 13 * len(notas) < CAR[3]:
        raise SystemExit("NÃO SALVO: legenda e notas não cabem acima do carimbo.")

    ruins = sobreposicoes(doc, ignora | dele)
    # a folha cresce em volta do canto (XD, YB); a planta fica do tamanho real e vai para o lugar dela
    from ezdxf.math import Matrix44
    mt = Matrix44.translate(-XD, -YB, 0) @ Matrix44.scale(k, k, k) @ Matrix44.translate(XD, YB, 0)
    if k != 1:
        for e in list(ms):
            if e.dxf.handle not in ignora:
                e.transform(mt)
                e.dxf.ltscale = e.dxf.ltscale * k

    def T(x, y):
        return XD + (x - XD) * k, YB + (y - YB) * k
    ox, oy = T(plx, ply)
    for e in corpo:
        if e not in area:
            e.translate(ox - px0, oy - py0, 0)
    for e in area:                                   # área total, à direita, embaixo da planta
        dir_, base_ = T(plx + pw, yb - 58)
        w, b = largura_romans(e.dxf.text, e.dxf.height, "ROMANS"), caixa(e)
        e.translate(dir_ - w - b[0], base_ - b[1], 0)
    real = (*T(XE, YB), *T(XD, YT))
    folha_papel(doc, real)
    doc.header["$EXTMIN"], doc.header["$EXTMAX"] = (*real[:2], 0), (*real[2:], 0)
    doc.set_modelspace_vport(height=(real[3] - real[1]) * 1.05,
                             center=((real[0] + real[2]) / 2, (real[1] + real[3]) / 2))
    doc.saveas(base + "_prancha.dxf")
    pdf(base + "_prancha.dxf", base + "_prancha.pdf", base + "_prancha.png", real)
    print(f"Legenda: {len(simbolos)} símbolos usados | interruptores de 3 seções: {k3}")
    print(f"Nomes afastados de raminho: {', '.join(movidos) or 'nenhum'}")
    print(f"Carimbo: falta informar {', '.join(faltam) or 'nada'}")
    print(f"Textos em conflito: {len(ruins)}")
    for r in ruins[:40]:
        print("   ", r)
    print(f"Salvo: {base}_prancha.dxf, .pdf (A1) e .png")


if __name__ == "__main__":
    main()
