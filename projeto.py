"""COMANDO ÚNICO: entra a planta do arquiteto, sai a prancha elétrica.

    python3 projeto.py planta.dxf --escala 1:50 --tues casas/planta750_tues.json --carimbo casas/planta750_carimbo.json
    python3 projeto.py planta.dwg                    (o mínimo: só chuveiro de 5400 W, "ESC. ?????")
    python3 projeto.py planta.dxf --config casa.json (as mesmas opções num arquivo: escala, tues, carimbo, ...)

Roda, na ordem: DWG -> DXF, unidade, cotas (se a planta vier sem e a escala for informada), pontos,
circuitos, eletrodutos, entrada EDP e prancha. Tudo vai para projetos/<nome>/:

    <nome>_prancha.pdf / .dxf   a folha A1
    <nome>_quadro.csv / _memorial.txt / _queda.txt (queda de tensão; --pe-direito informa a altura do teto)
    RELATORIO.txt               o resumo e a lista do que CONFERIR
    etapas/                     os desenhos e o texto de cada etapa

A planta do arquiteto nunca é alterada. Se uma etapa não passa nas conferências, o comando PARA, diz por
quê e deixa em etapas/ o que já ficou pronto. Escala, TUEs e carimbo são informados por quem projeta: o
que faltar sai "?????" (ou só chuveiro, no caso das TUEs) e entra na lista de conferir.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
OPCOES = ("escala", "tues", "carimbo", "janela", "layer_paredes", "duas_luzes", "ligar", "bocas", "pe_direito")


class Parou(Exception):
    pass


def rodar(titulo, prog, args, etapas):
    """Roda uma etapa, guarda o texto dela em etapas/ e devolve o texto. Etapa que falha -> Parou."""
    t0 = time.time()
    print(f"  {titulo:<34}", end="", flush=True)
    r = subprocess.run([sys.executable, os.path.join(AQUI, prog), *map(str, args)], cwd=AQUI,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONUTF8": "1"})
    txt = "\n".join(l for l in r.stdout.splitlines() if not l.startswith("Ignoring fixed"))
    with open(os.path.join(etapas, prog[:-3] + ".log"), "w", encoding="utf-8") as f:
        f.write(txt + "\n")
    print(f"{'ok' if r.returncode == 0 else 'PAROU':<6}{time.time() - t0:4.0f} s")
    if r.returncode:
        if "Traceback" in txt:
            raise Parou(f"{prog}: erro do programa: {txt.splitlines()[-1]}  (texto completo em etapas/{prog[:-3]}.log)")
        raise Parou(f"{prog}: " + "\n".join(txt.splitlines()[-6:]))
    return txt


def ler_opcoes(a):
    """Junta o --config com a linha de comando (a linha de comando manda)."""
    op = {}
    if a.config:
        pasta = os.path.dirname(os.path.abspath(a.config))
        with open(a.config, encoding="utf-8") as f:
            op = json.load(f)
        ruim = [k for k in op if k not in OPCOES and not k.startswith("_")]
        if ruim:
            raise SystemExit(f"Opção desconhecida em {a.config}: {ruim}. Valem: {', '.join(OPCOES)}")
        for k in ("tues", "carimbo"):               # caminho dentro do config: a partir da pasta dele
            if isinstance(op.get(k), str):
                op[k] = os.path.join(pasta, op[k])
    op.update({k: getattr(a, k) for k in OPCOES if getattr(a, k)})
    if op.get("escala") and not re.fullmatch(r"1[:/]\d+", op["escala"].strip()):
        raise SystemExit("Escala no formato 1:50")
    for k in ("tues", "carimbo"):
        if isinstance(op.get(k), str) and not os.path.exists(op[k]):
            raise SystemExit(f"Não achei o arquivo {op[k]}")
    return op


def arquivo_json(valor, nome, etapas):
    """tues/carimbo: caminho de um .json ou os dados escritos dentro do --config."""
    if isinstance(valor, str):
        return os.path.abspath(valor)
    destino = os.path.join(etapas, nome)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(valor, f, ensure_ascii=False, indent=1)
    return destino


def repetir(opcao, valores):
    return [x for v in valores or [] for x in (opcao, v)]


def projetar(planta, op, pasta, nome, rel, conferir):
    import ezdxf
    from ezdxf import bbox
    import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)
    etapas = os.path.join(pasta, "etapas")
    dxf = os.path.join(etapas, nome + ".dxf")
    if planta.lower().endswith(".dwg"):
        rodar("DWG -> DXF", "dwg_para_dxf.py", [planta, dxf], etapas)
    else:
        shutil.copyfile(planta, dxf)
        os.chmod(dxf, 0o644)

    # unidade: a medida das portas manda mais que o cabeçalho do arquivo
    import cotas
    # (e, se tudo estiver numa layer só, preparar() separa porta de parede na cópia)
    leitura, m, aviso = cotas.preparar(dxf, op.get("janela"))
    if leitura != dxf:
        shutil.copyfile(leitura, dxf)
    if aviso:
        conferir.append(f"Unidade: {aviso}.")
    doc = ezdxf.readfile(dxf)
    if any(e.dxf.name.upper().startswith(("ADCE_LINCT", "ADCE_T", "ADCE_INT", "ADCE_QD"))
           for e in doc.modelspace().query("INSERT")):
        raise Parou("Esta planta já tem pontos elétricos desenhados. Usar a planta limpa do arquiteto "
                    "(ou tirar a parte elétrica de uma cópia, como faz o tirar_eletrica.py).")
    tem_cotas = len(doc.modelspace().query("DIMENSION")) > 0
    jan = op.get("janela")
    jan_cm = [v * 100 / m for v in jan] if jan else None
    j_cm = ["--janela", *jan_cm] if jan else []
    par = repetir("--layer-paredes", op.get("layer_paredes"))

    if tem_cotas:
        rel.append("Cotas: as do arquiteto.")
    elif not op.get("escala"):
        conferir.append("Planta sem cotas: o tamanho do texto delas depende da escala. Rodar de novo com --escala.")
    else:
        try:
            rodar("cotas", "cotas.py", [dxf, "--escala", op["escala"], "--so-fora", "--saida", etapas,
                                        *(["--janela", *jan] if jan else [])], etapas)
            shutil.copyfile(dxf[:-4] + "_cotas.dxf", dxf)
            rel.append("Cotas: feitas pela ferramenta (a planta veio sem).")
        except Parou as ex:                          # a elétrica não depende das cotas
            conferir.append(f"Planta ficou SEM cotas. {ex}")

    if not op.get("tues"):
        conferir.append("Sem lista de TUEs: só entrou chuveiro de 5400 W em cada banheiro (sem ar nem máquina).")
    txt = rodar("cômodos, luz, tomadas e QD", "pontos_na_planta.py",
                [dxf, "--saida", etapas, *j_cm, *par,
                 *(["--tues", arquivo_json(op["tues"], "tues.json", etapas)] if op.get("tues") else []),
                 *(["--duas-luzes", *op["duas_luzes"]] if op.get("duas_luzes") else [])], etapas)
    base = os.path.join(etapas, nome)
    rel.append(next((l.split(". Original")[0] + "." for l in txt.splitlines() if " luminárias, " in l), ""))
    for l in txt.splitlines():
        if re.match(r"\s*!", l) or re.search(r"sem lugar|dividido sem parede|sem parede livre|(?i:aviso)", l):
            conferir.append("Pontos: " + re.sub(r"\s+", " ", l).strip(" !"))
    sem_nome = sorted(set(re.findall(r"SEM NOME \d+", txt)))
    if sem_nome:
        conferir.append(f"{len(sem_nome)} cômodo(s) sem nome escrito na planta: contam como área seca "
                        "(sem chuveiro, sem 600 W). Escrever o nome dentro de cada um e rodar de novo.")
    if " e o QD." not in rel[-1]:
        raise Parou("Não achei lugar para o QD. " + ("Escreva o nome dos cômodos na planta: sem eles não sei "
                    "qual é sala, circulação ou banheiro." if sem_nome else "Ver etapas/pontos_na_planta.log."))
    if not jan_cm:                                   # janela da folha = a planta (com as cotas)
        c = bbox.extents(ezdxf.readfile(base + "_pontos.dxf").modelspace())
        jan_cm = [c.extmin.x - 5, c.extmin.y - 5, c.extmax.x + 5, c.extmax.y + 5]

    txt = rodar("circuitos e quadro de cargas", "circuitos.py", [base + "_pontos.dxf"], etapas)
    fases = next((l for l in txt.splitlines() if l.startswith("Fases")), "")
    circs = json.load(open(base + "_circuitos.json", encoding="utf-8"))
    rel.append(f"{len(circs)} circuitos, {sum(c['W'] for c in circs)} W. {fases}")
    for ext in ("_quadro.csv", "_memorial.txt"):
        shutil.copyfile(base + ext, os.path.join(pasta, nome + ext))

    txt = rodar("eletrodutos (demora mais)", "eletrodutos.py",
                [base + "_circuitos.dxf", *j_cm, *par, *repetir("--ligar", op.get("ligar")),
                 *repetir("--bocas", op.get("bocas")),
                 *(["--pe-direito", op["pe_direito"]] if op.get("pe_direito") else [])], etapas)
    linhas = txt.splitlines()
    resumo = next((l for l in linhas if l.startswith("Resumo:")), "")
    rel.append("Eletrodutos: " + resumo[8:])
    for rotulo in ("grupos sem lugar", "bolas acima de 8 bocas", "sem bitola na tabela"):
        n = re.search(rotulo + r": (\d+)", resumo)
        if n and int(n.group(1)):
            conferir.append(f"Eletrodutos: {rotulo}: {n.group(1)}")
    ini = next((i for i, l in enumerate(linhas) if "(geometria real)" in l), None)
    toques = []
    for l in linhas[ini + 1:] if ini is not None else []:
        if not l.strip().startswith("("):
            break
        toques.append(l.strip())
    if toques:
        conferir.append(f"Eletrodutos: {re.search(r'cruzamentos: (\d+)', resumo).group(1)} encosto(s) para olhar "
                        f"(o que, x, y em cm): " + "; ".join(toques[:4]) + (" ..." if len(toques) > 4 else ""))
    mudou = re.search(r"bitolas que subiram: (\d+)", resumo)
    if mudou and int(mudou.group(1)):
        conferir.append(f"{mudou.group(1)} bitola(s) subiram pelo traçado: comparar o memorial com o quadro.")

    txt = rodar("entrada EDP, unifilar e trifilar", "entrada.py", [base + "_eletrodutos.dxf"], etapas)
    rel += [l for l in txt.splitlines() if re.match(r"MEMORIAL|Padrão|I_P <", l)]
    shutil.copyfile(base + "_queda.txt", os.path.join(pasta, nome + "_queda.txt"))
    conta = next(l for l in linhas if l.startswith("QUEDA: "))
    (rel if "Todos passam;" in conta else conferir).append("Queda de tensão: " + conta[7:])
    conferir.append("Queda de tensão da entrada: falta o comprimento medidor-QD.")

    carimbo = ["--carimbo", arquivo_json(op["carimbo"], "carimbo.json", etapas)] if op.get("carimbo") else []
    txt = rodar("prancha A1 e PDF", "prancha.py",
                [base + "_entrada.dxf", "--janela", *jan_cm, *carimbo,
                 *(["--escala", op["escala"]] if op.get("escala") else [])], etapas)
    if not op.get("escala"):
        conferir.append('Escala não informada: a folha saiu com "ESC. ?????".')
    for l in txt.splitlines():
        if l.startswith("Carimbo: falta"):
            conferir.append(l)
        n = re.match(r"Textos em conflito: (\d+)", l)
        if n and int(n.group(1)):
            conferir.append(f"Prancha: {l}")
    for ext in ("_prancha.pdf", "_prancha.dxf"):
        shutil.copyfile(base + ext, os.path.join(pasta, nome + ext))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("planta", help="planta do arquiteto, .dxf ou .dwg")
    ap.add_argument("--config", metavar="ARQUIVO.json", help="as opções abaixo num arquivo só")
    ap.add_argument("--escala", help="quem informa é o projetista (ex.: 1:50)")
    ap.add_argument("--tues", metavar="ARQUIVO.json")
    ap.add_argument("--carimbo", metavar="ARQUIVO.json")
    ap.add_argument("--janela", nargs=4, type=float, metavar=("X1", "Y1", "X2", "Y2"),
                    help="só esse pedaço do arquivo (nas medidas dele), quando houver mais de um desenho")
    ap.add_argument("--layer-paredes", action="append")
    ap.add_argument("--duas-luzes", nargs="*", metavar="CÔMODO")
    ap.add_argument("--ligar", action="append", metavar='"A>B@PORTA"')
    ap.add_argument("--bocas", action="append", metavar='"CÔMODO=7"')
    ap.add_argument("--pe-direito", type=float, metavar="METROS",
                    help="altura do piso ao teto, para a queda de tensão")
    ap.add_argument("--pasta", help="onde gravar (padrão: projetos/<nome da planta>)")
    a = ap.parse_args()
    planta = os.path.abspath(a.planta)
    if not os.path.exists(planta) or not planta.lower().endswith((".dxf", ".dwg")):
        raise SystemExit(f"Não achei uma planta .dxf ou .dwg em {a.planta}")
    op = ler_opcoes(a)
    nome = re.sub(r"[^\w.-]+", "_", os.path.splitext(os.path.basename(planta))[0])
    pasta = os.path.abspath(a.pasta or os.path.join(AQUI, "projetos", nome))
    etapas = os.path.join(pasta, "etapas")
    os.makedirs(etapas, exist_ok=True)
    # nada de uma rodada anterior pode parecer resultado desta
    for d in (pasta, etapas):
        for f in os.listdir(d):
            if f.startswith(nome) or f.endswith(".log") or f == "RELATORIO.txt":
                caminho = os.path.join(d, f)
                if os.path.isfile(caminho) and os.path.abspath(caminho) != planta:
                    os.remove(caminho)

    print(f"PROJETO ELÉTRICO: {os.path.basename(planta)}")
    rel, conferir, parou, t0 = [], [], None, time.time()
    try:
        projetar(planta, op, pasta, nome, rel, conferir)
    except Parou as ex:
        parou = str(ex)
    L = [f"PROJETO ELÉTRICO: {os.path.basename(planta)}", ""]
    L += [l for l in rel if l]
    if parou:
        L += ["", "PAROU ANTES DA PRANCHA:", parou, "O que já ficou pronto está em etapas/."]
    L += ["", "CONFERIR:"] + [f"  - {c}" for c in dict.fromkeys(conferir)]
    L += ["", "Conferir e assinar o projeto é do responsável técnico habilitado."]
    with open(os.path.join(pasta, "RELATORIO.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n" + "\n".join(L[2:]))
    print(f"\n{'PAROU' if parou else 'PRONTO'} em {time.time() - t0:.0f} s. Pasta: {pasta}")
    sys.exit(1 if parou else 0)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
