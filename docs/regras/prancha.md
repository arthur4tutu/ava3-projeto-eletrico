# Prancha, símbolos, layers e cotas

Programas: `prancha.py` (etapa 8) e `cotas.py`.

## Folha A1

- 841 x 594 mm exatos, margem de 25 mm à esquerda e 10 mm nas outras.
- Planta, quadro de cargas, unifilar, trifilar ("QDLF - APT"), tabela de eletrodutos do tronco, memorial da entrada,
  notas, carimbo e legenda no canto superior direito. Se não couber ao lado, vai para baixo da planta.
- Mesma `--janela` das outras etapas. Layout "PRANCHA A1" pronto para plotar.
- PDF: tronco azul, ramais em ocre (amarelo some no papel), resto preto.
- Não salva se alguma layer usada não existir ou se um símbolo não tiver frase na legenda.

## Escala

- Informada pelo Arthur. Sem ela: "ESC. ?????". AVA3 = **1:50**.
- A planta fica em cm reais no DXF, e a folha cresce em volta. Em 1:50, potência e bitola saem com 0,6 a 0,8 mm.
- Quadro, unifilar e trifilar: SEM ESCALA. No carimbo, "INDICADAS".

## Carimbo (IFES Campus Vitória, Técnico em Eletrotécnica)

- Revisões (nº, descrição, data, autoria; "REV-0 · ENTREGA DE PROJETO"), PROJETO ELÉTRICO, obra, endereço comercial,
  proprietário, autor do projeto (com CREA), responsável técnico, carimbos, observações, título, escala, data, número
  do projeto, tipo de folha e prancha (nn/nn).
- Observações: "O projeto só poderá ser modificado com autorização do profissional.", "Cotas centímetros" e
  "ART nº ...". Campo de ART em toda folha.
- AVA3: autor = Arthur; obra "CONDOMÍNIO RESIDENCIAL-TURMA N3"; prancha 01/04.
- `--carimbo arquivo.json`: o que faltar sai `?????`.

## Notas

"Eletrodutos fora da tabela do tronco serão de ø20 mm." · "Condutores não cotados serão de 2,5 mm²." · "Tomadas não
cotadas serão de 100 W." · "Fiação de entrada: ver diagrama unifilar e quadro de cargas." · "Tabelas de cálculo: NBR 5410:2004."
Eletroduto no piso (entrada/medidor) do professor: ø25 PVC rígido.

## Blocos: usar os ORIGINAIS do AVA3

| Bloco | O que é | Escala |
|---|---|---|
| `ADCE_TB_2P` | tomada baixa, triângulo vazio | 81 |
| `ADCE_TM_2P` | tomada média, meio preenchido | 81 |
| `ADCE_TA_2PT` | tomada alta 220 V, preenchida com círculo | 81 |
| `ADCE_TM-IT1/2/3` | tomada com interruptor de 1, 2 ou 3 seções | 81 |
| `ADCE_TM-IT1P` | tomada com interruptor paralelo (círculo cheio) | 81 |
| `ADCE_INTS1` | interruptor, círculo r 0,064 encostado na parede | 81 |
| `ADCE_INTP1` | paralelo: o mesmo círculo PREENCHIDO | 81 |
| `ADCE_INTS3` | três seções: círculo dividido em 3 | 81 |
| `ADCE_LINCT` | luz: círculo r 0,25, linha no meio e vertical em cima | 71,144 |
| `Adce_QDG-E` | quadro | 54 |
| `ADCE_CP-ALV-70x70` | caixa de passagem de alvenaria no piso | 32,4 |
| `ADCE_CXINTER` | caixa para interfone | 54 |
| `ADCE_FIOLG` | legenda dos fios | |
| `ARANDELA_EXT`, `BALIZADOR_PISO`, `ESPETO_JARDIM` | luz do jardim | |

Escalas para desenho em cm; o programa ajusta pela unidade. Duas seções (1 paralelo + 1 simples): metade de baixo
cheia. Paralelo de duas seções do professor: marcado "2x".

## Layers, cores e textos

| Layer | Cor | Uso |
|---|---|---|
| ELETRODUTOS | 51 | ramal amarelo; tronco azul por entidade |
| SOMENTE_TUBULACAO | 5, DASHED | eletroduto no chão |
| PONTOS ELÉTRICOS | 140 | pontos |
| QUADROS_E_CAIXAS | 4 | QD e caixas |
| PONTOS EXTERNOS | 6 | jardim |
| LEGENDA | 7 | legenda |
| ELTEX00 | 2 | quadro de cargas |
| TEXTO | 20 | nome do cômodo, ROMANS, altura 18; área total, 36 |
| TEXTO ELETRICO | 152 | números, potências e bitolas |

Alturas da TEXTO ELETRICO: nº da tomada 9,64; potência 4,03; nº do grupo 5,75; bitola 2,5 a 3,0; luminária 5,4; rótulo
de TUE 10,5. Não desenhar fora da layer certa.

## Legenda: só o que o desenho usa

"Tomada de uso geral baixa, a 0.30m do piso acabado." · "Tomada de uso geral média, a 1.30m do piso acabado." ·
"Tomada de uso específico alta, a 2.00m do piso acabado, 220 V" · "Tomada com interruptor de uma/duas/três seções
média, a 1.30m" · "Tomada com interruptor paralelo média, a 1.30m" · "Interruptor de uma seção, a 1.30m do piso
acabado." · "Interruptor paralelo de uma seção, a 1.30m" · "Interruptor de duas seções, 1 paralelo 1 simples, a 1.30m" ·
"Ponto de luz no teto." · "Caixa para interfone." · "Caixa de passagem 70x70cm de alvenaria no piso." · "Eletroduto
embutido na alvenaria" · "Eletroduto embutido no chão" · "Quadro de distribuição geral embutido, a 1.50m do piso
acabado." · "Fios: Fase Neutro Retorno Terra Paralelo." · "Arandela externa parede" · "Balizador de Piso embutido" ·
"Projetor/espeto de jardim" · "Eletroduto que desce." · "Aterramento."

## Cotas (`cotas.py`, padrão do prof. Marcello Dório)

- `python3 cotas.py planta.dxf --escala 1:50` grava `<nome>_cotas.dxf`. Usar ANTES dos pontos, quando a planta vier sem
  cotas. `--so-fora`: só as externas.
- Texto no CAD (m) = mm no papel x escala / 1000 (2 mm em 1:50 = 0,10).
- Estilo "ModeloArthur": traço OBLÍQUO 0,10; linha de chamada passa 0,10 e começa a 0,0625 da parede; texto JIS centrado,
  alinhado, afastado 0,09, com vírgula; "place text manually" desmarcado. Em metros: 0,00. Em centímetros: inteiro.
- Corrente nos 4 lados: parede | cômodo | parede, de face a face. Por fora, a TOTAL. Recuo = uma cota só. Hall e WC por
  dentro. Vão de porta não é cotado.
- Só salva se a corrente somar o total, todo cômodo tiver as 2 medidas e nenhum texto ficar sobre outro.

## AutoCAD do Arthur

- SPL spline · HATCH · LT tipo de linha · OS osnap · EXPLODE · LA layers · DRAWORDER (frente/trás).
- Salvar em AutoCAD 2018/LT2018 (padrão: OP > Open and Save > Save as).
