"""Confere, com a geometria REAL do desenho, a regra do tronco azul:
toca SOMENTE nas bolas (luminárias) — não cruza nem encosta em linhas amarelas,
risquinhos, textos ou outros pontos. Também conta as bocas de cada bola (máx. 8).

O raio da bola é lido do bloco ADCE_LINCT (na versão Windows estava fixo no código).
"""
import math

from casa_layout import caixa_texto
from conectar_eletrodutos import (curva_real, fit_points, geom_bloco, info_bloco, inter_pecas,
                                  inter_poli, pecas_bloco, ret_pts)


def main(doc):
    ms = doc.modelspace()
    azuis, outros, lamp = [], [], []
    for e in ms:
        t, lay = e.dxftype(), e.dxf.layer
        if lay == "ELETRODUTOS" and t == "SPLINE" and e.dxf.get("color", 256) == 143:
            azuis.append(e)
        elif lay == "ELETRODUTOS" and t in ("SPLINE", "LINE", "LWPOLYLINE"):
            outros.append(e)
        elif lay == "TEXTO ELETRICO" and t == "TEXT":
            outros.append(e)
        elif t == "INSERT" and lay in ("PONTOS ELÉTRICOS", "QUADROS_E_CAIXAS"):
            outros.append(e)
            if e.dxf.name == "ADCE_LINCT":
                lamp.append(e)

    def geom(o):
        t = o.dxftype()
        if t == "SPLINE":
            return ("poli", curva_real(o))
        if t == "LINE":
            return ("poli", [(o.dxf.start[0], o.dxf.start[1]), (o.dxf.end[0], o.dxf.end[1])])
        if t == "LWPOLYLINE":
            return ("poli", [(p[0], p[1]) for p in o.get_points("xy")])
        if t == "TEXT":
            return ("poli", ret_pts(caixa_texto(o)))
        return ("bloco", pecas_bloco(doc, o))
    geoms = [(o, geom(o)) for o in outros]

    problemas = []
    for a in azuis:
        real = curva_real(a)
        fp = fit_points(a)
        ini, fim = fp[0], fp[-1]
        for o, (tipo, g) in geoms:
            it = inter_pecas(real, g) if tipo == "bloco" else inter_poli(real, g)
            for q in it:
                if o.dxftype() == "INSERT":
                    # nas bolas das pontas do próprio trecho é permitido (é onde ele chega)
                    if o.dxf.name.upper() in ("ADCE_LINCT", "ADCE_QDG-E") and \
                            min(math.dist(q, ini), math.dist(q, fim)) < 30:
                        continue
                if o.dxftype() == "LINE":
                    # traço de ligação do PRÓPRIO grupo deste trecho nasce sobre ele
                    if min(math.dist(q, g[0]), math.dist(q, g[1])) < 0.05:
                        continue
                problemas.append((o.dxftype(), o.dxf.text if o.dxftype() == "TEXT" else "",
                                  round(q[0], 1), round(q[1], 1)))
    # bocas por bola: pontas de eletroduto que chegam no círculo
    pontas = []
    for e in ms.query("SPLINE"):
        if e.dxf.layer == "ELETRODUTOS":
            fp = fit_points(e)
            pontas += [fp[0], fp[-1]]
    (_, r_bloco) = max(geom_bloco(doc, "ADCE_LINCT")[0], key=lambda c: c[1])
    # cada ponta na bola tem de estar numa das 8 bocas da caixa (0°, 45°, ..., 315°: cruz + X),
    # uma boca por eletroduto, e o eletroduto sai RADIAL (reto para fora da boca)
    extremos = []
    for e in ms.query("SPLINE"):
        if e.dxf.layer == "ELETRODUTOS":
            fp = fit_points(e)
            t0, t1 = e.dxf.start_tangent, e.dxf.end_tangent
            extremos += [(fp[0], (t0[0], t0[1])), (fp[-1], (-t1[0], -t1[1]))]
    bocas, fora_da_boca, repetidas, tortas = [], [], 0, 0
    for L in lamp:
        b = info_bloco(doc, L)
        r = r_bloco * abs(b["sx"])
        aqui = [(p, d) for p, d in extremos if abs(math.dist(p, b["ins"]) - r) < 0.05]
        bocas.append(len(aqui))
        usadas = []
        for p, d in aqui:
            ang = math.degrees(math.atan2(p[1] - b["ins"][1], p[0] - b["ins"][0])) % 360
            k = round(ang / 45) % 8
            if abs(((ang - 45 * k) + 180) % 360 - 180) > 0.05:
                fora_da_boca.append((round(p[0], 1), round(p[1], 1), round(ang, 1)))
            usadas.append(k)
            # direção de saída x radial da boca
            rad = math.radians(45 * k)
            if abs(math.degrees(math.atan2(d[1], d[0]) - rad + math.pi) % 360 - 180) > 1.0:
                tortas += 1
        repetidas += len(usadas) - len(set(usadas))
    print(f"  troncos azuis: {len(azuis)}  |  cruzamentos/encostos com amarelo, risquinho, texto "
          f"ou outro ponto: {len(problemas)}")
    for p in problemas[:20]:
        print("   ", p)
    print(f"  bocas por bola: {sorted(bocas, reverse=True)}  (máximo {max(bocas)})  |  "
          f"pontas fora das 8 bocas (cruz + X): {len(fora_da_boca)}  |  boca com 2 eletrodutos: "
          f"{repetidas}  |  saída não radial: {tortas}" + (f"  {fora_da_boca[:6]}" if fora_da_boca else ""))
    falha_boca = len(fora_da_boca) + repetidas + tortas
    return len(problemas) + falha_boca, max(bocas)
