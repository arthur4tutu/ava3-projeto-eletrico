# ava3-projeto-eletrico

Gera o **projeto elétrico residencial completo em DXF** (abre no AutoCAD / AutoCAD Electrical) a
partir de um arquivo com a descrição da casa: planta baixa com os pontos elétricos, eletrodutos e
fiação, quadro de cargas e diagrama unifilar.

O dimensionamento segue a NBR 5410 e o método ensinado no curso Técnico em Eletrotécnica do
IFES – Campus Vitória (I_P < I_D < I_C, com I_C = I_0 × FCA × FCT). O desenho só é salvo se
**todas as conferências passarem**: dimensionamento de cada circuito, textos sem sobreposição,
eletrodutos sem cruzar, no máximo 8 bocas por caixa, entre outras.

![Planta gerada para a casa de teste](saida/casa_teste_planta.png)

Feito por Arthur Tavares e Júllya Morais para o trabalho AVA3.

## Instalar

Precisa do [Python 3.10 ou mais novo](https://www.python.org/downloads/).

**Windows** (no Prompt de Comando, dentro da pasta do projeto):
```
py -m pip install -r requirements.txt
```

**Linux / macOS:**
```
python3 -m pip install -r requirements.txt
```
(em algumas distribuições Linux é preciso acrescentar `--break-system-packages` ou usar um
ambiente virtual)

## Da planta do arquiteto à prancha (comando único)

```
python3 projeto.py planta.dxf --escala 1:50 --tues casas/planta750_tues.json --carimbo casas/planta750_carimbo.json
```
Lê os cômodos da planta (.dxf ou .dwg) e entrega em `projetos/<nome>/` a prancha A1 (PDF e DXF), o quadro de
cargas, o memorial e o `RELATORIO.txt`, com a lista do que conferir. `--tues` é a lista de equipamentos do
cliente e `--carimbo` os dados da folha; o que faltar sai como `?????`. A planta original nunca é alterada.

A planta precisa ter o nome escrito dentro de cada cômodo. Por enquanto a prancha só sai para entrada
trifásica (acima de 15 kW). O projeto tem de ser conferido e assinado por um responsável técnico habilitado.

## Testes

```
python3 testes/testar.py
```
Roda o projeto completo no AVA3 e na casa média (uns 2 minutos), refaz as contas de cada circuito e compara
pontos, circuitos, entrada e conflitos com `testes/referencia/`. Mudou de propósito? Confira as diferenças e
rode com `--atualizar`.

## Usar com a casa descrita num arquivo

```
python3 projeto_eletrico.py                        # casa de teste (casas/casa_teste.json)
python3 projeto_eletrico.py casas/minha_casa.json  # a sua casa
```
No Windows, troque `python3` por `py`.

Saídas na pasta `saida/`:

| Arquivo | O que é |
|---|---|
| `minha_casa.dxf` | prancha completa: planta, quadro de cargas, unifilar, legenda e carimbo |
| `quadro_de_cargas_minha_casa.csv` | quadro de cargas para abrir no Excel |

Outras opções:

| Comando | O que faz |
|---|---|
| `python3 projeto_eletrico.py minha_casa.json --rascunho` | se alguma conferência falhar, grava mesmo assim `saida/minha_casa_RASCUNHO.dxf` para você ver o problema |
| `python3 render_png.py minha_casa.json` | gera um PNG da prancha (`saida/minha_casa_preview.png`) |

## Fazer o projeto da sua casa

1. Copie `casas/casa_teste.json` com outro nome, por exemplo `casas/minha_casa.json`
2. Troque os dados pelos da sua casa (formato abaixo)
3. Rode `python3 projeto_eletrico.py casas/minha_casa.json`
4. Se aparecer um erro, ele diz o que está errado no arquivo (por exemplo, uma tomada ligada
   a um circuito que não existe)

> **Regra do AVA3 que continua valendo:** todo circuito sem fio/disjuntor fixado no JSON precisa
> fechar com disjuntor de 10 A. Se algum circuito precisar de disjuntor maior (como o chuveiro),
> informe `secao` e `disjuntor` nele.
>
> O traçado automático dos eletrodutos foi desenvolvido e testado na casa de teste. Em plantas
> muito diferentes as conferências podem falhar; use `--rascunho` para ver onde e abra uma
> [issue](../../issues) com o seu JSON.

## Formato do arquivo da casa

Medidas em **metros**. A origem `(0, 0)` é o canto inferior esquerdo da casa, no eixo das paredes;
`x` cresce para a direita e `y` para cima.

| Chave | O que é |
|---|---|
| `nome` | nome da obra (aparece no carimbo, no quadro e no unifilar) |
| `escala_planta` | ex.: `"1:50"`; `null` deixa `ESC. ?????` |
| `ligacao` | `"bifasica"` (2F+N+T, padrão se faltar) ou `"trifasica"` (3F+N+T) |
| `carimbo` | `projeto`, `responsavel`, `art`, `data`, `prancha` (vazio ou ausente = `?????`) |
| `comodos` | `nome`, `poligono` (cantos), `rotulo` (onde escrever o nome), `luz_central` (luminária de onde saem os eletrodutos do cômodo) |
| `paredes_horizontais` | `[y, x_inicio, x_fim]` de cada parede |
| `paredes_verticais` | `[x, y_inicio, y_fim]` de cada parede |
| `portas` | `parede` (`"H"` ou `"V"`), `coord` (y ou x da parede), `centro` do vão, `largura`, `lado` da abertura (`1` ou `-1`) |
| `circuitos` | `n`, `tipo`, `ambiente`, `potencia` (W), `tensao` (127 ou 220), `fase` (bifásica: `"A"`, `"B"` ou `"AB"`; trifásica: também `"C"`, `"BC"` e `"CA"`; circuito de 220 V usa duas fases), `secao_min` (mm²), `curva` (`"B"` ou `"C"`); opcionais: `fca` (padrão 0,70), `secao` e `disjuntor` para fixar o fio e o disjuntor |
| `tomadas` | `tipo` (`TB` baixa, `TM` média, `TA` alta), `parede` (face interna: `L` esquerda, `R` direita, `B` baixo, `T` topo), `coord` (x ou y da parede), `pos` (posição ao longo da parede), `circuito`, `rotulo` (`"100W"`, `"600W"`, `"5400W"`...) |
| `luzes` | `x`, `y`, `potencia`, `circuito`, `comando` (letra) |
| `interruptores` | `parede`, `coord`, `pos`, `comando`, `circuito`, `tipo` (`S` simples, `S1`/`S2` three-way) |
| `quadro` | `parede`, `coord`, `pos` do quadro de distribuição |
| `cadeias_tronco` | ordem em que o eletroduto principal passa pelos cômodos, saindo do quadro (todo cômodo precisa estar em uma cadeia; no máximo 5 cadeias, uma por boca do QD) |

A planta cabe na prancha até cerca de **12,0 x 14,9 m**. Até 9,3 x 12,6 m ela fica na posição de
sempre; maior que isso, anda para a esquerda e/ou para baixo só o necessário.

No trifásico o alimentador é dimensionado pela carga instalada com I = P / (√3 × 220), 3
condutores carregados (Norma EDP ES em `docs/regras/entrada-e-quadro.md`), e a conferência passa a ser A + B + C = total.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `projeto_eletrico.py` | programa principal: dimensiona, desenha e confere |
| `casa.py` | lê e confere o arquivo da casa |
| `casas/` | arquivos das casas (JSON) |
| `fiacao.py`, `conectar_eletrodutos.py` | traçado dos eletrodutos e da fiação |
| `criar_casa_teste.py`, `simbolos.py`, `casa_layout.py` | prancha, planta, blocos e utilitários de desenho |
| `testes/` | teste automático do comando único, com os resultados de referência |
| `verificar_*.py`, `mover_letras_retorno.py` | conferências do desenho |
| `render_png.py` | PNG de conferência |
| `queda.py` | queda de tensão de cada circuito |
| `normas.py`, `normas/` | tabelas da NBR 5410 e da EDP, num lugar só |
| `CLAUDE.md`, `docs/regras/` | regras do projeto, por assunto |
| `PLANO.md`, `docs/historico/` | próximos passos, decisões e casas testadas |
| `windows_original/` | primeira versão, que controlava o AutoCAD no Windows |
| `referencia/` | o AVA3 original em DXF (somente leitura) |

## Licença

[MIT](LICENSE)
