"""Lê a casa (planta + projeto elétrico) de um arquivo JSON.

Qual arquivo é usado, nesta ordem:
  1. o primeiro argumento terminado em .json na linha de comando
     (ex.: python3 projeto_eletrico.py casas/minha_casa.json)
  2. a variável de ambiente AVA3_CASA
  3. casas/casa_teste.json (a casa de teste do AVA3)

O formato do arquivo está explicado no README (seção "Formato do arquivo da casa").
Coordenadas em METROS, com a origem no canto inferior esquerdo da casa (eixo das paredes).
"""
import json
import os
import sys

PASTA = os.path.dirname(os.path.abspath(__file__))
PADRAO = os.path.join(PASTA, "casas", "casa_teste.json")

PAREDES_VALIDAS = ("L", "R", "B", "T")   # esquerda, direita, baixo, topo (face interna)
TIPOS_TOMADA = ("TB", "TM", "TA")
TIPOS_INTERRUPTOR = ("S", "S1", "S2")
BOCAS_QD = 5   # entradas de eletroduto do QD (conectar_eletrodutos.portas): 1 tronco por cadeia
# fases aceitas em cada tipo de ligação (campo "ligacao" do JSON; padrão bifásica)
FASES_VALIDAS = {"bifasica": ("A", "B", "AB"),
                 "trifasica": ("A", "B", "C", "AB", "BC", "CA")}


def _caminho():
    for a in sys.argv[1:]:
        if a.lower().endswith(".json"):
            return os.path.abspath(a)
    return os.path.abspath(os.environ.get("AVA3_CASA") or PADRAO)


def _erro(msg):
    sys.exit(f"Erro no arquivo da casa ({ARQUIVO}): {msg}")


ARQUIVO = _caminho()
if not os.path.isfile(ARQUIVO):
    sys.exit(f"Arquivo da casa não encontrado: {ARQUIVO}")
try:
    with open(ARQUIVO, encoding="utf-8") as _f:
        DADOS = json.load(_f)
except json.JSONDecodeError as e:
    sys.exit(f"Arquivo da casa com JSON inválido ({ARQUIVO}), linha {e.lineno}: {e.msg}")

for _chave in ("nome", "comodos", "paredes_horizontais", "paredes_verticais", "portas",
               "circuitos", "tomadas", "luzes", "interruptores", "quadro", "cadeias_tronco"):
    if _chave not in DADOS:
        _erro(f'falta a chave "{_chave}"')

# nome curto do arquivo (casa_teste.json -> casa_teste): usado nos arquivos de saída
SLUG = os.path.splitext(os.path.basename(ARQUIVO))[0]
NOME = DADOS["nome"]
ESCALA_PLANTA = DADOS.get("escala_planta")
CARIMBO = DADOS.get("carimbo", {})
# "bifasica" (2F+N+T, padrão) ou "trifasica" (3F+N+T)
LIGACAO = DADOS.get("ligacao", "bifasica")
TRIFASICA = LIGACAO == "trifasica"
FASES = ("A", "B", "C") if TRIFASICA else ("A", "B")

# ---------------------------------------------------------------- planta
COMODOS = [(c["nome"], [tuple(p) for p in c["poligono"]], tuple(c["rotulo"]))
           for c in DADOS["comodos"]]
HUBS = {c["nome"]: tuple(c["luz_central"]) for c in DADOS["comodos"]}
PAREDES_H = [tuple(p) for p in DADOS["paredes_horizontais"]]
PAREDES_V = [tuple(p) for p in DADOS["paredes_verticais"]]
PORTAS = [(p["parede"], p["coord"], p["centro"], p["largura"], p["lado"])
          for p in DADOS["portas"]]

# tamanho externo da casa (m), pelos eixos das paredes
LARGURA = max(max(x1, x2) for _, x1, x2 in PAREDES_H)
ALTURA = max(max(y1, y2) for _, y1, y2 in PAREDES_V)

# ---------------------------------------------------------------- circuitos
CIRCUITOS = [(c["n"], c["tipo"], c["ambiente"], c["potencia"], c["tensao"], c["fase"],
              c["secao_min"]) for c in DADOS["circuitos"]]
CURVA = {c["n"]: c["curva"] for c in DADOS["circuitos"]}
FCA_CIRC = {c["n"]: c["fca"] for c in DADOS["circuitos"] if "fca" in c}
# fio e disjuntor definidos pelo projetista (I_C calculado normalmente)
FIXOS = {c["n"]: dict(secao=c["secao"], disj=c["disjuntor"])
         for c in DADOS["circuitos"] if "secao" in c and "disjuntor" in c}

# ---------------------------------------------------------------- pontos
TOMADAS = [(t["tipo"], t["parede"], t["coord"], t["pos"], t["circuito"], t["rotulo"])
           for t in DADOS["tomadas"]]
LUZES = [(l["x"], l["y"], l["potencia"], l["circuito"], l["comando"]) for l in DADOS["luzes"]]
INTERRUPTORES = [(i["parede"], i["coord"], i["pos"], i["comando"], i["circuito"], i["tipo"])
                 for i in DADOS["interruptores"]]
QUADRO = (DADOS["quadro"]["parede"], DADOS["quadro"]["coord"], DADOS["quadro"]["pos"])
CADEIAS = [tuple(c) for c in DADOS["cadeias_tronco"]]


# ---------------------------------------------------------------- conferência do arquivo
def _conferir():
    nomes = [n for n, _, _ in COMODOS]
    if len(set(nomes)) != len(nomes):
        _erro("há dois cômodos com o mesmo nome")
    ns = [c[0] for c in CIRCUITOS]
    if len(set(ns)) != len(ns):
        _erro("há dois circuitos com o mesmo número")
    if LIGACAO not in FASES_VALIDAS:
        _erro(f'ligacao deve ser uma de {tuple(FASES_VALIDAS)}')
    validas = FASES_VALIDAS[LIGACAO]
    for c in DADOS["circuitos"]:
        if c["fase"] not in validas:
            _erro(f'circuito {c["n"]}: na ligação {LIGACAO} a fase deve ser uma de {validas}')
        if (len(c["fase"]) == 2) != (c["tensao"] == 220):
            _erro(f'circuito {c["n"]}: circuito de 220 V usa duas fases (ex.: "AB"); '
                  f'de 127 V, uma fase')
        if c["curva"] not in ("B", "C", "D"):
            _erro(f'circuito {c["n"]}: curva do disjuntor deve ser "B", "C" ou "D"')
    for t in DADOS["tomadas"]:
        if t["tipo"] not in TIPOS_TOMADA:
            _erro(f'tomada {t}: tipo deve ser um de {TIPOS_TOMADA}')
        if t["parede"] not in PAREDES_VALIDAS:
            _erro(f'tomada {t}: parede deve ser uma de {PAREDES_VALIDAS}')
        if t["circuito"] not in ns:
            _erro(f'tomada {t}: circuito {t["circuito"]} não existe')
    for l in DADOS["luzes"]:
        if l["circuito"] not in ns:
            _erro(f'luz {l}: circuito {l["circuito"]} não existe')
    comandos = {l["comando"] for l in DADOS["luzes"]}
    for i in DADOS["interruptores"]:
        if i["tipo"] not in TIPOS_INTERRUPTOR:
            _erro(f'interruptor {i}: tipo deve ser um de {TIPOS_INTERRUPTOR}')
        if i["parede"] not in PAREDES_VALIDAS:
            _erro(f'interruptor {i}: parede deve ser uma de {PAREDES_VALIDAS}')
        if i["comando"] not in comandos:
            _erro(f'interruptor {i}: nenhuma luz usa o comando "{i["comando"]}"')
    if QUADRO[0] not in PAREDES_VALIDAS:
        _erro(f"quadro: parede deve ser uma de {PAREDES_VALIDAS}")
    for cadeia in CADEIAS:
        for n in cadeia:
            if n not in nomes:
                _erro(f'cadeias_tronco: o cômodo "{n}" não existe')
    if len(CADEIAS) > BOCAS_QD:
        _erro(f"cadeias_tronco: {len(CADEIAS)} cadeias, mas o QD tem só {BOCAS_QD} bocas "
              f"(3 na face e 1 em cada ponta); junte cadeias para sair no máximo {BOCAS_QD} troncos")
    nas_cadeias = [n for cadeia in CADEIAS for n in cadeia]
    faltam = [n for n in nomes if n not in nas_cadeias]
    if faltam:
        _erro(f"cadeias_tronco: os cômodos {faltam} não estão em nenhuma cadeia")


_conferir()


# ---------------------------------------------------------------- luz no centro do cômodo
# Macete do Arthur: cruzar as diagonais do cômodo (de face interna a face interna da
# parede) e pôr a luz no cruzamento. Cômodo em L: o retângulo principal. Cômodo com 2 luzes:
# dividir ao meio no lado maior e centralizar cada luz na sua metade.
# Uma luz com "fixa": true no JSON fica onde está.
MEIA_PAREDE_M = 0.075   # metade da parede de 15 cm (casa_layout.PAREDE)


def _face(lado, valor, a, b, horizontal):
    """Posição da face interna do lado do cômodo: recua meia parede se houver parede ali."""
    paredes = PAREDES_H if horizontal else PAREDES_V
    for c, p1, p2 in paredes:
        if abs(c - valor) < 1e-6 and min(p1, p2) < b - 1e-6 and max(p1, p2) > a + 1e-6:
            return valor + lado * MEIA_PAREDE_M
    # lado aberto (sem parede, ex.: frente da garagem): a diagonal vai até a PONTA das
    # paredes laterais, que no desenho passam meia parede além do eixo
    return valor - lado * MEIA_PAREDE_M


def _retangulo_principal(pol):
    xs, ys = sorted({p[0] for p in pol}), sorted({p[1] for p in pol})
    if len(pol) == 4 and len(xs) == 2 and len(ys) == 2:
        return xs[0], ys[0], xs[1], ys[1]

    def dentro(x, y):   # ponto dentro do polígono (raio horizontal)
        n, ok = len(pol), False
        for i in range(n):
            (x1, y1), (x2, y2) = pol[i], pol[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                ok = not ok
        return ok
    melhor = None
    for i, x0 in enumerate(xs):
        for x1 in xs[i + 1:]:
            for j, y0 in enumerate(ys):
                for y1 in ys[j + 1:]:
                    cel = all(dentro((xs[k] + xs[k + 1]) / 2, (ys[m] + ys[m + 1]) / 2)
                              for k in range(xs.index(x0), xs.index(x1))
                              for m in range(ys.index(y0), ys.index(y1)))
                    if cel and (melhor is None or (x1 - x0) * (y1 - y0) > melhor[0]):
                        melhor = ((x1 - x0) * (y1 - y0), (x0, y0, x1, y1))
    return melhor[1]


def _centralizar_luzes():
    global LUZES
    pos = {}
    for c in DADOS["comodos"]:
        pol = [tuple(p) for p in c["poligono"]]
        x0, y0, x1, y1 = _retangulo_principal(pol)
        luzes = [l for l in DADOS["luzes"] if not l.get("fixa")
                 and x0 - 1e-6 <= l["x"] <= x1 + 1e-6 and y0 - 1e-6 <= l["y"] <= y1 + 1e-6]
        bx0, by0 = min(p[0] for p in pol), min(p[1] for p in pol)
        bx1, by1 = max(p[0] for p in pol), max(p[1] for p in pol)
        no_comodo = [l for l in DADOS["luzes"]
                     if bx0 - 1e-6 <= l["x"] <= bx1 + 1e-6 and by0 - 1e-6 <= l["y"] <= by1 + 1e-6]
        if not luzes or len(luzes) > 2 or (len(pol) != 4 and len(no_comodo) > 1):
            continue   # cômodo irregular com mais de uma luz: fica como o projetista pôs
        fx0 = _face(+1, x0, y0, y1, False)
        fx1 = _face(-1, x1, y0, y1, False)
        fy0 = _face(+1, y0, x0, x1, True)
        fy1 = _face(-1, y1, x0, x1, True)
        if len(luzes) == 1:
            alvos = [((fx0 + fx1) / 2, (fy0 + fy1) / 2)]
        elif fx1 - fx0 >= fy1 - fy0:     # divide no lado maior
            xm = (x0 + x1) / 2
            alvos = [((fx0 + xm) / 2, (fy0 + fy1) / 2), ((xm + fx1) / 2, (fy0 + fy1) / 2)]
            luzes.sort(key=lambda l: l["x"])
        else:
            ym = (y0 + y1) / 2
            alvos = [((fx0 + fx1) / 2, (fy0 + ym) / 2), ((fx0 + fx1) / 2, (ym + fy1) / 2)]
            luzes.sort(key=lambda l: l["y"])
        for l, (ax, ay) in zip(luzes, alvos):
            antigo = (l["x"], l["y"])
            pos[antigo] = (round(ax, 4), round(ay, 4))
    for l in DADOS["luzes"]:
        if (l["x"], l["y"]) in pos:
            l["x"], l["y"] = pos[(l["x"], l["y"])]
    for nome, h in list(HUBS.items()):
        HUBS[nome] = pos.get(h, h)
    LUZES = [(l["x"], l["y"], l["potencia"], l["circuito"], l["comando"]) for l in DADOS["luzes"]]


_centralizar_luzes()
