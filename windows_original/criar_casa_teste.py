"""Etapas 2 e 3 — cria C:\\CAD\\casa_teste.dwg com o padrão do AVA3 e desenha a planta.

- Nunca abre/altera o AVA3 aberto no AutoCAD: lê uma CÓPIA do arquivo via ObjectDBX.
- Copia do AVA3: todas as layers, a moldura da prancha, a legenda (com os blocos
  ADCE de tomadas, interruptores, luminária, quadro...) e o carimbo.
- Desenha paredes (15 cm), portas, nome e área de cada cômodo e cotas gerais.
"""
import os
import sys

import win32com.client as w

from casa_layout import (AVA3_COPIA, BASE, COMODOS, OFFSET_AVA3, OUT, PAREDE, PAREDES_H,
                         PAREDES_V, PORTAS, Draw, P, R, area, br, cm, find_doc, objs,
                         perimetro)

# regiões da prancha 01/04 do AVA3 (coordenadas originais)
FRAME_BOX = (100250, -8070, 102840, -6276)
LEG_BOX = (102330, -6910, 102772, -6335)
CAR_BOX = (102258, -8040, 102808, -7210)

TROCAS_CARIMBO = {
    "DETALHE MALHA DE TERRA-NOTAS GERAIS": "CASA TESTE - PLANTA, QUADRO DE CARGAS E UNIFILAR",
    "01/04": "01/01",
    "CONDOMÍNIO RESIDENCIAL-TURMA N2 ": "CASA TESTE 8,00 x 10,00 m",
}


def inside(bb, box):
    (x1, y1, _), (x2, y2, _) = bb
    return box[0] <= x1 and box[1] <= y1 and x2 <= box[2] and y2 <= box[3]


def copiar_padrao_ava3(acad, nd):
    dbx = acad.GetInterfaceObject("ObjectDBX.AxDbDocument.26")
    dbx.Open(AVA3_COPIA)

    # ---- layers (nome, cor, tipo de linha, espessura)
    n_lay = 0
    for i in range(dbx.Layers.Count):
        L = dbx.Layers.Item(i)
        lt = L.Linetype
        if lt.upper() not in ("CONTINUOUS", "BYLAYER", "BYBLOCK"):
            try:
                nd.Linetypes.Item(lt)
            except Exception:
                try:
                    R(nd.Linetypes.Load, lt, "acadiso.lin")
                except Exception:
                    lt = "Continuous"
        new = R(nd.Layers.Add, L.Name)
        R(setattr, new, "Color", L.Color)
        try:
            R(setattr, new, "Linetype", lt)
        except Exception:
            pass
        R(setattr, new, "Lineweight", L.Lineweight)
        n_lay += 1

    # ---- estilos de texto (80X50 dos cômodos, T80/T2 do quadro, ROMANS...)
    for i in range(dbx.TextStyles.Count):
        s = dbx.TextStyles.Item(i)
        try:
            nd.TextStyles.Item(s.Name)
            continue
        except Exception:
            pass
        try:
            ns = R(nd.TextStyles.Add, s.Name)
        except Exception:
            print(f"  ! estilo '{s.Name}' ignorado (nome inválido)")
            continue
        face = None
        if s.fontFile and not s.fontFile.lower().endswith(".ttf"):
            try:
                R(setattr, ns, "fontFile", s.fontFile)
            except Exception:
                print(f"  ! fonte '{s.fontFile}' não encontrada nesta máquina; usando romans.shx")
                R(setattr, ns, "fontFile", "romans.shx")
        else:  # TrueType: copia pela família da fonte
            face, bold, ital, cs, pf = s.GetFont()
            try:
                R(ns.SetFont, face, bold, ital, cs, pf)
            except Exception:
                print(f"  ! fonte '{face}' não disponível; usando romans.shx")
                R(setattr, ns, "fontFile", "romans.shx")
        if s.BigFontFile:
            R(setattr, ns, "BigFontFile", s.BigFontFile)
        R(setattr, ns, "Width", s.Width)
        R(setattr, ns, "ObliqueAngle", s.ObliqueAngle)
        print(f"  estilo de texto: {s.Name} ({s.fontFile or face}, largura {s.Width:.2f})")

    # ---- moldura, legenda e carimbo
    sel = {"moldura": [], "legenda": [], "carimbo": []}
    ms = dbx.ModelSpace
    for i in range(ms.Count):
        e = ms.Item(i)
        try:
            bb = e.GetBoundingBox()
        except Exception:
            continue
        if e.Layer == "0" and e.ObjectName == "AcDbLine" and e.Length > 1000 and inside(bb, FRAME_BOX):
            sel["moldura"].append(e)
        elif inside(bb, LEG_BOX):
            sel["legenda"].append(e)
        elif inside(bb, CAR_BOX):
            sel["carimbo"].append(e)

    copiados = []
    for k, lst in sel.items():
        res = R(dbx.CopyObjects, objs(lst), nd.ModelSpace)
        if isinstance(res, tuple) and res and isinstance(res[0], tuple):
            res = res[0]  # (objetos copiados, pares de ID)
        copiados += [w.Dispatch(o) for o in res]
        print(f"  copiado do AVA3: {k:<8} {len(lst)} entidades")
    dx, dy = OFFSET_AVA3
    for o in copiados:
        R(o.Move, P(0, 0), P(dx, dy))
    dbx = None  # fecha a cópia
    print(f"  layers criadas: {n_lay}")

    # ---- ajusta os textos do carimbo para este desenho
    for i in range(nd.ModelSpace.Count):
        e = nd.ModelSpace.Item(i)
        if e.ObjectName in ("AcDbText", "AcDbMText") and e.TextString in TROCAS_CARIMBO:
            novo = TROCAS_CARIMBO[e.TextString]
            print(f"  carimbo: '{e.TextString.strip()}' -> '{novo}'")
            R(setattr, e, "TextString", novo)


def desenhar_paredes(d, nd):
    h = PAREDE / 2
    regs = []
    for y, x1, x2 in PAREDES_H:
        (a, b), (c, e) = cm(x1, y), cm(x2, y)
        regs.append([(a - h, b - h), (c + h, b - h), (c + h, b + h), (a - h, b + h)])
    for x, y1, y2 in PAREDES_V:
        (a, b), (c, e) = cm(x, y1), cm(x, y2)
        regs.append([(a - h, b - h), (a + h, b - h), (a + h, e + h), (a - h, e + h)])
    vaos = []
    for ori, k, c, larg, _ in PORTAS:
        if ori == "H":
            (a, b), (e, _) = cm(c - larg / 2, k), cm(c + larg / 2, k)
            vaos.append([(a, b - h - 1), (e, b - h - 1), (e, b + h + 1), (a, b + h + 1)])
        else:
            (a, b), (_, e) = cm(k, c - larg / 2), cm(k, c + larg / 2)
            vaos.append([(a - h - 1, b), (a + h + 1, b), (a + h + 1, e), (a - h - 1, e)])

    def region(pts):
        pl = d.pline(pts, "PAREDES", closed=True)
        r = list(R(nd.ModelSpace.AddRegion, objs([pl])))[0]
        R(pl.Delete)
        return r

    base = region(regs[0])
    for pts in regs[1:]:
        R(base.Boolean, 0, region(pts))          # 0 = união
    for pts in vaos:
        R(base.Boolean, 2, region(pts))          # 2 = subtração (vão da porta)
    # região com vários contornos explode em sub-regiões; explode até virar linha
    pend, n = [base], 0
    while pend:
        r = pend.pop()
        for p in map(w.Dispatch, R(r.Explode)):
            if p.ObjectName == "AcDbRegion":
                pend.append(p)
            else:
                R(setattr, p, "Layer", "PAREDES")
                n += 1
        R(r.Delete)
    print(f"  paredes: {n} linhas (espessura {PAREDE:.0f} cm), {len(vaos)} vãos")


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
    print(f"  total {br(total)} m² (casa 8,00 x 10,00 = 80,00 m²)")


def cotas_e_titulo(d, nd):
    x0, y0 = cm(0, 0)
    x1, y1 = cm(8, 10)
    h = PAREDE / 2
    for p1, p2, pt in (((x0 - h, y0 - h), (x1 + h, y0 - h), (x0, y0 - 70)),
                       ((x1 + h, y0 - h), (x1 + h, y1 + h), (x1 + 70, y0))):
        dim = R(nd.ModelSpace.AddDimAligned, P(*p1), P(*p2), P(*pt))
        for prop, val in (("TextHeight", 12.0), ("ArrowheadSize", 8.0), ("ExtensionLineExtend", 5.0),
                          ("ExtensionLineOffset", 5.0), ("TextGap", 3.0)):
            R(setattr, dim, prop, val)
        R(setattr, dim, "Layer", "COTAS")
    xm = (x0 + x1) / 2
    d.text("PLANTA BAIXA - PONTOS ELÉTRICOS", (xm, y0 - 150), 18, "TEXTO")
    d.text("CASA TESTE 8,00 x 10,00 m  -  COTAS EM cm", (xm, y0 - 178), 10, "TEXTO")


def main():
    acad = w.GetActiveObject("AutoCAD.Application")
    if "--refazer" in sys.argv:
        # fecha (sem salvar) e apaga SOMENTE o casa_teste.dwg
        d = find_doc(acad, OUT)
        if d is not None:
            R(d.Close, False)
        if os.path.exists(OUT):
            os.remove(OUT)
    if os.path.exists(OUT):
        sys.exit(f"{OUT} já existe — não vou sobrescrever (use --refazer).")

    print("Etapa 2 - novo desenho")
    nd = R(acad.Documents.Add)
    R(nd.SaveAs, OUT)
    nd = find_doc(acad, OUT)
    R(nd.SetVariable, "INSUNITS", 5)  # centímetros
    copiar_padrao_ava3(acad, nd)

    print("Etapa 3 - planta baixa")
    d = Draw(nd)
    desenhar_paredes(d, nd)
    desenhar_portas(d)
    rotular_comodos(d)
    cotas_e_titulo(d, nd)

    R(acad.ZoomExtents)
    R(nd.Save)
    print("Salvo:", nd.FullName)


if __name__ == "__main__":
    main()
