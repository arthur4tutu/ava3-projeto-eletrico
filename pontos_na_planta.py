"""Etapa 2 da leitura de planta: põe os pontos elétricos em cima da planta do ARQUITETO.

Lê o DXF do arquiteto com o importar_planta.py e grava uma CÓPIA com:
  - luminária (bloco ADCE_LINCT) no centro de cada cômodo, pelo macete das diagonais do
    Arthur (de face interna a face interna; cômodo em L/inclinado: retângulo principal);
  - tomadas (bloco ADCE_TB_2P) espalhadas nas paredes de cada cômodo, na quantidade da
    previsão da NBR 5410, longe das portas (abertura e giro da folha) e fora das divisas
    sem parede;
  - a potência escrita em cada ponto.

O arquivo original do arquiteto NUNCA é alterado: a saída é saida/<nome>_pontos.dxf.
Interruptores e eletrodutos ficam para a etapa 3.

Uso:
    py pontos_na_planta.py planta.dxf
    py pontos_na_planta.py planta.dxf --janela X1 Y1 X2 Y2
"""
import argparse
import math
import os

import ezdxf
from shapely.geometry import LineString, Point

import importar_planta as ip

REF_AVA3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "referencia",
                        "AVA3_RESIDENCIAL_2026_ARTHUR.dxf")
BLOCOS = ["ADCE_LINCT", "ADCE_TB_2P"]
ESC_LUZ_CM = 71.144          # escalas do AVA3 (desenho em cm)
ESC_TOMADA_CM = 81
H_TEXTO_LUZ_CM = 5.4
H_POT_TOMADA_CM = 4.03
LAYER_PONTOS = "PONTOS ELÉTRICOS"
LAYER_TEXTO = "TEXTO ELETRICO"
LAYER_DIAGONAIS = "CONFERENCIA DIAGONAIS"   # não imprime
FOLGA_CANTO_CM = 30          # tomada longe do canto
FOLGA_PORTA_CM = 15          # além da abertura da porta


def faces_principais(g, m=100.0):
    """As 4 paredes principais do cômodo (face interna): de cada lado (esquerda,
    direita, baixo, cima), a parede reta MAIS COMPRIDA. O vão da porta, a fresta da
    janela, a ponta de parede e o canto chanfrado (trechos curtos) não puxam a diagonal:
    num canto chanfrado a diagonal vai até onde as duas paredes se encontrariam."""
    tol = 0.02 * m
    vert, horiz = {}, {}
    cs = list(g.exterior.coords)
    for (x1, y1), (x2, y2) in zip(cs, cs[1:]):
        if abs(x1 - x2) <= tol and abs(y1 - y2) > tol:
            k = round((x1 + x2) / 2 / tol)
            vert[k] = vert.get(k, 0) + abs(y2 - y1)
        elif abs(y1 - y2) <= tol and abs(x1 - x2) > tol:
            k = round((y1 + y2) / 2 / tol)
            horiz[k] = horiz.get(k, 0) + abs(x2 - x1)
    x0, y0, x1, y1 = g.bounds
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2

    def melhor(d, meio, menor):
        lado = {k: v for k, v in d.items() if (k * tol < meio) == menor}
        return max(lado, key=lado.get) * tol if lado else None
    esq, dir_ = melhor(vert, xm, True), melhor(vert, xm, False)
    baixo, cima = melhor(horiz, ym, True), melhor(horiz, ym, False)
    return (esq if esq is not None else x0, baixo if baixo is not None else y0,
            dir_ if dir_ is not None else x1, cima if cima is not None else y1)


def maior_retangulo(g, m=100.0):
    """Maior retângulo (eixos x/y) que cabe inteiro dentro do cômodo."""
    from shapely.prepared import prep
    from shapely.geometry import box as caixa
    tol = 0.02 * m
    dentro = prep(g.buffer(tol, join_style=2))

    def valores(vs):
        out = []
        for v in sorted(vs):
            if not out or v - out[-1] > tol:
                out.append(v)
        return out
    xs = valores(c[0] for c in g.exterior.coords)
    ys = valores(c[1] for c in g.exterior.coords)
    melhor = None
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            for k, c in enumerate(ys):
                for d in ys[k + 1:]:
                    ar = (b - a) * (d - c)
                    if (not melhor or ar > melhor[0]) and dentro.contains(caixa(a, c, b, d)):
                        melhor = (ar, (a, c, b, d))
    return melhor[1] if melhor else g.bounds


def retangulo_principal(g, m=100.0):
    """Cômodo só com paredes retas em x/y (retângulo ou L): o maior retângulo que cabe
    nele (mesma regra do casa.py, aprovada pelo Arthur). Cômodo com parede inclinada ou
    canto chanfrado: as 4 paredes principais (a diagonal vai até onde as paredes se
    encontrariam)."""
    tol = 0.02 * m
    cs = list(g.exterior.coords)
    inclinado = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(cs, cs[1:])
                    if abs(x1 - x2) > tol and abs(y1 - y2) > tol)
    if inclinado > 0.05 * g.length:
        return faces_principais(g, m)
    # nichos (vão de porta, fresta) fora: senão o maior retângulo os ignora mas a
    # simplificação dos degraus de 1 cm atrapalha
    return maior_retangulo(g.simplify(0.01 * m), m)


def encostar_nas_paredes(ret, paredes, m=100.0, comodo=None):
    """Leva cada lado do retângulo para a coordenada EXATA da face da parede no DXF do
    arquiteto (a geometria do cômodo passa por buffers de 1,5 cm e arredondamentos).
    Lado sem parede (frente da garagem): vai até a PONTA exata das paredes laterais.
    Devolve o retângulo e, para cada lado, quanto ele andou (em mm) e a origem."""
    x0, y0, x1, y1 = ret
    busca = 0.06 * m   # até 6 cm: o cômodo passa por buffers de 1,5 cm (canto inclinado anda mais)
    lados = {}

    def segs(vertical):
        for (p, q) in paredes:
            (px, py), (qx, qy) = p, q
            if vertical and abs(px - qx) < 1e-6 * m:
                yield px, min(py, qy), max(py, qy)
            elif not vertical and abs(py - qy) < 1e-6 * m:
                yield py, min(px, qx), max(px, qx)

    def ajusta(valor, vertical, a, b, baixo):
        """baixo=True: lado esquerdo/de baixo (a parede está em valor ou ANTES dele);
        baixo=False: lado direito/de cima (a parede está em valor ou DEPOIS dele)."""
        fora = lambda c: (valor - c) if baixo else (c - valor)
        # 1) a face da parede que corre junto a esse lado, para fora do retângulo
        cand = []
        for c, lo, hi in segs(vertical):
            sob0, sob1 = max(lo, a), min(hi, b)
            if not (-0.10 * m <= fora(c) <= 0.20 * m and sob1 - sob0 > 0.10 * (b - a)):
                continue
            # é a face que OLHA para o cômodo: 2 cm para dentro é cômodo, 2 cm para fora não
            t = (sob0 + sob1) / 2
            dentro_d = 0.02 * m if baixo else -0.02 * m
            pi = Point(c + dentro_d, t) if vertical else Point(t, c + dentro_d)
            po = Point(c - dentro_d, t) if vertical else Point(t, c - dentro_d)
            if comodo is None or (comodo.contains(pi) and not comodo.contains(po)):
                cand.append(c)
        if cand:
            return min(cand, key=lambda c: abs(fora(c))), "parede"
        # 2) lado aberto (frente da garagem): a ponta exata das paredes que chegam nele
        pontas = []
        for (p, q) in paredes:
            for (px, py) in (p, q):
                c, t = (px, py) if vertical else (py, px)
                if abs(c - valor) <= busca and a - busca <= t <= b + busca:
                    pontas.append(c)
        if pontas:
            return min(pontas, key=lambda c: abs(c - valor)), "ponta de parede"
        # 3) divisa sem parede na linha de uma parede (cozinha/jantar pela mureta)
        cand = [c for c, lo, hi in segs(vertical) if abs(c - valor) <= 0.10 * m]
        if cand:
            return min(cand, key=lambda c: abs(c - valor)), "linha da parede"
        return valor, "sem referência"
    nx0, o0 = ajusta(x0, True, y0, y1, True)
    nx1, o1 = ajusta(x1, True, y0, y1, False)
    ny0, o2 = ajusta(y0, False, x0, x1, True)
    ny1, o3 = ajusta(y1, False, x0, x1, False)
    lados = {"esquerda": (abs(nx0 - x0) / m * 1000, o0), "direita": (abs(nx1 - x1) / m * 1000, o1),
             "baixo": (abs(ny0 - y0) / m * 1000, o2), "cima": (abs(ny1 - y1) / m * 1000, o3)}
    return (nx0, ny0, nx1, ny1), lados


def centro_luz(g, m=100.0):
    """Macete do Arthur: cruzamento das diagonais, de canto a canto das 4 paredes
    principais do cômodo (face interna)."""
    x0, y0, x1, y1 = retangulo_principal(g, m)
    return (x0 + x1) / 2, (y0 + y1) / 2


def trechos_livres(g, tinta, portas, m):
    """Pedaços da borda do cômodo onde cabe tomada: encostados em parede, longe dos
    cantos e das portas."""
    borda = g.exterior
    passo = 0.05 * m
    n = max(2, int(borda.length / passo))
    proibido = []
    for p in portas:
        (hx, hy), (qx, qy) = p["dobradica"], p["ponta"]
        r = p["largura"] * m
        proibido.append(Point(hx, hy).buffer(r + FOLGA_PORTA_CM / 100 * m))
        proibido.append(LineString([(hx, hy), (qx, qy)]).buffer(FOLGA_PORTA_CM / 100 * m))
    cantos = [Point(c) for c in borda.coords]
    ok = []
    for i in range(n):
        q = borda.interpolate(i * borda.length / n)
        bom = (q.distance(tinta) <= 0.04 * m
               and all(not z.contains(q) for z in proibido)
               and min(q.distance(c) for c in cantos) >= FOLGA_CANTO_CM / 100 * m)
        ok.append((i * borda.length / n, bom))
    # junta em trechos contínuos [ini, fim] (em comprimento ao longo da borda)
    trechos, ini = [], None
    for s, bom in ok + [(borda.length, False)]:
        if bom and ini is None:
            ini = s
        elif not bom and ini is not None:
            trechos.append((ini, s))
            ini = None
    return trechos


def espalhar(g, trechos, qt):
    """qt pontos espalhados por igual no comprimento livre da borda."""
    total = sum(b - a for a, b in trechos)
    if total <= 0 or qt <= 0:
        return []
    pos = []
    for k in range(qt):
        alvo = total * (k + 0.5) / qt
        for a, b in trechos:
            if alvo <= b - a:
                pos.append(a + alvo)
                break
            alvo -= b - a
    return pos


def ponto_e_direcao(g, s, m):
    borda = g.exterior
    q = borda.interpolate(s)
    q2 = borda.interpolate(min(s + 0.02 * m, borda.length))
    q1 = borda.interpolate(max(s - 0.02 * m, 0))
    dx, dy = q2.x - q1.x, q2.y - q1.y
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    if not g.contains(Point(q.x + nx * 0.05 * m, q.y + ny * 0.05 * m)):
        nx, ny = -nx, -ny
    return (q.x, q.y), (nx, ny)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf")
    ap.add_argument("--janela", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--layer-paredes", action="append")
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--duas-luzes", nargs="*", default=[], metavar="CÔMODO",
                    help="cômodos com 2 luminárias (ex.: SALA COZINHA)")
    a = ap.parse_args()
    duas = {ip.sem_acento(n) for n in a.duas_luzes}

    resultado, extra = ip.montar(a.dxf, a.janela, a.layer_paredes)
    doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin = extra[:9]
    tinta = extra[10]
    esc = m / 100.0      # desenho em cm -> 1; em m -> 0,01; em mm -> 10

    # blocos ADCE originais do Arthur
    falta = [b for b in BLOCOS if b not in doc.blocks]
    if falta:
        from ezdxf.addons import Importer
        imp = Importer(ezdxf.readfile(REF_AVA3), doc)
        imp.import_blocks(falta)
        imp.finalize()
    for nome, cor in ((LAYER_PONTOS, 140), (LAYER_TEXTO, 152), (LAYER_DIAGONAIS, 30)):
        if nome not in doc.layers:
            doc.layers.add(nome, color=cor)
    doc.layers.get(LAYER_DIAGONAIS).dxf.plot = 0
    ms = doc.modelspace()

    conferencia = []
    print(f"{'CÔMODO':<22} LUZ      TOMADAS")
    n_luz = n_tom = 0
    figura = []
    for c in comodos:
        g = c.get("geo_final")
        if g is None:
            continue
        pv = ip.previsao(c["nome_final"], g.area / m ** 2, g.length / m)
        if pv["tipo"] == "externo":
            print(f"{c['nome_final']:<22} -        (área externa: definir com o projetista)")
            continue
        # luminária(s): macete do Arthur. Cômodo marcado com --duas-luzes: divide ao meio
        # no lado maior e faz o X em cada metade (CLAUDE.md)
        ret, lados = encostar_nas_paredes(retangulo_principal(g, m), paredes, m, g)
        rets = [ret]
        if ip.sem_acento(c["nome_final"] or "") in duas:
            x0, y0, x1, y1 = ret
            if x1 - x0 >= y1 - y0:
                xm = (x0 + x1) / 2
                rets = [(x0, y0, xm, y1), (xm, y0, x1, y1)]
            else:
                ym = (y0 + y1) / 2
                rets = [(x0, y0, x1, ym), (x0, ym, x1, y1)]
        for rr in rets:
            cx, cy = (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2
            conferencia.append((c["nome_final"], rr, lados, (cx, cy)))
            # as 2 diagonais ficam no DXF numa layer que não imprime, para conferir no AutoCAD
            for (p1, p2) in (((rr[0], rr[1]), (rr[2], rr[3])), ((rr[0], rr[3]), (rr[2], rr[1]))):
                ms.add_line(p1, p2, dxfattribs={"layer": LAYER_DIAGONAIS})
            ms.add_blockref("ADCE_LINCT", (cx, cy), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_LUZ_CM * esc, "yscale": ESC_LUZ_CM * esc,
                "zscale": ESC_LUZ_CM * esc})
            r = 0.25 * ESC_LUZ_CM * esc
            pot = pv["iluminacao_W"] // len(rets)
            ms.add_text(f"{pot}W", height=H_TEXTO_LUZ_CM * esc, dxfattribs={
                "layer": LAYER_TEXTO}).set_placement((cx, cy - r / 2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
            n_luz += 1
            figura.append(("L", cx, cy, f"{pot}W"))
        # tomadas
        trechos = trechos_livres(g, tinta, portas, m)
        if c["nome_final"] and any(k in ip.sem_acento(c["nome_final"]) for k in ("BANH", "WC", "LAVABO")):
            # banheiro: 1 TUG no meio da maior parede livre (junto ao lavatório: conferir)
            maior = max(trechos, key=lambda t: t[1] - t[0]) if trechos else None
            posicoes = [(maior[0] + maior[1]) / 2] if maior else []
        else:
            posicoes = espalhar(g, trechos, len(pv["tugs"]))
        for s, w in zip(posicoes, pv["tugs"]):
            (px, py), (nx, ny) = ponto_e_direcao(g, s, m)
            ang = math.degrees(math.atan2(ny, nx))
            ms.add_blockref("ADCE_TB_2P", (px, py), dxfattribs={
                "layer": LAYER_PONTOS, "xscale": ESC_TOMADA_CM * esc,
                "yscale": ESC_TOMADA_CM * esc, "zscale": ESC_TOMADA_CM * esc, "rotation": ang})
            ponta = 0.278 * ESC_TOMADA_CM * esc
            tx, ty = px + nx * (ponta + 6 * esc), py + ny * (ponta + 6 * esc)
            ms.add_text(f"{w}w", height=H_POT_TOMADA_CM * esc, dxfattribs={
                "layer": LAYER_TEXTO}).set_placement((tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
            n_tom += 1
            figura.append(("T", px, py, nx, ny, f"{w}w"))
        falt = len(pv["tugs"]) - len(posicoes)
        aviso = f"  ! {falt} sem lugar livre" if falt > 0 else ""
        print(f"{c['nome_final']:<22} {pv['iluminacao_W']:>4}W   {len(posicoes)} x "
              f"{'/'.join(str(w) for w in pv['tugs'][:len(posicoes)])}{aviso}")

    # conferência: cada canto do X tem de cair na face exata da parede (ou na ponta dela)
    print("\nConferência das diagonais (cada lado do X na face da parede do DXF):")
    ruim = 0
    for nome, ret, lados, (cx, cy) in conferencia:
        x0, y0, x1, y1 = ret
        # o cruzamento das diagonais tem de ser o ponto de inserção da luminária
        d1 = LineString([(x0, y0), (x1, y1)])
        d2 = LineString([(x0, y1), (x1, y0)])
        cruz = d1.intersection(d2)
        erro_cruz = math.hypot(cruz.x - cx, cruz.y - cy) / m * 1000
        txt = ", ".join(f"{k}: {o}" for k, (_, o) in lados.items())
        falha = any(o == "sem referência" for _, o in lados.values()) or erro_cruz > 0.5
        ruim += falha
        print(f"  {'!' if falha else 'ok'} {nome:<20} cruzamento x luz: {erro_cruz:.1f} mm | {txt}")
    print(f"  {'tudo certo' if not ruim else str(ruim) + ' cômodo(s) para conferir'}")

    os.makedirs(a.saida, exist_ok=True)
    base = os.path.join(a.saida, os.path.splitext(os.path.basename(a.dxf))[0] + "_pontos")
    doc.saveas(base + ".dxf")
    _png(resultado, extra, figura, base + ".png")
    print(f"\n{n_luz} luminárias e {n_tom} tomadas. Original sem alteração.")
    print(f"Salvo: {base}.dxf e {base}.png")


def _png(resultado, extra, figura, destino):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    doc, paredes, janelas, portas, livres, comodos, m, xmin, ymin = extra[:9]
    fig, ax = plt.subplots(figsize=(12, 12))
    X = lambda x: (x - xmin) / m
    Y = lambda y: (y - ymin) / m
    for p, q in paredes:
        ax.plot([X(p[0]), X(q[0])], [Y(p[1]), Y(q[1])], "k", lw=0.7)
    for p, q in janelas:
        ax.plot([X(p[0]), X(q[0])], [Y(p[1]), Y(q[1])], "b", lw=0.7)
    for c in resultado["comodos"]:
        ax.text(*c["rotulo"], c["nome"], ha="center", va="center", fontsize=7, color="0.4")
    for f in figura:
        if f[0] == "L":
            _, x, y, t = f
            ax.add_patch(plt.Circle((X(x), Y(y)), 0.178, fill=False, color="c", lw=1.2))
            ax.plot([X(x) - 0.178, X(x) + 0.178], [Y(y)] * 2, "c", lw=0.8)
            ax.text(X(x), Y(y) - 0.09, t, ha="center", va="center", fontsize=5, color="c")
        else:
            _, x, y, nx, ny, t = f
            L = 0.225
            px, py = X(x), Y(y)
            tri = [(px + nx * 0.07 - ny * 0.085, py + ny * 0.07 + nx * 0.085),
                   (px + nx * 0.07 + ny * 0.085, py + ny * 0.07 - nx * 0.085),
                   (px + nx * L, py + ny * L)]
            ax.add_patch(plt.Polygon(tri, fill=False, color="m", lw=1.2))
            ax.text(px + nx * (L + 0.15), py + ny * (L + 0.15), t, ha="center", va="center",
                    fontsize=5, color="m")
    ax.set_aspect("equal")
    ax.set_title(f"{resultado['origem_dxf']} — luminárias (ciano) e tomadas (magenta)")
    ax.grid(alpha=0.3)
    fig.savefig(destino, dpi=120, bbox_inches="tight")


if __name__ == "__main__":
    main()
