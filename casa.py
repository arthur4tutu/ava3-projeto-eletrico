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
