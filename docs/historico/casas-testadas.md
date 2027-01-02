# Casas testadas

| Casa | Circuitos | Carga | A / B / C | Entrada |
|---|---|---|---|---|
| **AVA3** (teste automático) | 17 | 27.510 W | 8940 / 9445 / 9125 | T2: 72,20 < 80 < 83,66 |
| **Casa média** (teste automático) | 18 | 28.090 W | 9520 / 9100 / 9470 | T2: 73,72 < 80 < 83,66 |
| **Casa teste** (teste automático) | 10 | 12.260 W | 6140 / 6120 | D: 51,63 < 63 < 63,92 |
| **Sala grande** (teste automático, planta inventada) | 8 | 10.700 W | 5200 / 5500 | D: 46,59 < 63 < 63,92 |
| **3 quartos** (site, em mm e em inglês) | 19 | 29.360 W | 9780 / 9845 / 9735 | T2: 77,05 < 80 < 83,66 |
| **750 x 1095** (imagem do Arthur) | 13 | 17.630 W | 5690 / 5945 / 5995 | T1: 46,27 < 63 < 63,92 |

As duas últimas são de terceiros: o DXF não entra no repositório.

## AVA3

- 10 cômodos, 2 arandelas, 5 balizadores e 4 espetos (770 W). No AVA3 original: 2, 7 e 4.
- 3 rotas, 0 grupos sem lugar, 0 encostos. Alimentador em 1 1/4" (o original tinha 3").
- Tronco: 13 trechos, no máximo 4 circuitos. Antes de 01/01/2027, QD-CIRC. levava 11.
- Textos a corrigir na prancha: "5400W" sobre o chuveiro (BANHO), "Ar 18000 btu" sobre a cadeira (JANTAR) e "600W" sobre a
  bancada (COZINHA).
- Queda de tensão: todos passam até 7,67 m de pé-direito (limite do circuito 3). Pé-direito real não informado.
- Falta o Arthur aprovar a prancha e informar proprietário, endereço, telefone, ART, nº do projeto e data da revisão.

### Quadro do AVA3 ENTREGUE (numeração diferente da ferramenta)

- 27.755 W, 17 circuitos. 3 e 4: ar 12000 na garagem. 6: ar 18000 no jantar. 7: ar 12000 na suíte.
- 10 e 12: tomadas de banheiro. 11 e 13: chuveiros. 14: máquina de lavar.
- 16: área verde, 1335 W em 2,5 mm² com 16 A. A conta não fecha (24 x 0,70 x 0,94 = 15,79 A): o certo é dividir em 2.
- 17: iluminação íntima, 660 W (não 760), 1,5 mm².
- Pranchas da referência: 01/04 residência (plotagem 1/3), detalhes (1/5) e implantação (1/12.5).

## Casa média

- 14 cômodos, 16 luzes a 0,0 mm. 0 grupos sem lugar e 3 cruzamentos de eletroduto, todos de ramal com tronco (tomada ou interruptor do outro
  lado do tronco).
- Rodar com `--duas-luzes SALA COZINHA`. O teste usa `saida/casa_media.dxf` sem a parte elétrica.

## Casa de 3 quartos

- 14 cômodos, áreas a até 6 % das escritas. TUEs em `casas/casa3q_tues.json` (BTU escolhidos pelo Claude).
- `--ligar "CORREDOR>SALA DE ESTAR@BANHEIRO" --ligar "SALA DE ESTAR>HALL DE ENTRADA"`
  e `--janela -240 -230 1690 1510 --escala 1:50 --carimbo casas/casa3q_carimbo.json`.
- 2 eletrodutos sobre a porta da lavanderia: a luminária fica encostada no giro. Falta o Arthur aprovar a prancha.

## 750 x 1095

- TUEs em `casas/planta750_tues.json`, escolhidas pelo Claude. Escala ainda não informada.

## Para fazer

- **Lote 8,50 x 25 m:** só há imagem. O Social tem 43,21 m² = 640 W e a ferramenta já faz 3 luzes ou mais.
- **casa_teste no `projeto_eletrico.py` antigo:** não salva por causa do rótulo "AR 12000 BTU". Pela ferramenta nova, sai como categoria D.
