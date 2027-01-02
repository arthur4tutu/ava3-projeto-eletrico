# Pontos: luz, tomada, interruptor, TUE, QD e jardim

Programa: `pontos_na_planta.py` (etapas 2, 3 e 5). Grava uma cópia do DXF.

## Previsão de cargas (NBR 5410)

- **Luz:** até 6 m² = 100 W; acima, 100 W + 60 W a cada 4 m² INTEIROS (24,375 m² = 100 + 4 × 60 = 340 W).
- **TUG, arredondando para cima:** 1 a cada 5 m de perímetro em área seca; 1 a cada 3,5 m em cozinha e serviço.
- **Banheiro:** no mínimo 1 TUG de 600 W junto ao lavatório. Não usa o perímetro.
- **Potência:** 600 W nas 3 primeiras TUGs de cada área molhada, 100 W nas outras.
- **Garagem** é área molhável: 1 TUG de 600 W.
- **Cômodo até 6 m²** (corredor): no mínimo 1 TUG de 100 W.

## Luminária

- No **cruzamento das diagonais**, de FACE INTERNA a face interna da parede, a **0,0 mm** do cruzamento. Nunca medir
  pelo eixo da parede (erra uns 4 cm).
- A diagonal vai de canto a canto, não sai do cômodo nem passa sobre parede. Vão de porta e fresta não contam.
- Cômodo reto ou em L: maior retângulo que cabe. Com parede inclinada: as 4 paredes principais (a mais comprida de
  cada lado), até onde elas se encontrariam.
- Lado sem parede (garagem, varanda): a diagonal vai até a PONTA das paredes laterais.
- **Mais de uma luz:** 1 para cada 300 W da NBR (340 W = 2; 640 W = 3). Também 2 quando o cômodo tem 7,5 m ou mais e 2,5
  vezes a largura, ou com `--duas-luzes NOME`.
  - Duas: ao meio no lado maior. Três ou mais: em fila ou em grade, o que deixar as partes mais perto do quadrado. Pode
    entrar uma a mais para fechar a grade (sala de 8,00 x 5,40 m: 2 x 2, com 160 W cada).
  - A soma é sempre a potência da NBR. Todas no mesmo circuito e na mesma letra.
- O Arthur confere no AutoCAD com LINE nas diagonais: o cruzamento cai no ponto de inserção do ADCE_LINCT. Elas
  ficam na layer "CONFERENCIA DIAGONAIS", que não imprime.

## Tomadas

- A 30 cm dos cantos, fora do giro das portas e a 25 cm ou mais dos interruptores.
- **Nunca atrás nem em cima de móvel**, nem dentro do armário. Conta a área do armário inteiro e o vão atrás dele.
- Quarto: as primeiras ao lado da cama (criado-mudo). Lado que já tem a TM-IT1P não ganha outra.
- Quarto cheio, nesta ordem: tomada MÉDIA na parede livre mais longe das outras; interruptor da porta vira TM-IT1P;
  tomada média ao lado da cama. Só então o aviso "sem lugar livre", e o Arthur decide.
- Banheiro: no meio da maior parede livre, ou média acima da bancada desenhada, a 60 cm ou mais do box.
- Cozinha com bancada desenhada: tomadas médias para a geladeira e acima da bancada, longe da cuba e do fogão.
- Máquina de lavar/secar: tomada média acima de cada uma. Tanque (retângulo com cuba) não é máquina.
- Tomadas amontoadas (menos de 35 cm, ou 2 pares a menos de 55 cm): refazer contando só o lado para onde a porta abre.
- Cômodo do QD: a mais de 1 m da passagem para a circulação, se houver outra parede.
- A NBR também pede 2 tomadas acima da bancada da pia (9.5.2.2.1) **[FALTA PROGRAMAR a conferência]**.

## Interruptores ("onde você botaria a mão ao entrar?")

- DENTRO do cômodo, na parede da porta, do lado do TRINCO, a 15 cm do batente.
- ENCOSTADO na face da parede, com o círculo todo para fora. A face tem de ter 25 cm ou mais (14 cm entre batente e
  armário). Nunca no vão, no giro da folha, sobre tomada ou dentro do armário.
- Se a parede depois do batente vira, usar a parede mais perto do trinco fora do giro.
- **Sala:** na porta da rua ou da varanda. **Cozinha e jantar:** na passagem de quem vem da sala. **Quarto e
  banheiro:** na porta do cômodo. **Garagem aberta:** parede lateral, na ponta do lado aberto, do lado da casa.
- Cômodo sem parede na passagem: ao lado do interruptor do vizinho. Passagem tapada por bancada não é entrada.

### Three-way (2 retornos viajantes)

- **Quarto e suíte:** porta (S1, recebe a fase) + cabeceira (S2).
- **Circulação com 2 entradas ou mais:** entrada que vem da sala + a mais longe. **Hall:** porta da rua + a mais longe.
- **Cômodo com porta para jardim ou quintal** (menos quarto): entrada principal (S1) + essa porta (S2).
- Cama desenhada pelo arquiteto manda. O programa a acha por um par de linhas paralelas de 1,80 a 2,20 m, a 0,75 a
  1,95 m uma da outra. O S2 fica 25 cm além da lateral da cama; com duas camas, no meio delas.
- Sem cama desenhada: parede cheia de 2,2 m ou mais, sem janela nem porta, a mais comprida e longe da porta; S2 a 1,0 m
  do meio dela. Não existe parede assim: interruptor simples na porta.
- O S2 do quarto é a **tomada com interruptor paralelo (ADCE_TM-IT1P)** e conta como 1 TUG de 100 W. Só vira paralelo
  simples se o símbolo (42 cm) não couber.
- Bola central com mais de 8 bocas: o S2 pode sair da outra luminária do cômodo.

### Letras de comando

Seguir o alfabeto, sem pular. O "l" é escrito **L maiúsculo**, porque na ROMANS ele é um risco. Uma letra por cômodo.

## TUEs

- **Lista do contratante manda:** `--tues lista.json` (`"chuveiros": "todos" | "nenhum" | [cômodos]` e
  `"tues": [{comodo, tipo, btu|W, V, qtd}]`). Exemplo: `casas/ava3_tues.json`.
- Sem lista: só chuveiro de 5400 W / 220 V em cada banheiro, com aviso.
- **Chuveiro:** na parede do braço desenhado, 25 a 60 cm ao lado. Sem desenho: na parede mais longe da porta, a 40 cm
  de vaso, pia e bancada. Com box desenhado, dentro dele.
- **Ar:** no meio do maior trecho livre de parede que dá para FORA, sem janela nem armário. O 2º a 1,5 m do 1º. Nunca
  com a condensadora na garagem. Rótulo "Ar 12000 btu".
- **Outras de 127 V:** tomada média ADCE_TM_2P.

## QD

- No **centro de cargas** (média das posições pesada pela potência, com as TUEs), na parede livre mais perto.
- Preferir circulação ou hall; sala, jantar ou cozinha só se a circulação ficar 1,5 m mais longe.
- Nunca: banheiro, parede que dá para banheiro, dentro de quarto, perto de pia, atrás de porta, atrás de móvel,
  parede com janela, sobre tomada ou interruptor.
- Atrás dele, no quarto vizinho, deve haver cama ou móvel, não parede livre.
- **Altura 1,50 m.** Embutido: corpo dentro da parede, aba na face.

## Área sem teto (jardim, área verde, quintal)

Não tem luz de teto, mas tem luz. Cada ponto vale **70 W**:

- **Arandela:** só no muro (parede cheia de 3 m ou mais, sem cômodo do outro lado), uma a cada 4 m, fora de janela.
- **Espeto:** em cada canto convexo, 40 cm para dentro. Não em canto de porta nem entre duas paredes da casa.
- **Balizador:** fileira no meio, no lado maior, um a cada 1,5 m, e mais um a 60 cm de cada porta para a área.
- **Comando:** interruptor de 3 seções DENTRO de casa, na porta do jardim ("-3- k,L,m"), encostado na parede. O
  paralelo da luz do cômodo fica logo à frente, encostado nele. São dois símbolos separados.

## Alturas

Tomada baixa 0,30 m; média 1,30 m; alta (220 V) 2,00 m; interruptor 1,30 m; QD 1,50 m; tartaruga 60 W no muro 2,50 m.
