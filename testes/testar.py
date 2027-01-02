"""TESTES: roda o projeto inteiro nas casas de teste e compara com o resultado de referência.

    python3 testes/testar.py                    todas as casas (uns 2 min)
    python3 testes/testar.py --casa ava3        só uma
    python3 testes/testar.py --atualizar        aceita o resultado de agora como nova referência

Confere duas coisas em cada casa:
  REGRAS       contas refeitas aqui, sem depender da referência: I_P < I_D < I_C com o FCA do quadro
               e o do trecho, no máximo 4 circuitos por eletroduto, chuveiro separado, bitola mínima,
               circuito de 127 V abaixo de 1270 W, A + B + C = total, planta intacta.
  REFERÊNCIA   cômodos, posição dos pontos, circuitos, tronco, entrada e nº de conflitos iguais aos de
               testes/referencia/<casa>.json. Qualquer diferença aparece com o antes e o depois.

Mudou de propósito? Conferir as diferenças, rodar com --atualizar e pôr o .json no mesmo commit.
Sai com código 0 se tudo passou e 1 se não. Os desenhos ficam na pasta mostrada no fim.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
REF = os.path.join(AQUI, "referencia")

# Tab. 36 (B1, 2 condutores carregados) e FCT de 35 °C: copiados do CLAUDE.md de propósito, para
# o teste não repetir um erro que entre nas tabelas dos programas
I0 = {1.5: 17.5, 2.5: 24.0, 4.0: 32.0, 6.0: 41.0, 10.0: 57.0}
FCT = 0.94
FCA = {1: 1.00, 2: 0.80, 3: 0.70, 4: 0.65}          # Tab. 42; a regra não deixa passar de 4
TOL_CM = 1.0                # ponto que andou menos que isso não conta como mudança

CASAS = {
    "ava3": dict(origem="referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf", layers_fora=(),
                 opcoes=["--tues", "casas/ava3_tues.json", "--carimbo", "casas/ava3_carimbo.json",
                         "--janela", "100250", "-8000", "101900", "-6350"]),
    "casa_media": dict(origem="saida/casa_media.dxf", layers_fora=("PRANCHA", "FORMATO", "QUADROS_E_CAIXAS"),
                       opcoes=["--duas-luzes", "SALA", "COZINHA"]),
    # até 15 kW com chuveiro 220 V: entrada bifásica (categoria D)
    "casa_teste": dict(origem="saida/casa_teste.dxf", layers_fora=("PRANCHA", "FORMATO", "QUADROS_E_CAIXAS"),
                       opcoes=[]),
    # sala de 43,2 m2 (640 W): 4 luzes em grade. Planta inventada por testes/criar_sala_grande.py
    "sala_grande": dict(origem="testes/sala_grande.dxf", layers_fora=(), opcoes=[]),
}


def executar(args):
    return subprocess.run([sys.executable, *args], cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})


def resumo_arquivo(caminho):
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def planta_limpa(nome, casa, pasta):
    """A "planta do arquiteto": o desenho da casa sem a parte elétrica, numa cópia."""
    import ezdxf
    destino = os.path.join(pasta, nome + ".dxf")
    r = executar(["tirar_eletrica.py", os.path.join(RAIZ, casa["origem"]), destino])
    if r.returncode:
        raise RuntimeError("tirar_eletrica.py: " + r.stdout[-600:])
    if casa["layers_fora"]:
        doc = ezdxf.readfile(destino)
        ms = doc.modelspace()
        for e in [e for e in ms if e.dxf.layer in casa["layers_fora"]]:
            ms.delete_entity(e)
        doc.saveas(destino)
    return destino


def ler_resultado(nome, pasta):
    """Os números que interessam, tirados dos arquivos que o projeto.py gravou."""
    import ezdxf
    base = os.path.join(pasta, "etapas", nome)

    def texto(caminho):
        with open(caminho, encoding="utf-8") as f:
            return f.read()

    pontos = []
    for e in ezdxf.readfile(base + "_circuitos.dxf").modelspace().query("INSERT"):
        if e.has_xdata("AVA3PONTO"):
            i = json.loads(e.get_xdata("AVA3PONTO")[0][1])
            pontos.append(dict(comodo=i.get("comodo"), tipo=i.get("tipo"), W=i.get("W"), circ=i.get("circ"),
                               bloco=e.dxf.name, x=round(e.dxf.insert.x, 1), y=round(e.dxf.insert.y, 1)))
    pontos.sort(key=lambda p: json.dumps([p["comodo"], p["tipo"], p["bloco"], p["x"], p["y"]], ensure_ascii=False))

    eletro = texto(os.path.join(pasta, "etapas", "eletrodutos.log"))
    entrada = texto(base + "_entrada.txt")
    prancha = texto(os.path.join(pasta, "etapas", "prancha.log"))

    def numero(padrao, onde):
        m = re.search(padrao, onde)
        if not m:
            raise RuntimeError(f"não achei {padrao!r} no texto da etapa")
        return int(m.group(1))

    return dict(
        pontos=pontos,
        circuitos=json.loads(texto(base + "_circuitos.json")),
        tronco={f"{a.strip()} -> {b.strip()}": json.loads(c) for a, b, c in
                re.findall(r"^  tronco (.+?) -> (.+?)\s+\d+ circuito\(s\): (\[[^\]]*\])", eletro, re.M)},
        entrada=dict(categoria=re.search(r"CATEGORIA (\w+)", entrada).group(1),
                     conta=re.search(r"I_P < I_D < I_C:\s*(.+)", entrada).group(1).strip()),
        queda={"resultado": re.search(r"^QUEDA: (.+)", eletro, re.M).group(1)},
        conflitos={"grupos sem lugar": numero(r"grupos sem lugar: (\d+)", eletro),
                   "caixas com mais de 8 bocas": numero(r"bolas acima de 8 bocas: (\d+)", eletro),
                   "sem bitola na tabela": numero(r"sem bitola na tabela: (\d+)", eletro),
                   "risquinhos sobre parede": numero(r"grupos sobre parede: (\d+)", eletro),
                   "etiquetas longe do interruptor": numero(r"etiquetas longe: (\d+)", eletro),
                   "encostos dos eletrodutos": numero(r"\| cruzamentos: (\d+)", eletro),
                   "textos em conflito na prancha": numero(r"Textos em conflito: (\d+)", prancha)})


def conferir_regras(r):
    """Contas da norma refeitas do zero. Devolve a lista do que não passou."""
    ruim = []
    fases = dict.fromkeys("ABC", 0.0)
    for c in r["circuitos"]:
        quem = f"circuito {c['n']} ({c['tipo']})"
        Ip, Ic = c["W"] / c["V"], I0[c["fio"]] * c["fca"] * FCT
        if not Ip < c["Id"] < Ic:
            ruim.append(f"{quem}: I_P < I_D < I_C não fecha: {Ip:.2f} < {c['Id']} < {Ic:.2f}")
        minimo = 1.5 if c["tipo"].startswith("Ilumina") else 2.5
        if c["fio"] < minimo:
            ruim.append(f"{quem}: fio {c['fio']} mm², o mínimo é {minimo}")
        if c["V"] == 127 and c["W"] >= 1270:
            ruim.append(f"{quem}: {c['W']} W, tem de ficar abaixo de 1270 W")
        if len(c["fase"]) != (2 if c["V"] == 220 else 1):
            ruim.append(f"{quem}: {c['V']} V na fase {c['fase']}")
        for f in c["fase"]:
            fases[f] += c["W"] / len(c["fase"])
        do_desenho = sum(p["W"] or 0 for p in r["pontos"] if p["circ"] == c["n"])
        if do_desenho != c["W"]:
            ruim.append(f"{quem}: {c['W']} W no quadro e {do_desenho} W nos pontos da planta")
    # eletrodutos do tronco: até 4 circuitos, chuveiro só com chuveiro (até 2), bitolas em 3 valores
    # seguidos (NBR 5410, 6.2.10.2), e a conta tem de fechar com o FCA real do trecho
    circ, serie = {c["n"]: c for c in r["circuitos"]}, [1.5, 2.5, 4.0, 6.0, 10.0]
    for trecho, ns in r["tronco"].items():
        cs = [circ[n] for n in ns]
        duchas = ["chuveiro" in c["tipo"] for c in cs]
        if len(cs) > (2 if any(duchas) else 4) or any(duchas) != all(duchas):
            ruim.append(f"{trecho}: circuitos {ns} não podem ir no mesmo eletroduto")
            continue
        i = [serie.index(c["fio"]) for c in cs]
        if max(i) - min(i) > 2:
            ruim.append(f"{trecho}: bitolas distantes demais: {[c['fio'] for c in cs]}")
        for c in cs:
            if c["Id"] >= I0[c["fio"]] * FCA[len(cs)] * FCT:
                ruim.append(f"{trecho}: circuito {c['n']} não fecha com FCA {FCA[len(cs)]}")
    chegam = {n for ns in r["tronco"].values() for n in ns}
    if chegam != set(circ):
        ruim.append(f"circuitos fora do tronco: {sorted(set(circ) - chegam)}")
    for p in r["pontos"]:
        if p["tipo"] == "luz" and p["W"] > 300:
            ruim.append(f"luminária de {p['W']} W ({p['comodo']}): passa de 300 W, falta dividir")
    total = sum(c["W"] for c in r["circuitos"])
    if abs(sum(fases.values()) - total) > 0.5:
        ruim.append(f"A + B + C = {sum(fases.values()):.0f} W, total = {total} W")
    numeros = [c["n"] for c in r["circuitos"]]
    if numeros != list(range(1, len(numeros) + 1)):
        ruim.append(f"numeração dos circuitos com falha: {numeros}")
    return ruim


def conferir_entrada():
    """A menor categoria da EDP que serve, nos limites: (circuitos, fases esperadas, categoria)."""
    import contextlib
    import io
    sys.path.insert(0, RAIZ)
    import circuitos
    import entrada
    luz, ducha = (1000, 127), (5400, 220)
    casos = [([luz] * 8, "A", "U"),                    # 8000 / 127 = 62,99 A < 63
             ([luz] * 8 + [(100, 127)], "AB", "D"),    # 8100 / 127 = 63,78 A: não cabe na U
             ([luz] * 2 + [ducha], "AB", "D"),         # 220 V não existe na U
             ([luz] * 8 + [ducha], "AB", "D"),         # 24,55 + 31,50 = 56,05 A
             ([luz] * 9 + [ducha], "ABC", "T1"),       # 24,55 + 39,37 = 63,92 A: não cabe na D
             ([ducha] * 2 + [luz] * 4, "ABC", "T1"),   # D: 49,09 + 15,75 = 64,84 A, acima de 63
             ([luz] * 16, "ABC", "T1")]                # 16 kW: acima da D
    ruim = []
    for pots, fases, cat in casos:
        cs = [dict(n=i + 1, W=w, V=v, tipo="teste") for i, (w, v) in enumerate(pots)]
        with contextlib.redirect_stdout(io.StringIO()):
            circuitos.padrao(cs)
        e = entrada.entrada(cs)
        R, pos = entrada.espinha(cs)
        if (entrada.fases_de(cs), e["cat"]) != (fases, cat) or not e["ok"] or len(pos) != len(cs):
            ruim.append(f"{pots}: deu {entrada.fases_de(cs)} {e['cat']} I_P {e['Ip']:.2f}, o certo é {fases} {cat}")
    return ruim


def comparar_pontos(antes, agora):
    """Casa cada ponto com o mais perto do mesmo tipo e cômodo; o resto é novo, sumiu ou andou."""
    dif, livres = [], list(agora)
    for a in antes:
        iguais = [p for p in livres if (p["comodo"], p["tipo"], p["bloco"]) == (a["comodo"], a["tipo"], a["bloco"])]
        nome = f"{a['tipo']} {a['bloco']} ({a['comodo']})"
        if not iguais:
            dif.append(f"ponto sumiu: {nome} em {a['x']}, {a['y']}")
            continue
        p = min(iguais, key=lambda q: (q["x"] - a["x"]) ** 2 + (q["y"] - a["y"]) ** 2)
        livres.remove(p)
        d = ((p["x"] - a["x"]) ** 2 + (p["y"] - a["y"]) ** 2) ** 0.5
        if d > TOL_CM:
            dif.append(f"ponto andou {d:.0f} cm: {nome} de {a['x']}, {a['y']} para {p['x']}, {p['y']}")
        for k in ("W", "circ"):
            if p[k] != a[k]:
                dif.append(f"{nome} em {a['x']}, {a['y']}: {k} era {a[k]}, agora {p[k]}")
    return dif + [f"ponto novo: {p['tipo']} {p['bloco']} ({p['comodo']}) em {p['x']}, {p['y']}" for p in livres]


def comparar(antes, agora):
    dif = comparar_pontos(antes["pontos"], agora["pontos"])
    a, b = ({c["n"]: c for c in r["circuitos"]} for r in (antes, agora))
    for n in sorted(a.keys() | b.keys()):
        if n not in a or n not in b:
            dif.append(f"circuito {n} " + ("é novo" if n in b else "sumiu"))
        else:
            dif += [f"circuito {n}: {k} era {a[n].get(k)}, agora {b[n].get(k)}"
                    for k in sorted(a[n].keys() | b[n].keys()) if a[n].get(k) != b[n].get(k)]
    for parte in ("tronco", "entrada", "queda", "conflitos"):
        x, y = antes.get(parte, {}), agora[parte]
        dif += [f"{parte}, {k}: era {x.get(k)}, agora {y.get(k)}"
                for k in sorted(x.keys() | y.keys()) if x.get(k) != y.get(k)]
    return dif


def testar(nome, pasta, atualizar):
    casa = CASAS[nome]
    pasta = os.path.join(pasta, nome)
    os.makedirs(pasta, exist_ok=True)
    origem = os.path.join(RAIZ, casa["origem"])
    try:
        antes_origem = resumo_arquivo(origem)
        planta = planta_limpa(nome, casa, pasta)
        antes_planta = resumo_arquivo(planta)
        projeto = os.path.join(pasta, "projeto")
        r = executar(["projeto.py", planta, "--escala", "1:50", *casa["opcoes"], "--pasta", projeto])
        if r.returncode:
            return ["projeto.py não chegou até a prancha:\n" + r.stdout[-1500:]], []
        agora = ler_resultado(nome, projeto)
        regras = conferir_regras(agora)
        if resumo_arquivo(planta) != antes_planta or resumo_arquivo(origem) != antes_origem:
            regras.append("a planta do arquiteto foi alterada")
    except Exception as ex:                          # uma casa com erro não esconde o resultado da outra
        return [f"{type(ex).__name__}: {ex}"], []
    arquivo = os.path.join(REF, nome + ".json")
    if atualizar and not regras:                     # resultado que fere a norma nunca vira referência
        with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
            json.dump(agora, f, ensure_ascii=False, indent=1)
            f.write("\n")
        return [], []
    if not os.path.exists(arquivo):
        return regras, ["sem referência: rodar com --atualizar"]
    with open(arquivo, encoding="utf-8") as f:
        return regras, comparar(json.load(f), agora)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--casa", action="append", choices=list(CASAS))
    ap.add_argument("--atualizar", action="store_true", help="aceita o resultado de agora como referência")
    a = ap.parse_args()
    nomes = list(dict.fromkeys(a.casa or CASAS))
    pasta = tempfile.mkdtemp(prefix="testes_ava3_")
    print(f"Rodando: {', '.join(nomes)} (uns 2 minutos)", flush=True)
    with ThreadPoolExecutor(max_workers=min(len(nomes), os.cpu_count() or 1)) as ex:
        resultados = list(ex.map(lambda n: testar(n, pasta, a.atualizar), nomes))
    falhou = False
    for nome, prog in (("tabelas das normas", "normas.py"), ("conta da queda de tensão", "queda.py")):
        r = executar([prog])
        falhou |= bool(r.returncode)
        print(f"\n{nome}: " + ("FALHOU\n" + r.stdout[-600:] if r.returncode else "certa"), end="")
    ruim = conferir_entrada()
    falhou |= bool(ruim)
    print("\ncategorias de entrada (U, D e T): " + ("FALHOU\n  " + "\n  ".join(ruim) if ruim else "certas"))
    for nome, (regras, dif) in zip(nomes, resultados):
        falhou |= bool(regras or dif)
        print(f"\n{nome}: " + ("FALHOU" if regras or dif else "referência atualizada" if a.atualizar else "igual"))
        for titulo, itens in (("regras", regras), ("mudou", dif)):
            for i in itens:
                print(f"  {titulo}: {i}")
    print(f"\n{'FALHOU' if falhou else 'PASSOU'}. Desenhos em {pasta}")
    sys.exit(1 if falhou else 0)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
