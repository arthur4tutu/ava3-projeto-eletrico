# Eletrodutos e risquinhos

Programa: `eletrodutos.py` (etapa 6). Gabarito: a fiação do AVA3. Onde o AVA3 cruza linhas, vale a regra daqui.

## Tipos de linha (sempre SPLINE, nunca reta, menos a rede da rua)

| Linha | O que é | Por onde vai |
|---|---|---|
| **Azul contínua** | tronco | do QD, de luminária em luminária. Toca SÓ nas bolas |
| **Amarela** | ramal | da luminária aos pontos do cômodo, pelo teto, sem acompanhar o canto |
| **Amarela tracejada** | enterrado no jardim | das costas do interruptor k,L,m, pela CP, até os pontos |
| **Azul tracejada reta, 90°** | rede da rua | só no condomínio |

## Tronco

- **3 rotas do QD, por grupo de cômodos:** ÍNTIMO (quartos, suíte), MOLHADO (circulação, banheiros, cozinha, serviço) e
  SOCIAL (jantar, sala, garagem). De cômodo em cômodo pelo mais perto, sem pular de grupo.
- Casa com hall: as rotas seguem as PORTAS. Com hall de entrada: social = corredor, salas, hall e varanda; molhada =
  lavanderia, banheiro, garagem e cozinha; íntima = suíte, closet e quartos. Com hall interno: íntima = hall, quartos e
  banheiro; social = o resto. Cada circuito de luz ou TUG seca fica numa rota só.
- **Banheiro é fim de linha:** rota de outro cômodo não passa por ele.
- Cômodo com 2 luminárias ou mais: o tronco chega na mais perto do QD e segue de luz em luz, pela mais perto. Cada tomada e
  interruptor sai da luz mais perto dele. O trecho entre luzes leva também a fase do interruptor e, no paralelo, os
  2 viajantes quando os interruptores ficam em lados diferentes.
- Ramal não atravessa parede.
- Tronco vai pelo caminho mais direto: volta à toa conta contra.
- A curva é gravada pelos 4 pontos de controle, para o CAD desenhar exatamente a que foi conferida.
- **Cada eletroduto leva um pacote** de até 4 circuitos para um grupo de cômodos. Segue a rota enquanto o pacote couber; o
  cômodo que não couber ganha outro eletroduto, direto do QD, sem ocupar boca das caixas do caminho.
- **Chuveiros:** eletroduto só deles, do QD à caixa do banheiro; o 2º banheiro segue do 1º se for mais perto.
- Dois eletrodutos no mesmo trecho: "(1/2)" e "(2/2)" na tabela. O QD tem 10 bocas; passou disso, o programa para.
- Nenhum eletroduto sai da casa pelo lado de fora da parede.

## Portas e paredes

- **Tronco:** passa pelo vão da porta ou passagem e pode passar sobre o arco, **nunca sobre a folha**. Só atravessa
  parede (uma) quando não há porta entre os cômodos.
- **Ramal, risquinho e texto:** fora da porta inteira (arco, folha, batentes e dobradiças).
- `--ligar "A>B"` obriga um trecho; `--ligar "A>B@C"` faz ele passar pela porta entre A e C.

## Bocas

- **Luminária = caixa octogonal com 8 bocas FIXAS:** 4 em cruz e 4 em X. Uma boca por eletroduto, saindo reto.
- Ocupam as bocas na mesma ordem dos destinos, para não se cruzarem na saída.
- Passou de 8: mudar a rota ou usar outra caixa. Nunca estourar. Se não houver saída, uma tomada sai da TOMADA VIZINHA.
- O tracejado do jardim conta como boca. `--bocas "COZINHA=7"` deixa o traçado mais solto.
- **QD: 4 na frente, 4 atrás e 2 nas pontas.** Pelas pontas e por trás o eletroduto corre dentro da parede.

## Nada se cruza

- Nenhuma linha cruza outra, nem passa sobre símbolo, texto ou risquinhos.
- O eletroduto **encosta na borda do símbolo e para ali**: sem vão e sem entrar.
- Pontos a menos de 5 cm, ou interruptores a até 20 cm na mesma porta: um eletroduto só.
- Tomadas do mesmo cômodo a menos de 60 cm na mesma parede: a mais longe sai da mais perto, de ombro a ombro do
  triângulo. Até 45 cm, não repete os risquinhos.
- Nome de cômodo sobre eletroduto: quem anda é o NOME, para lugar livre do próprio cômodo, nunca sobre parede.
- Mesmo resultado a cada rodada: a ordem vem da posição, não da memória.
- Pesos do planejamento: cruzar eletroduto, porta ou símbolo = 8; passar sobre texto = 4; encostar = 1.

## Jardim

- O circuito do jardim vai na rota do cômodo onde está o interruptor k,L,m.
- Luminária -> interruptor: F + N + R (k,L,m) + T. Das costas dele sai o tracejado, atravessa a parede RETO e entra na
  **CP 70x70**, do lado de fora, junto da parede e a 1 cm ou mais do batente. Dela segue para os pontos.
- O trecho interruptor-CP não repete os risquinhos. O tracejado não passa sobre texto, porta nem casa.
- Risquinhos com nº e letra ("3m", "3L", "3k") e `#1,5` embaixo.

## Risquinhos

| Fio | Desenho |
|---|---|
| Fase | traço inteiro, de ponta a ponta |
| Neutro | traço com quebra em L em cima |
| Terra | traço com T na base |
| Retorno | meio-traço, com a letra de comando em cima |
| Paralelo (viajante) | meio-traço com bolinha em cima, em par |

- Nº do circuito em cima, bitola miúda embaixo. Vários circuitos: lado a lado, cada um com seu nº.
- Sempre RETOS e na horizontal, num **raminho curto** em espaço livre.
- O raminho sai da PONTA da base, a uns 65°, para fora, e encosta na curva. Não passa sobre símbolo nem outro grupo.
- O grupo fica a até 80 cm do eletroduto e no mesmo cômodo. Todo tronco tem grupo.
- O raminho não atravessa parede, a não ser que o próprio eletroduto corra por dentro dela (tronco que desce do QD).
- Os grupos de 4 circuitos escolhem o lugar primeiro.
- **Nunca em cima de parede nem fora da casa.** De preferência também fora de móvel, louça e planta do arquiteto; o raminho
  só passa de 60 cm se não houver lugar limpo mais perto. No jardim, até 1,30 m para não escrever em cima da folhagem.
- Texto de ponto também não fica sobre a parede nem do lado de fora do muro. Nota do arquiteto não é mexida.
- Three-way: Lum -> S1 = F + 2 viajantes; Lum -> S2 = 2 viajantes + retorno.
- Luz comandada do cômodo vizinho: o retorno vai no tronco ("1 e" com R).

## Textos dos pontos

- Luminária: nº e letra dentro do círculo, em cima; potência embaixo.
- Tomada: nº ciano FORA, junto da ponta do triângulo; potência miúda do lado livre.
- Interruptor: "-1- d", **colado na bolinha dele**. Escolhe o lugar antes de todos os outros textos e fica fixo; os outros é
  que saem da frente. Mais de 12 cm de folga entra no aviso. Duas seções: "d,e".
- Nome de cômodo: nunca sobre parede, de preferência sem móvel embaixo. Sem lugar, encolhe até a metade.
- Por último, com tudo desenhado, nome de cômodo, nº e potência saem de cima de móvel, louça e bancada, sem se afastar do
  símbolo deles. Rótulo de TUE ("5400W", "Ar 18000 btu") a mais de 60 cm do símbolo volta para perto. Nota do arquiteto
  não é mexida.
- Depois de tudo no lugar, cada texto volta para o lugar livre mais perto do dono.

## Ao rodar

- Usar a MESMA `--janela` do `pontos_na_planta.py`.
- Texto ROMANS é medido com a largura real (`caixa_texto_real`): a medida comum dá uns 40 % a menos.
- `rapido.c` acelera as contas com o gcc; sem ele o resultado é o mesmo, mais devagar.
