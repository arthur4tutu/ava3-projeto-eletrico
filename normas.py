"""Tabelas das normas, lidas da pasta normas/. Nenhum outro programa deve ter cópia delas.

Os números ficam nos .json, com a tabela de origem de cada um. Aqui só tem leitura e as regras
que dependem deles. Decisão do projeto (FCA 0,70, limite de 1270 W) não é norma: fica no programa
que usa.

    python3 normas.py      confere as tabelas com contas conhecidas
"""
import json
import os

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "normas")
TEMPERATURA_C = 35                            # ambiente no ES


def _ler(nome):
    with open(os.path.join(PASTA, nome), encoding="utf-8") as f:
        return json.load(f)


_NBR, _EDP, _MAT = _ler("nbr5410_2004.json"), _ler("edp_es.json"), _ler("cabos_e_eletrodutos.json")


def _bitolas(tabela):
    return {float(k): v for k, v in tabela.items()}


NBR = f"{_NBR['norma']}:{_NBR['edicao']}"     # "NBR 5410:2004": o que sai escrito no projeto
I0_2C = _bitolas(_NBR["capacidade_A"]["2_condutores"])      # {mm²: A}
I0_3C = _bitolas(_NBR["capacidade_A"]["3_condutores"])
FCT = _NBR["fct"]["por_temperatura_C"][str(TEMPERATURA_C)]
PREVISAO = _NBR["previsao_de_cargas"]
CATEGORIAS = [tuple(c) for c in _EDP["categorias"]["linhas"]]
BTU_W = {int(k): v for k, v in _EDP["ar_condicionado_220V_W"]["por_BTU"].items()}
AREA_CABO = _bitolas(_MAT["area_cabo_mm2"])
ELETRODUTO = [tuple(e) for e in _MAT["area_util_eletroduto_mm2"]]        # [(rosca, 40 % em mm²)]
RX = _bitolas({k: v for k, v in _MAT["R_X_ohm_km"].items() if k != "origem"})      # {mm²: (R, X) em ohm/km}
DISJUNTORES = _MAT["disjuntores_A"]


def ate(tabela, maximo):
    """Só as bitolas até `maximo` mm²."""
    return {b: v for b, v in tabela.items() if b <= maximo}


def fca(n):
    """Fator de agrupamento para n circuitos no mesmo eletroduto."""
    return next(f for limite, f in _NBR["fca"]["ate_n_circuitos"] if limite is None or n <= limite)


def terra(fase):
    """Bitola mínima do terra para essa bitola de fase (mm²)."""
    t = _NBR["terra"]
    return fase if fase <= t["igual_ate_mm2"] else t["fixo_mm2"] if fase <= t["fixo_ate_mm2"] else fase / 2


if __name__ == "__main__":
    # contas do CLAUDE antigo e do caderno, escritas à mão: acusam número trocado nos .json
    def conta(valor, certo):
        assert abs(valor - certo) < 0.006, f"deu {valor:.3f}, o certo é {certo}"
    conta(I0_2C[10] * 0.60 * FCT, 32.15)      # chuveiro
    conta(I0_2C[2.5] * 0.60 * FCT, 13.54)     # tomada de banheiro
    conta(I0_2C[1.5] * fca(4) * FCT, 10.69)   # iluminação com 4 circuitos no eletroduto
    conta(I0_3C[25] * FCT, 83.66)             # alimentador do T2
    conta(I0_3C[16] * FCT, 63.92)             # alimentador do T1
    assert [fca(n) for n in (1, 8, 9, 11, 12, 15, 16, 19, 20, 40)] == [
        1, 0.52, 0.50, 0.50, 0.45, 0.45, 0.41, 0.41, 0.38, 0.38]
    assert [terra(s) for s in (2.5, 16, 25, 35, 50)] == [2.5, 16, 16, 16, 25]
    for t in (I0_2C, I0_3C, AREA_CABO, dict(ELETRODUTO), BTU_W):
        v = list(t.values())
        assert v == sorted(v), f"tabela fora de ordem: {t}"
    assert all(I0_3C[b] < I0_2C[b] for b in I0_2C)
    print(f"Tabelas conferidas: {NBR}, EDP-ES, cabos e eletrodutos.")
