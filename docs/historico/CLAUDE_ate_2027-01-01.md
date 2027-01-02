# Regras do Projeto Elétrico

Projeto residencial (AVA3 — Arthur e Júllya). Siga estas regras em todo
cálculo, desenho e tabela. Não invente valores: se faltar dado, pergunte.

## Ordem de trabalho

1. Primeiro a CASA.
2. Depois o CONDOMÍNIO, como ETAPA SEPARADA.

## Método de dimensionamento (IFES)

Use SEMPRE a regra do curso, não o I_Z puro da NBR 5410:

    I_P < I_D < I_C

- I_P = corrente de projeto
- I_D = corrente nominal do disjuntor
- I_C = corrente corrigida (capacidade do fio ajustada por FCA e temperatura)

O disjuntor fica ENTRE a corrente de projeto e a corrente corrigida.

## Tabelas de referência

### Capacidade do fio I_0 (cobre, PVC, 2 condutores carregados, embutido)
- 1,5 mm²  → 17,5 A   (mínimo para iluminação)
- 2,5 mm²  → 24,0 A   (mínimo para tomadas/força)
- 4,0 mm²  → 32,0 A
- 6,0 mm²  → 41,0 A
- 10,0 mm² → 57,0 A

### FCA — Fator de Correção de Agrupamento (circuitos no mesmo eletroduto)
- 1 circuito → 1,00
- 2 → 0,80
- 3 → 0,70
- 4 → 0,65
- 5 → 0,60
- 6 → 0,57

### FCT — Fator de Correção de Temperatura (PVC)
- 30 °C → 1,00
- 35 °C → 0,94   (padrão adotado neste projeto, ES)
- 40 °C → 0,87

### Sequência de cálculo
1. I_P = Potência / Tensão          (ex.: chuveiro 5400/220 = 24,55 A)
2. Escolher a bitola e corrigir a capacidade do fio:
   I_C = I_0 × FCA × FCT
   (ex.: 2,5 mm², FCA 0,60, FCT 0,94 → 24 × 0,60 × 0,94 = 13,53 A)
3. Disjuntor I_D: menor valor comercial que proteja o circuito, com
   I_P < I_D < I_C
4. Validação: se não existir I_D comercial entre I_P e I_C, suba a bitola
   e recalcule I_C. NÃO recorrer a disjuntor abaixo de 10A em TUG/iluminação.

### FCA adotado neste projeto
- Padrão: 0,70 (3 circuitos por eletroduto)
- Banheiros / trechos muito agrupados: 0,60 (5 circuitos)
- FCT: 0,94 (35 °C) em todos

## Bitolas e circuitos já definidos

- Chuveiro (5400W): fio 10 mm², disjuntor 32A (2P).
  Com 6 mm² a capacidade corrigida fica abaixo do disjuntor de 32A, por isso
  sobe para 10 mm² (ex. FCA 0,60: 57×0,60×0,94 = 32,1A → 24,55 < 32 < 32,1).
  O quadro do AVA3 também usa 2#10 no chuveiro.
- Circuito 14 — Máquina de lavar (600W): classificar como TUE (não TUG),
  circuito exclusivo para o motor.
- Circuito 16 — Área verde (iluminação, 1335 W): no AVA3 entregue ficou 2,5 mm²
  com disjuntor de 16 A, mas a conta não fecha (24 × 0,70 × 0,94 = 15,79 A < 16 A).
  FORMA CERTA (Arthur, 11/12/2026: "o certo seria dividir e deixar iluminação 1,5 mm";
  o 2,5 foi atalho da época): dividir em 2 circuitos abaixo de 1270 W e usar 1,5 mm²,
  subindo a bitola só se I_C não passar. Vale para todo jardim na ferramenta.
- Circuito 17 — Iluminação área íntima (quartos, banheiros, circulação):
  carga total 660W (não 760W), fio 1,5 mm².
- Circuitos 10 e 12 — Tomadas de banheiro (600W cada): fio 2,5 mm²,
  disjuntor 10A curva C, FCA 0,60. Conferência: 4,72A < 10A < 13,53A.

## Ar-condicionados

- Circuito 6: Sala de Jantar — 18000 BTU / 2570W (máquina pesada).
- Circuitos 3 e 4: Garagem — 12000 BTU / 1690W cada.
- Circuito 7: Suíte — 12000 BTU / 1690W.

## Diagrama unifilar e infraestrutura

- Alimentador de cada casa (ramal até o quadro): 3 Fases + 1 Neutro + 1 Terra
  (AVA3, trifásico). Circuitos de 220V (chuveiro, ar) entre duas fases e de
  127V (iluminação, TUG) entre fase e neutro.
- Iluminação do condomínio (rua): SEM fio de retorno. Acendimento automático
  por fotocélula no quadro da administração. Levar apenas 1 Fase + 1 Neutro
  + 1 Terra de tartaruga em tartaruga e pelos balizadores.

## Quadro da administração (condomínio) — 4550W

- Iluminação: 800W
- TUGs de jardim: 1200W
- Motor do portão: 750W
- Interfone / CFTV: 300W
- Bomba da cisterna: 1500W

## Padrão das tabelas no CAD

- Nada de texto genérico automático ("Tomada Micro-ondas", "Fogão", etc.).
- Usar a localização exata de cada circuito, lida dos eletrodutos nas pranchas.

## Fiação / eletrodutos — seguir LITERALMENTE o padrão do AVA3

O gabarito é a fiação REAL do AVA3. Antes de desenhar, estude (só leitura,
numa cópia) como o AVA3 desenha eletrodutos, risquinhos e numeração, e copie
esse padrão exatamente. No AVA3 JÁ ENTREGUE o FCA é fixo (ver circuitos):
desenhe os eletrodutos para representação, não recalcule FCA pelo traçado.
Nos projetos novos da ferramenta, o FCA é conferido pelo traçado, como no
caderno do Arthur (ver "Caderno do Arthur" > "FCA pelo traçado").

### Traçado — 3 tipos de linha, cada uma com função própria

TODO eletroduto interno é desenhado em SPLINE curvo (comando SPL), nunca
reto/rígido — azul e amarelo.

1. Eletroduto principal — AZUL CONTÍNUA (o "tronco"/"ônibus"):
   - Sai do QDC e passa de luminária-hub em luminária-hub (ENCADEADO), em
     spline curvo. Cada luminária é uma Caixa de Passagem / HUB.
   - Carrega o "pacote" de circuitos do setor. Em cada hub, os circuitos
     daquele cômodo DESCEM (ramificam) e os demais SEGUEM no tronco — como um
     ônibus que deixa passageiros em cada parada. O nº de risquinhos DIMINUI
     a cada hub.
   - OBRIGATÓRIO marcar o agrupamento de risquinhos (F/N/T de cada circuito
     que carrega), nºs em cima e bitolas embaixo. NUNCA fica vazia.
   - Toca SOMENTE nas bolas (luminárias). NÃO cruza nem encosta nas linhas
     amarelas, nos risquinhos ou em outros pontos.

2. Ramificação local — AMARELA EM ARCO (as "ruas"):
   - Sai da luminária-hub e desce até tomadas (TUG/TUE) e interruptores do
     próprio cômodo, em spline curvo. Cruza o vazio do cômodo pelo teto —
     NÃO acompanha o canto. Carrega MENOS fios que a azul.

3. Eletroduto subterrâneo — AZUL TRACEJADA (externo/condomínio):
   - Fiação enterrada no piso da rua. Liga o Centro de Medição (relógio) às
     Caixas de Passagem (CP) e ao quadro de cada casa.
   - Retas, com quinas de 90°, acompanhando paredes e ruas.

### Posição da luminária (macete do Arthur, 10/12/2026)
- A luminária fica no CENTRO do cômodo: cruzar as duas diagonais do cômodo
  (ou do retângulo principal, se for em L) e pôr a bola no cruzamento.
  As diagonais vão de FACE INTERNA a face interna da parede (não do eixo); o
  cruzamento das linhas da luminária fica EXATAMENTE no cruzamento das diagonais.
  O programa calcula isso sozinho (casa.py); "fixa": true no JSON desliga.
- Lado SEM parede (frente da garagem, varanda): a diagonal vai até a PONTA das
  paredes laterais, que no desenho passam meia parede (7,5 cm) além do eixo.
- Conferência do Arthur no AutoCAD: LINE de canto a canto (face interna) nas
  duas diagonais; o cruzamento tem de cair exatamente no ponto onde a linha
  horizontal e a vertical do ADCE_LINCT se encontram (ponto de inserção).
- Erros já cometidos (não repetir): medir pelo EIXO da parede (luz ~4 cm fora);
  parar a diagonal no eixo no lado aberto (luz ~4 cm fora nas garagens/varanda).
- Cômodo com 2 luminárias (ex.: cozinha): dividir o cômodo ao meio por uma
  linha imaginária no lado maior e centralizar cada luminária na sua metade.

### Limite da caixa de passagem (bola no teto)
- Cada bola = caixa de passagem real com NO MÁXIMO 8 bocas de eletroduto.
- As 8 bocas são FIXAS, como na caixa octogonal real (ensinado pelo Arthur em
  30/10/2026): 4 em CRUZ (cima, baixo, direita, esquerda) e 4 no X entre elas
  (45°, 135°, 225°, 315°). Cada eletroduto entra/sai por UMA boca, reto (radial).
  Dois eletrodutos NUNCA saem do mesmo ponto nem da mesma boca.
- Os eletrodutos ocupam as bocas na MESMA ORDEM em que estão os seus destinos em
  volta da caixa — assim nenhum cruza o outro na saída.
- NENHUMA linha cruza outra (azul x azul, azul x amarelo, amarelo x amarelo).
- Nada passa sobre o arco/folha das portas: eletroduto, risquinho, nome do
  cômodo ou qualquer texto.
- Antes de ligar mais um eletroduto numa bola, contar quantos já chegam.
- Se fosse passar de 8: replanejar — mudar a rota do tronco (passar por outra
  bola) ou usar outra caixa de passagem no teto que ainda não atingiu 8.
  É questão de planejamento; nenhuma bola pode estourar 8.

### Risquinhos (condutores no eletroduto)
- Fase (F): traço reto cruzando o eletroduto de ponta a ponta.
- Neutro (N): traço cruzando com uma quebra (L) na ponta de cima.
- Terra (T): traço cruzando com um tracinho horizontal em "T" na base.
- Retorno (R): meio-traço — vai só até a metade da linha e para.
- Nº do circuito: solto, logo ACIMA do agrupamento (ex.: 8, 9).
- Bitola: miúda, logo ABAIXO dos risquinhos (ex.: #2,5).
- Vários circuitos no mesmo trecho: risquinhos agrupados lado a lado, cada um
  com seu número em cima (ex.: "1 2 3 4 15", com "#2,5" embaixo de cada).
- Os risquinhos e os textos (nº e bitola) ficam sempre RETOS e legíveis
  (na horizontal), NUNCA inclinados acompanhando a curva do spline. O
  eletroduto é curvo, mas o bloco de informação fica em pé e alinhado.
- NENHUMA linha (spline) pode cruzar ou passar por cima de um bloco de
  risquinhos nem do texto. Cada bloco fica num RAMINHO CURTO reto, próprio,
  em ESPAÇO LIVRE ao lado do eletroduto. Se um spline fosse cruzar o bloco,
  reposicione o bloco para um espaço vazio e desvie a curva por fora dele.
- Encaixe do raminho (revisão do Arthur, 10/12/2026, igual ao AVA3): o raminho
  sai da PONTA da base do grupo, INCLINADO cerca de 65° com a horizontal, para
  FORA da base (dobra clara), e encosta no próprio eletroduto. Nunca quase
  deitado, parecendo continuação torta da base.
- O grupo fica PERTO do eletroduto que ele descreve (no máximo 80 cm) e no
  MESMO CÔMODO do trecho: o raminho não atravessa parede (só pode sair da parede
  quando o próprio eletroduto corre por dentro dela, como o tronco que desce do
  QD). Tronco sem grupo por perto parece "fio sem uso".
- Letras de comando: seguir o alfabeto na ordem (a, b, c...), sem pular nenhuma,
  inclusive o "l". Conferir no zoom: na fonte ROMANS o "l" é um risco só.

### Retorno (comando de luz)
- Sai do interruptor na parede, sobe pelo eletroduto amarelo até a luminária.
- A letra de comando (a, b, c, d...) fica EM CIMA da linha do retorno
  (logo acima do meio-traço), nunca embaixo nem deslocada pra lateral.

### Numeração nos pontos
- Luminária (círculo): nº do circuito DENTRO do círculo, fatia de cima;
  letra de comando na fatia do meio/baixo; potência embaixo (ex.: 100W).
- Tomada (triângulo): nº do circuito (ciano) flutuando FORA, encostado na
  ponta superior/lateral do triângulo; potência miúda embaixo (ex.: 600w).

### Conexão dos eletrodutos
- Todo eletroduto deve ENCOSTAR exatamente na borda do símbolo e PARAR ali:
  borda do círculo da luminária, vértice da tomada, borda do interruptor/QD.
- NÃO ultrapassar: a linha não pode entrar/penetrar dentro do símbolo nem
  passar reto por ele. Encostar na borda e parar — sem vão e sem invasão.
- Calcular o ponto final pela posição de inserção + geometria real do bloco
  (não aproximar). Nenhuma ponta solta.
- Interruptor: fica com a ponta ENCOSTADA na face da parede, não metade
  dentro da parede.
- Depois de desenhar, verificar cada eletroduto: distância da ponta à borda
  do símbolo = zero, e nenhuma sobra para dentro.

### Antissobreposição (erros a evitar — vistos no 1º teste)
- Texto nunca em cima de texto, nem número sobre número.
- Afastar nº e bitola o suficiente para ler cada um isolado.
- Fios não devem formar emaranhado ilegível; curvas suaves e separadas.

## Segurança ao mexer no .dwg

- Existe BACKUP_AVA3.dwg em C:\CAD. Antes de qualquer alteração no desenho,
  avisar o que vai mudar.
- Em dúvida sobre um valor, perguntar — não preencher por conta própria.

## Complementos do AVA3

### Condomínio
- 4 casas idênticas (A, B, C, D) + Quadro da Administração (4550W).
- Rede subterrânea e CGM atendem a soma de tudo (sem fator de demanda — ver
  "Norma EDP ES").
- QDL-6A na área externa (JARDIM/POMAR / QUINTAL): alimenta TUGs de serviço, tartarugas e balizadores.

### Alturas de instalação
- QDC: h = 1,50 m
- Luminária tartaruga 60W (muros externos): h = 2,50 m

### Caixas externas (legenda)
- CA.5: alvenaria 50x50x50 cm, tampa de ferro
- CA.8: alvenaria 80x80x60 cm, tampa de concreto
- CP-10: piso 10x10x6 cm, alumínio
- Caixa de aterramento: quadrado com X (no Centro de Medição)
- CP: caixa de passagem 70x70 cm de alvenaria no piso (legenda da AVA2, do
  professor e do AVA3; bloco `ADCE_CP-ALV-70x70`). É outra caixa — não confundir
  com a CP-10.
- Rota dos eletrodutos de piso guiada pelas cotas do terreno (verde).

### Quadro de cargas
- AVA3 é TRIFÁSICO: colunas A, B e C.
- Circuito 220V entra dividido entre duas fases.
- Conferir: soma A + B + C deve fechar com o total da tabela.

### Curvas de disjuntor
- Curva B: iluminação e TUGs secas (sala, quartos).
- Curva C: motores (máquina de lavar, bomba), ar-condicionado e banheiros.

### Three-way (quartos: porta + cabeceira; circulação)
- 2 retornos viajantes entre interruptores: dois meio-risquinhos com a mesma letra de comando.
- Fase só até o 1º interruptor; retorno final do 2º interruptor até a luminária.
- Linha amarela sai da luminária: trecho Lum→S1 = F + 2 viajantes; trecho Lum→S2 = 2 viajantes + retorno.

### Layers e carimbo
- Manter elementos separados por layer (ex.: PONTOS EXTERNOS). Não desenhar fora da layer certa.
- Carimbo IFES Campus Vitória, Técnico em Eletrotécnica, com campo ART, em toda folha.
- ESCALA: INDICADAS = cada desenho da prancha mostra sua própria escala.

### Decisões do Arthur (30/10/2026)
- Curva C também nas TUGs de cozinha e área de serviço (áreas molhadas).
  Curva B fica só para iluminação e TUGs secas (sala, quartos, circulação).
- Escala: o Arthur informa a escala de cada desenho (normalmente 1:25 ou 1:50).
  NUNCA escolher sozinho; enquanto não for informada, mostrar "ESC. ?????".
  Quadro de cargas e unifilar: SEM ESCALA.
- Three-way: S1 na porta (recebe a fase), S2 na cabeceira (quartos) ou na
  outra porta, lado do trinco (circulação). Se a bola central passar de 8
  bocas, o interruptor do MESMO comando pode sair da outra luminária do cômodo
  (o trecho entre as luminárias leva os 2 viajantes).

### Pendências (perguntar antes de usar)
- casa_teste (16,3 kW): pela EDP seria T1 trifásico — decidir depois.

### Pendências resolvidas (01/11/2026)
- I_C: resolvido. A correção do professor na AVA2 (I' = I_P / (FCA × FCT)) dá a
  mesma bitola; manter I_C = I0 × FCA × FCT na tabela.
- Revisão: o carimbo fica 01; o "3" é só do nome do arquivo.

## Padrão do Arthur — aprendido do AVA3 real (30/10/2026)

O Arthur pediu: trabalhar MESCLANDO o que já sabemos com o padrão dele, sendo
o MAIS FIEL POSSÍVEL a ele, muito bem feito e SEM POLUIÇÃO VISUAL. Os símbolos
dele têm preferência sobre os meus. As regras de traçado deste arquivo (8 bocas
fixas, nada cruzando, nada sobre porta) continuam valendo — no AVA3 original há
trechos que não as seguem; nisso o Arthur prefere o nosso jeito.

Referência: `referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf` (DXF 2018, SOMENTE
LEITURA — nunca alterar). Pranchas: 01/04 residência (planta + quadro + unifilar
+ trifilar + legenda + carimbo, plotagem 1/3); detalhes (1/5); implantação do
condomínio com as casas 1A–6A / 1B–6B e rede externa (1/12.5).

### Símbolos: usar os blocos ADCE ORIGINAIS (importar do AVA3)
- `ADCE_TB_2P` tomada baixa (triângulo de cantos arredondados, vazio) — esc. 81
- `ADCE_TM_2P` tomada média (meio preenchido + linha no eixo) — esc. 81
- `ADCE_TA_2PT` tomada alta 220 V (triângulo + círculo, preenchido) — esc. 81
- `ADCE_TM-IT1/2/3` tomada com interruptor de 1/2/3 seções — esc. 81
- `ADCE_INTS1` interruptor (círculo r 0,064 encostado na parede) — esc. 81
  - interruptor PARALELO = o mesmo círculo PREENCHIDO (bolinha cheia ●)
  - duas seções (1 paralelo + 1 simples) = círculo com a metade de baixo cheia
- `ADCE_LINCT` ponto de luz: círculo r 0,25 + linha horizontal no meio + linha
  vertical na metade de cima → "nº | letra" em cima, potência embaixo — esc. 71,144
- `Adce_QDG-E` quadro de distribuição — esc. 54
- `ADCE_CP-ALV-70x70` caixa de passagem 70x70 de alvenaria no piso — esc. 32,4
- `ADCE_CXINTER` caixa para interfone — esc. 54
- `ADCE_FIOLG` legenda dos fios.

### Fios (risquinhos) no padrão do Arthur
- Fase, Neutro, Retorno, Terra como já descrito acima.
- PARALELO (retorno viajante do three-way): meio-traço com uma BOLINHA em cima
  (r ≈ 0,06 da altura do traço, logo acima da ponta), em PAR próximo — não é o
  mesmo símbolo do retorno.

### Alturas (texto da legenda do AVA3)
- Tomada de uso geral baixa: 0,30 m · média: 1,30 m · uso específico alta: 2,00 m, 220 V
- Interruptores (uma seção, paralelo, duas seções): 1,30 m
- Quadro de distribuição geral embutido: 1,50 m (decisão do Arthur; a legenda
  do AVA3 e a das provas dizem 1,30 m — não usar 1,30).

### Layers, cores e textos (como no AVA3)
- ELETRODUTOS cor 51 (ramal amarelo); tronco azul por entidade; SOMENTE_TUBULACAO
  cor 5 DASHED = eletroduto no chão; PONTOS ELÉTRICOS 140; QUADROS_E_CAIXAS 4;
  PONTOS EXTERNOS 6; LEGENDA 7; ELTEX00 2 (quadro de cargas).
- Nome do cômodo: layer TEXTO, estilo ROMANS, cor 20 (laranja), altura 18.
  Área total da casa (ex.: "126 m2"): altura 36, cor 20.
- TEXTO ELETRICO (cor 152): nº da tomada 9,64; potência 4,03; nº do grupo 5,75;
  bitola ≈ 2,5–3,0; textos da luminária 5,4 (cor da layer); rótulo de TUE
  ("5400W", "Ar 12000 btu") 10,5.

### Legenda (frases do Arthur)
"Tomada de uso geral baixa, a 0.30m do piso acabado." · "Tomada de uso geral
média, a 1.30m do piso acabado." · "Tomada de uso específico alta, a 2.00m do
piso acabado, 220 V" · "Tomada com interruptor de uma/duas/três seções média, a
1.30m" · "Tomada com interruptor paralelo média, a 1.30m" · "Interruptor de uma
seção, a 1.30m do piso acabado." · "Interruptor paralelo de uma seção, a 1.30m"
· "Interruptor de duas seções, 1 paralelo 1 simples, a 1.30m" · "Ponto de luz no
teto." · "Caixa para interfone." · "Caixa de passagem 70x70cm de alvenaria no
piso." · "Eletroduto embutido na alvenaria" · "Eletroduto embutido no chão" ·
"Quadro de distribuição geral embutido, a 1.30m do piso acabado." · "Fios: Fase
Neutro Retorno Terra Paralelo." · "Arandela externa parede" · "Balizador de Piso
embutido" · "Projetor/espeto de jardim". Só listar na legenda o que o desenho usa.

### Prancha e carimbo do Arthur
- Prancha A1 com: planta, QUADRO DE CARGAS, DIAGRAMA UNIFILAR e DIAGRAMA
  TRIFILAR (quadro "QDLF - APT"), legenda no canto superior direito.
- Carimbo: tabela de REVISÕES (Revisão nº / Descrição / Data / Autoria, ex.
  "REV-0 · ENTREGA DE PROJETO"), "PROJETO ELÉTRICO", OBRA, ENDEREÇO COMERCIAL,
  PROPRIETÁRIO, AUTOR DO PROJETO (com CREA), RESPONSÁVEL TÉCNICO, CARIMBOS,
  OBSERVAÇÕES ("O projeto só poderá ser modificado com autorização do
  profissional." / "Cotas centímetros" / "ART nº ..."), TÍTULO, ESCALA
  (INDICADAS), DATA, NÚMERO DO PROJETO, TIPO DE FOLHA (A1), PRANCHA (nn/nn),
  logo IFES Campus Vitória · Técnico em Eletrotécnica. Dados desconhecidos ficam
  "?????" — nunca inventar.

### Sem poluição visual
- Nada sobre nada: texto, risquinho, eletroduto, símbolo e porta separados.
- Só o necessário na prancha; legenda só com os símbolos usados.

## Regras das provas e do professor (aprovadas pelo Arthur em 01/11/2026)

Tiradas das provas AVA1/AVA2, da atividade de three-way e do projeto pronto do
professor (Ralf Majevski Santos). O que conflita com este arquivo foi descartado.

### Previsão de cargas (NBR 5410)
- Iluminação: área ≤ 6 m² → 100 W; acima, 100 W nos primeiros 6 m² + 60 W a
  cada 4 m² INTEIROS (ex.: 24,375 m² → 6+4+4+4+4 → 100+4×60 = 340 W).
- TUG pelo perímetro (arredondar para cima): 1 a cada 5 m nas áreas secas;
  1 a cada 3,5 m na cozinha e na área de serviço.
- Banheiro: no mínimo 1 TUG de 600 W junto ao lavatório (o banheiro NÃO usa a
  regra do perímetro).
- 600 W nos 3 primeiros pontos de TUG em banheiro, cozinha e área de serviço;
  os demais pontos, 100 W.
- Cômodo com área ≤ 6 m² (ex.: corredor): no mínimo 1 TUG de 100 W.

### Condutores e memorial de cálculo
- Neutro e terra de cada circuito com a MESMA bitola da fase.
- A tabela (quadro de cargas) tem de bater com o memorial de cálculo: a
  bitola calculada é a que vai na tabela.
- Mostrar o cálculo de TODOS os circuitos no memorial (correção do professor:
  "E o resto?").
- Na tabela, a correção aparece como I_C = I0 × FCA × FCT. Não mostrar a forma
  I' = I_P / (FCA × FCT).

### Queda de tensão (circuitos de 2 condutores, 127 V ou 220 V)
    ΔV  = 2 × I × L × (R × cos φ + X × sen φ)     R e X em Ω/km, L em km
    ΔV% = ΔV × 100 / V                            V = 127 ou 220
- Limite: 4%. cos φ = 0,90; sen φ = 0,44.
- Só usar √3 no lugar de 2 se algum dia o projeto for trifásico.

### Notas da prancha (projeto do professor)
- "Eletrodutos não cotados serão de ø20 mm."
- "Condutores não cotados serão de 2,5 mm²."
- "Tomadas não cotadas serão de 100 W."
- Eletroduto no piso (entrada/medidor): ø25 PVC rígido.
- "Fiação de entrada: ver diagrama unifilar e quadro de cargas."
- Na planta, só escrever o diâmetro do eletroduto quando ele for diferente do
  padrão (ex.: "ø25" nos troncos que saem do QDLF).

### Interruptores
- Interruptor de duas seções: as duas letras de comando ao lado (ex.: "d,e");
  paralelo de duas seções marcado "2x" (como na legenda do professor).
- Interruptor com o nº do circuito no formato "-1-" e a letra de comando ao lado.

### Legenda (símbolos a mais do professor)
- "Eletroduto que desce."
- "Aterramento."
- Só entram na legenda se o desenho usar.

### Tabelas da NBR 5410 usadas no curso
- Tab. 36: capacidade de condução de corrente (I0).
- Tab. 40: fator de correção de temperatura (FCT; 35 °C = 0,94).
- Tab. 42: fator de correção de agrupamento (FCA).
- Tab. 47: seções mínimas / dados que a questão não fornecer.

## Norma EDP ES (PT.DT.PDN.00061 v12)

### Categoria de atendimento pela CARGA INSTALADA (rede 127/220 V)
| Categoria | Carga instalada | Disjuntor do padrão | Entrada | Terra (cobre nu) |
|---|---|---|---|---|
| U (monofásico) | até 9 kW | 63 A unipolar | 16 mm² | 10 mm² |
| D (bifásico) | até 15 kW | 63 A bipolar | 16 mm² | 10 mm² |
| T1 (trifásico) | até 26 kW | 63 A tripolar | 16 mm² | 10 mm² |
| T2 (trifásico) | 26 a 34 kW | 80 A tripolar | 25 mm² | 16 mm² |
| T3 (trifásico) | 34 a 41 kW | 100 A tripolar | 35 mm² | não informado |

- O padrão de entrada é dimensionado pela CARGA INSTALADA. NÃO aplicar fator
  de demanda.
- Terra do padrão de entrada: pela tabela acima, conforme a categoria.
- Condomínio horizontal: cada casa é uma unidade consumidora individual, com o
  seu próprio padrão de entrada; a administração é outra unidade consumidora.
- Queda de tensão: monofásico 2×, trifásico √3 (confirmado pela EDP). Manter
  cos φ = 0,90 do curso.
- AVA3: carga instalada 27.755 W (uma casa) → T2: disjuntor 80 A tripolar,
  condutor 25 mm², terra 16 mm². I = 27.755 / (√3 × 220) = 72,8 A > 63 A.
  Validação (FCA 1,00, FCT 0,94, 3 condutores carregados): 25 mm² →
  I_C = 89 × 0,94 = 83,7 A → 72,8 < 80 < 83,7 OK; 16 mm² não atende
  (68 × 0,94 = 63,9 A). Revisão aplicada em `referencia/AVA3_revisado.dxf`
  (01/11/2026); o original continua intacto.

## Leitura de planta do arquiteto (importar_planta.py, 10/12/2026)

Tecnologia do Arthur + Claude: lê o DXF do arquiteto (SÓ LEITURA, nunca altera o
arquivo dele) e descobre cômodos, áreas, perímetros, portas e janelas.
- Paredes pela layer (PAREDE/WALL/ALVENARIA...; ou --layer-paredes). Portas pelos
  arcos de 55 a 125 cm; janelas pelas layers de esquadria/peitoril.
- Funciona com parede inclinada e planta aberta. Nome em 2 linhas ("BANHEIRO" /
  "SUÍTE") vira um nome só. Divisa sem porta segue a LINHA DA PAREDE (da ponta da
  parede até a parede da frente, até 3,50 m) e só é usada quando separa dois nomes
  (correção do Arthur: sala/jantar e jantar/cozinha estavam invadindo um ao outro).
  Também liga ponta a ponta de parede (até 1,20 m), como na porta do banho do
  AVA3 que não tem arco; o corte mais curto vale primeiro (correção do Arthur:
  a circulação tinha engolido o banheiro).
  Só se não houver parede para seguir, corta reto no meio entre os nomes
  ("dividido sem parede" — conferir com o Arthur).
- Miolo de parede desenhada só com o contorno não conta como cômodo; perímetro
  fecha as fendas finas (ponta de parede entrando no cômodo).
- Testado: casa_media.dxf (14 de 14 cômodos certos) e a planta real do AVA3
  (10 cômodos, conferidos pelo Arthur em 10/12/2026).
- Gera a previsão de cargas da NBR 5410 por cômodo (regras deste arquivo).
- Sempre conferir a figura _planta.png antes de usar os números.
- 1ª PLANTA DE FORA (22/12/2026, casa de 3 quartos de um site, DXF em mm e em inglês): 14 cômodos, áreas
  a até 6 % das escritas pelo arquiteto. Ensinou ao programa:
  - nomes em inglês viram português (BEDROOM 2 = QUARTO 2, PRIMARY BATH = BANHEIRO SUÍTE...);
  - portão (linha de 2 a 7 m da layer de portas, com as duas pontas na parede) fecha a garagem;
  - varanda/calçada com contorno próprio (layer PAVE, DECK, VARANDA...) usa esse contorno;
  - espaço aberto: corta onde as áreas batem com a medida escrita embaixo do nome ("5,24 x 5,08 m" ou
    "26,6 m²"); sem medida escrita, corta no meio, como antes;
  - DIVISA PELA PAREDE (Arthur, 22/12/2026: "eu cortaria exatamente na metade após a parede do banheiro
    terminar"): perto do corte pela área (até 40 cm), a divisa vai para a linha da parede que termina ali
    ou para a METADE do que sobra entre o fim dessa parede e a parede da frente. Casa de 3 quartos:
    estar | jantar na metade (2,17 m de cada lado) e cozinha na linha da parede do banheiro;
  - a listagem mostra a área lida x a escrita, para conferir.
  Conferido: AVA3 e casa média continuam com o mesmo resultado de antes.
  O DXF dessa casa é de terceiros: não colocar no repositório.
- PONTOS NA PLANTA DE FORA (22/12/2026, casa de 3 quartos; lista em casas/casa3q_tues.json). O Arthur aceitou a
  divisa das salas ("o sofá era a mesa que eu achei") e deixou o Claude escolher os BTU: 12000 na suíte e nos
  quartos 2 e 3, 18000 na sala de estar. Pediu também: "sempre me corrija se você tiver 100% de certeza e me
  explica o porquê". Total 29.360 W = T2; 19 circuitos (A 9820 / B 9845 / C 9695). Ensinou ao programa:
  - móvel/louça desenhado como retângulo simples é reconhecido pelo tamanho e posição: box/banheira (o chuveiro
    vai dentro dele), bancada do lavatório (TUG de 600 W MÉDIA acima dela, a 60 cm ou mais do box), máquina de
    lavar/secar (tomada média acima de cada uma) e criado-mudo (tomada média acima dele, cabeceira inclusive);
  - hall com porta da rua: three-way entre a PORTA DA RUA e a porta mais longe;
  - espaço aberto: a divisa conta como passagem; passagem tapada por bancada não é entrada (o programa avisa);
    cômodo sem parede na passagem (jantar) acende num interruptor ao lado do interruptor do vizinho;
  - tomadas amontoadas (menos de 35 cm, ou 2 pares a menos de 55 cm): refaz contando só o lado para onde a
    porta abre e sem os móveis do cômodo vizinho;
  - ar em pedaço curto de parede (ao lado da janela) quando não há outro; nunca com a condensadora na garagem;
  - nomes traduzidos na CÓPIA e afastados da luminária (planta em português: não mexe nos nomes).
  Conferido: AVA3 e casa média com os mesmos pontos e textos de antes.
- ELETRODUTOS NA PLANTA DE FORA (22/12/2026, mesma casa; o Arthur: "pode deixar a cozinha assim mesmo").
  - Letra "l" de comando sai como L MAIÚSCULO: o "l" da ROMANS é um risco e sumia ao lado da linha da
    luminária (Arthur: "Quarto 2 não tem letra na lâmpada"). Continua sem pular letra.
  - Planta em mm ou m: a ferramenta trabalha numa CÓPIA em cm (cotas também em cm).
  - Casa com HALL DE ENTRADA: as 3 rotas seguem as PORTAS (gravado em cada ponto como "zona"): social = corredor,
    salas, hall, varanda; molhada = lavanderia, banheiro, garagem (porta para a lavanderia), cozinha; íntima =
    suíte, closet, quartos. Cada circuito de luz/tomada seca fica dentro de UMA rota. O custo do trecho conta
    porta, ramal e luminária no caminho.
  - Cômodo com 2 luminárias: o tronco chega na mais perto do QD e cada tomada sai da luminária mais perto.
  - Luz comandada do cômodo vizinho (jantar): o retorno vai no tronco ("1 e" com R).
  - Nomes no padrão do AVA3 (layer TEXTO, ROMANS, cor 20, 18); as medidas do arquiteto não vão para a cópia;
    nome sem lugar encolhe até a metade. Divisas do espaço aberto ficam gravadas (layer CONFERENCIA DIVISAS).
  - O conferidor só via porta na layer "Portas": agora vale PORTA/DOOR, e ele também acusa nome sobre risquinho.
  - Resultado: 0 eletroduto x eletroduto, 0 grupo sem lugar, 2 eletrodutos sobre porta, os dois na lavanderia (a
    luminária do centro fica encostada no giro da porta da garagem). Fases A 9780 / B 9845 / C 9735. ~5 min.
- ELETRODUTO PELA PORTA (Arthur, 22/12/2026, desenho em vermelho na casa de 3 quartos: "prefiro que invés de
  passar pela parede use as portas para passar os eletrodutos, evitando ao máximo atravessar paredes"):
  - com porta ou passagem entre os dois cômodos, o TRONCO passa pelo vão; só atravessa parede (uma) quando não há
    porta entre eles. A árvore também prefere vizinhos com porta (cozinha sai da lavanderia, não da garagem).
  - pode passar pelo vão e pelo arco da porta; NUNCA sobre a folha. Vale no lugar do antigo "nada sobre porta"
    só para o tronco; ramal, risquinho e texto continuam fora da porta.
  - `--ligar "A>B"` obriga um trecho e `--ligar "A>B@C"` faz ele passar pela porta entre A e C. Casa de 3 quartos:
    `--ligar "CORREDOR>SALA DE ESTAR@BANHEIRO" --ligar "SALA DE ESTAR>HALL DE ENTRADA"`.
  - nome de cômodo não fica sobre parede. rapido.c: as contas de distância em C (sem gcc, numpy; mesmo
    resultado): casa de 3 quartos de 10 min para ~2 min, AVA3 ~1 min. AVA3 com o mesmo traçado.
- ENTRADA NA PLANTA DE FORA (22/12/2026, mesma casa): 29.360 W = T2, 77,05 < 80 < 83,66, 4x#25t(16), eletroduto
  1 1/4"; 19 circuitos em 15 costelas (A 9780 / B 9845 / C 9735). O lugar reservado e a figura do unifilar crescem
  com o nº de circuitos (era fixo para os 17 do AVA3); as figuras saem sem o desenho vizinho e com Ã, Õ e ø.
- PRANCHA NA PLANTA DE FORA (22/12/2026, mesma casa; escala 1:50 e autor Arthur, informados por ele; o resto do
  carimbo e o comprimento medidor-QD = "?????"): `--janela -240 -230 1690 1510 --escala 1:50 --carimbo
  casas/casa3q_carimbo.json`. Ensinou ao programa:
  - planta de fora não traz a layer ELETRODUTOS: os risquinhos sumiam no papel. A layer é criada (cor 51) e a
    prancha NÃO salva se alguma layer usada não existir;
  - planta larga (com cotas): a coluna da planta cresce; se tabela de eletrodutos e trifilar não cabem lado a
    lado, a tabela e o memorial vão para baixo da planta.
- COTAS (cotas.py, 23/12/2026; padrão pedido pelo Arthur: aula "Estilos de cotas" do prof. Marcello Dório + plantas
  de exemplo). `python3 cotas.py planta.dxf --escala 1:50` grava uma cópia <nome>_cotas.dxf. Usar quando a planta vier
  sem cotas, ANTES da etapa 2. A escala é sempre o Arthur que informa.
  - Texto no CAD (m) = mm no papel x escala / 1000 (2 mm em 1:50 = 0,10). Estilo "ModeloArthur": traço OBLÍQUO 0,10,
    linha de chamada passa 0,10 e começa a 0,0625 da parede, texto JIS, centrado, alinhado, afastado 0,09, vírgula,
    "place text manually" desmarcado. Desenho em metros: 0,00; em centímetros: inteiro (15, 335), como no carimbo.
  - Corrente nos 4 lados: parede | cômodo | parede, de face a face; por fora, a cota TOTAL. Recuo = uma cota só.
    Cômodo que não aparece nos lados (hall, WC) é cotado por dentro. Vão de porta não é cotado nem conta no cômodo.
  - Só salva se a soma da corrente = total, todo cômodo tiver as 2 medidas e nenhum texto ficar sobre outro.
  - Conferido: as plantas de 750 x 1095 e 545 x 630 redesenhadas sem cotas voltaram com as cotas do arquiteto.
  - Unidade: a porta (55 a 125 cm) manda mais que o cabeçalho do arquivo (a Planta_Exemplo dizia mm e era em m).
  - ÁREA EXATA: se as áreas escritas batem até 1 %, a divisa do espaço aberto é exatamente ali (cozinha 370, sala
    400); a regra da linha da parede só vale quando não batem.
- DWG (dwg_para_dxf.py): converte o .dwg do arquiteto em DXF sem AutoCAD (LibreDWG, precisa do Node). No Windows, Save As.
- PLANTA 750 x 1095 COMPLETA (23/12/2026; o Arthur: "faz ai voce que decide oq colocar"; lista em
  casas/planta750_tues.json: chuveiro 5400 W, ar 12000 em cada quarto, ar 18000 na sala, máquina de lavar 600 W).
  17.630 W = T1: 46,27 < 63 < 63,92, 4x#16t(10), 1"; 13 circuitos (A 5690 / B 5945 / C 5995). Ensinou ao programa:
  - casa com HALL interno também usa as rotas pelas portas (íntima = hall + quartos + banheiro; social = o resto);
  - cozinha com bancada desenhada: tomadas MÉDIAS para a geladeira e acima da bancada, longe da cuba e do fogão;
    tanque (retângulo com cuba dentro) não é máquina de lavar; a TUE da máquina vai acima da máquina desenhada;
  - dois eletrodutos que se cruzam na mesma caixa trocam de boca com todas as formas de curva; nunca chega por
    dentro do próprio símbolo. `--bocas "COZINHA=7"` usa menos bocas numa caixa cheia (traçado mais solto);
  - `cotas.py --so-fora`: só as cotas externas, para a planta que vai receber a elétrica;
  - a área escrita ("A = 5,24 m²") sai da cópia depois de lida; rótulo do ar sem lugar encolhe.
  Escala desta planta: ainda não informada pelo Arthur ("ESC. ?????"). O DXF é de terceiros: fora do repositório.
- COMANDO ÚNICO (projeto.py, 23/12/2026): `python3 projeto.py planta.dxf --escala 1:50 --tues lista.json
  --carimbo carimbo.json` (ou `--config casa.json`) roda DWG -> cotas -> pontos -> circuitos -> eletrodutos ->
  entrada -> prancha e grava tudo em projetos/<nome>/ (fora do git: as plantas são de terceiros).
  - RELATORIO.txt: o resumo e a lista CONFERIR. Etapa que não passa: PARA, diz por quê e guarda em etapas/.
  - Não inventa: sem escala = "ESC. ?????" e sem cotas; sem lista de TUEs = só chuveiro, e avisa.
  - `--janela` nas medidas do arquivo do arquiteto (AVA3: 100250 -8000 101900 -6350); ligar/bocas como antes.
  - Para também: planta que já tem símbolos ADCE; QD sem lugar (em geral cômodos sem nome escrito).
  - Unidade: vale a MAIOR que dá porta de 55 a 125 cm na layer de portas (ferragem tem arcos pequenos: o AVA3
    era lido em metros); o cabeçalho só vale se alguma porta concordar com ele.
  - Conferido: AVA3 (27.510 W, 109 s), casa de 3 quartos (182 s) e 750 x 1095 (~60 s; sem --ligar dá o mesmo
    traçado) com os mesmos resultados das etapas uma a uma. Casa média: sai, com 2 grupos sem lugar e 12 encostos.
  - Falta: categoria U e D (casa até 15 kW) — para na entrada, porque quadro e diagramas são só do trifásico.
- Etapa 2 (pontos_na_planta.py): grava uma CÓPIA do DXF do arquiteto
  (<nome>_pontos.dxf) com luminária ADCE_LINCT no cruzamento das diagonais de cada
  cômodo e tomadas ADCE_TB_2P espalhadas nas paredes, na quantidade da previsão,
  (luz: diagonais de CANTO A CANTO. Cômodo só com paredes retas (retângulo ou L):
  maior retângulo que cabe nele, igual ao casa.py — na casa média bate com o
  programa da casa em até 1,5 cm. Cômodo com parede inclinada/chanfro: as 4 paredes
  principais (a mais comprida de cada lado). Vão de porta e fresta não contam.
  Face de parede desenhada em outra layer (AVA3: cozinha na TEXTO ELETRICO) é
  recuperada: linha comprida paralela a uma parede, a 5–30 cm dela.
  Correção do Arthur (10/12/2026): "os X estão desproporcionais" — a diagonal
  nunca pode sair do cômodo nem passar por cima de parede.
  PRECISÃO: cada lado do X é levado para a coordenada EXATA da face da parede no
  DXF (ou da ponta da parede, no lado aberto); a conferência imprime o lado a lado
  e só passa com o cruzamento a 0,0 mm da luz. As diagonais ficam no DXF na layer
  "CONFERENCIA DIAGONAIS" (não imprime) para o Arthur conferir no AutoCAD.
  Casa média: 16 de 16 luzes a 0,0 mm das do programa da casa (com
  --duas-luzes SALA COZINHA, que divide ao meio no lado maior).)
  Garagem é área molhável: 1 TUG de 600 W (decisão do Arthur, 10/12/2026).
  Vaso sanitário (bloco VASO/BACIA) num espaço sem nome de banheiro = BANHEIRO.
  a 30 cm dos cantos e fora do giro das portas; banheiro: 1 TUG de 600 W no meio
  da maior parede livre (conferir se fica junto ao lavatório). Escala dos blocos
  ajustada pela unidade do desenho (cm: 71,144 e 81).
- Etapa 3 (início, 10/12/2026) — INTERRUPTORES "como na vida real" (pedido do Arthur:
  "onde você botaria a mão pra ligar a lâmpada ao entrar?"):
  - Fica DENTRO do cômodo, na mesma parede da porta, do lado do TRINCO (a folha aberta
    não cobre), a 15 cm do batente. Nunca dentro do vão da parede nem atrás da porta.
  - Sala: na porta da rua (ou da varanda). Cozinha/jantar: na passagem de quem vem
    da sala. Quarto/banheiro: na PORTA do cômodo (não numa passagem/hall antes dela).
  - Circulação com 2+ entradas: three-way (ADCE_INTP1) — um na entrada que vem da
    sala/jantar e outro na entrada mais longe dela.
  - Garagem aberta: na parede lateral, junto da ponta do lado aberto, do lado da casa.
  - Correção do Arthur (10/12/2026): "interruptor entrando na parede e dentro de uma
    porta". Agora o interruptor é ENCOSTADO na face real da parede (raio de 4 cm para
    trás até achar a linha da parede no DXF): o círculo fica todo fora da parede, toca
    a face e não encosta em nenhuma outra linha. A face tem de ser parede comprida
    (≥ 25 cm; nunca a cabeça da parede dentro do vão) e o círculo inteiro em cima dela.
    Proibido no giro da folha (setor entre a folha fechada e a aberta) e em cima de
    tomada (tomadas ficam a ≥ 25 cm dos interruptores). Se a parede depois do batente
    vira, usa a parede mais perto do trinco fora do giro. Conferido por programa:
    nenhum interruptor tocando parede ou porta (AVA3 11/11, casa média 14/14).
  - QUARTO/SUÍTE: three-way porta + cabeceira (o Arthur pediu para o programa deduzir a
    cama, 10/12/2026). Parede da cabeceira = parede cheia de pelo menos 2,2 m (cama de
    casal 1,58 m + criados-mudos), sem janela e sem porta/passagem; entre as que servem,
    a mais comprida e mais longe da porta. O 2º interruptor fica a 1,0 m do meio dessa
    parede (em cima do criado-mudo), do lado da porta. Sem parede assim: simples na porta.
  - CAMA DESENHADA PELO ARQUITETO tem prioridade (pedido do Arthur, 10/12/2026): o
    programa acha a cama nas linhas dos móveis (par de linhas paralelas de 1,80–2,20 m a
    0,75–1,95 m uma da outra; cabeceira = ponta encostada na parede). O 2º interruptor
    fica na parede da cabeceira, 25 cm além da lateral da cama (criado-mudo); com duas
    camas, no meio delas. Só sem cama desenhada é que deduz a parede.
  - MÓVEIS (armário, cama, bancada): tomada e interruptor NUNCA atrás nem em cima de
    móvel. A área do armário inteiro conta (não só as linhas dos cabides). Em quarto com
    cama, as 1ªs tomadas vão ao lado da cama (criado-mudo). Cômodo sem parede livre: o
    programa avisa "sem lugar livre" e o Arthur decide (não força tomada no móvel).
  - CABECEIRA = TOMADA COM INTERRUPTOR PARALELO (escolha do Arthur, 10/12/2026): o 2º
    interruptor do quarto é o bloco ADCE_TM-IT1P (o ADCE_TM-IT1 dele com o círculo
    preenchido; legenda "Tomada com interruptor paralelo média, a 1.30m"). Essa tomada
    conta como 1 TUG do quarto (100 W). Só vira paralelo simples se o símbolo (42 cm)
    não couber sem pegar móvel. Se ainda faltar tomada, o interruptor da porta também
    vira TM-IT1P (se couber). Se AINDA faltar: TOMADA MÉDIA (ADCE_TM_2P, 1,30 m) do
    lado da cama (Arthur, 10/12/2026: "coloca uma média do lado da cama") — acima do
    criado-mudo, então móvel baixo não atrapalha; armário continua proibido. O texto da
    potência vai para o lado mais livre (nunca em cima de outro texto). Só então o aviso.
- DUAS LUZES no cômodo (pedido do Arthur): só quando a iluminação da NBR passa de
  300 W para uma lâmpada, OU o cômodo é muito comprido (lado maior ≥ 7,5 m e 2,5× a
  largura). Divide o cômodo ao meio no lado maior. --duas-luzes NOME força. (Limites
  escolhidos pelo Claude; o Arthur aceitou.) As luzes do cômodo ficam no MESMO circuito.
- ÁREA SEM TETO (área verde, jardim, quintal) — lembrete do Arthur (10/12/2026): não tem
  luminária de teto, mas TEM luz. Padrão tirado do AVA3 dele (layer PONTOS EXTERNOS,
  blocos ARANDELA_EXT, BALIZADOR_PISO e ESPETO_JARDIM copiados da geometria dele):
  - Arandela externa de parede: só no MURO (parede cheia ≥ 3 m cujo outro lado não é
    cômodo da casa), repartindo o muro em partes iguais, ~1 a cada 4 m, fora de janela.
  - Projetor/espeto de jardim: 1 em cada canto convexo, 40 cm para dentro; não em canto
    de porta nem em canto entre duas paredes da casa (poço de luz/recuo).
  - Balizador de piso embutido: fileira marcando o caminho pelo meio da área (no lado
    maior, ~1 a cada 1,5 m) + 1 a 60 cm da frente de cada porta/passagem para a área.
  - Potência: 70 W cada (valor do Arthur, "da vida real"; W_LUZ_JARDIM no programa).
  - AVA3: 2 arandelas, 5 balizadores, 4 espetos = 770 W (o AVA3 dele tem 2, 7 e 4).
- LIMITE DE CIRCUITO (Arthur, 10/12/2026, para a etapa 4): circuito de iluminação ou TUG
  em 127 V com disjuntor de 10 A aguenta 10 × 127 = 1270 W; como I_P < I_D, o circuito
  fica ABAIXO de 1270 W. Passou disso, divide em outro circuito ("passar um pouco não tem
  problema, mas é melhor prevenir" — o programa sempre divide).
- ELETRODUTO NO JARDIM (Arthur, 11/12/2026, prints do AVA3): na área sem teto o eletroduto
  passa POR BAIXO DA TERRA = linha AMARELA TRACEJADA (DASHED), em curva (spline), ligando
  arandelas, balizadores e espetos; dentro de casa continua amarela contínua. Os
  risquinhos levam o nº do circuito + letra (ex.: "16m", "16l", "16k") e "#2,5" embaixo.
  O tracejado passa pela CP (caixa de passagem 70x70 no piso) na divisa com a casa.
  (A azul tracejada reta de 90° continua sendo só a rede externa do condomínio.)
- TUE CHUVEIRO (Arthur, 11/12/2026): todo banheiro leva chuveiro 5400 W / 220 V
  (ADCE_TA_2PT, 10 mm², 32 A 2P, curva C) por padrão. Quem decide é o contratante: se ele
  passar uma lista de TUEs, a lista manda (tirar, trocar potência, acrescentar ar etc.).
- JARDIM tem comando: 1 interruptor DENTRO de casa, na porta que dá para o jardim, com
  as letras das 3 seções escritas ao lado (ex.: "-3- k,l,m").
- Etapa 4 (circuitos.py, 11/12/2026): lê o _pontos.dxf (cada ponto guarda no XDATA
  "AVA3PONTO" tipo, cômodo e W) e grava _circuitos.dxf + _quadro.csv + _memorial.txt.
  - Iluminação separada de tomada. Luz: social, depois íntima (quartos, banheiros,
    circulação), juntando cômodos vizinhos; luzes do mesmo cômodo no mesmo circuito.
  - Jardim: circuito próprio, abaixo de 1270 W, fio 1,5 como toda iluminação; sobe só
    se I_C não passar (Arthur, 11/12/2026 — antes era 2,5, cópia do atalho do AVA3).
  - TUG seca: social e íntima. Áreas molhadas (cozinha, copa, serviço, lavanderia,
    garagem) em circuitos só delas, curva C. Cada banheiro no seu circuito, FCA 0,60,
    curva C (circuitos 10 e 12 do AVA3).
  - Todo circuito de 127 V abaixo de 1270 W; I_P < I_D < I_C com I_C = I0 x FCA x FCT;
    sobe a bitola se não houver disjuntor entre os dois. Fases A/B/C equilibradas
    (maior carga primeiro na fase mais leve) e conferência A+B+C = total.
  - Letras a, b, c... na ordem dos circuitos de iluminação (1 por cômodo; jardim 1 por
    tipo). Luminária "nº | letra"; tomada nº em ciano fora do triângulo; interruptor
    "-nº- letra". Quadro de cargas ao lado da planta (layer ELTEX00, SEM ESCALA), num
    lugar vazio do desenho.
  - Ainda falta: TUEs (chuveiro, ar, máquina) — dependem da lista do Arthur/cliente.
- Etapa 5 (11/12/2026) — QD e TUEs no pontos_na_planta.py (antes das tomadas comuns,
  para pegarem a parede primeiro; o lugar delas fica reservado):
  - QD: centro de cargas tirado da previsão da NBR de cada cômodo + as TUEs da lista;
    parede livre mais perto (circulação/hall; sala/jantar/cozinha só se a circulação estiver
    1,5 m mais longe), longe de janela, porta, móvel, eletrodoméstico e louça, nunca na
    parede que dá para banheiro. Bloco Adce_QDG-E (a linha de cima do bloco é a face da
    parede), texto "QD". AVA3: parede da sala de jantar, no meio da casa.
  - TUEs: `--tues lista.json` (lista do contratante; exemplo do AVA3 em casas/ava3_tues.json:
    "chuveiros": "todos" | "nenhum" | [cômodos], e "tues": [{comodo, tipo, btu|W, V, qtd}]).
    Sem lista: só chuveiro 5400 W em cada banheiro. Ar de 12000/18000 BTU vira W pela
    Tab. 06; outro BTU, ou outra TUE sem W/V, o programa PARA e pede o valor (não inventa).
  - Chuveiro: se o arquiteto desenhou o chuveiro (bloco fino de louça com círculo = braço
    da ducha), a TUE vai na MESMA parede, 25–60 cm ao lado do braço. Sem desenho: parede
    mais longe da porta, a 40 cm de vaso/pia/bancada.
  - Ar: ADCE_TA_2PT no meio do maior trecho livre de parede que dá para FORA (condensadora),
    sem janela e sem armário; 2º ar do mesmo cômodo a 1,5 m do 1º. Rótulo "Ar 12000 btu".
  - Outras TUEs de 127 V (máquina de lavar): tomada média ADCE_TM_2P.
  - Rótulos das TUEs escritos no fim, dentro do próprio cômodo, sem cair em texto/ponto.
  - circuitos.py: cada TUE no seu circuito, curva C; 220 V = bipolar, metade da potência em
    cada fase (AB, BC ou AC, sempre no par mais leve); chuveiro com FCA 0,60 e disjuntor
    32 A (25 A ficaria a 98 % da carga); ar e máquina com FCA 0,70. O QD não é carga.
  - Teste sem a parte elétrica do Arthur: `python3 tirar_eletrica.py
    referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf /tmp/AVA3_arquiteto.dxf` e rodar as etapas
    nessa cópia. AVA3: 17 circuitos, 27.510 W (A 8940 / B 9445 / C 9125).
- Etapa 6 (eletrodutos.py, 11/12/2026, 1ª versão): lê o _circuitos.dxf (circuitos.py agora grava
  circ/letra no XDATA de cada ponto e o quadro em _circuitos.json) e grava _eletrodutos.dxf/.png/.txt.
  - QD EMBUTIDO: corpo do bloco dentro da parede, aba na face, saídas para o cômodo.
  - Tronco azul DIVIDIDO (Arthur, 11/12/2026: "divida" — iluminação fica em 1,5 mm²): a árvore
    do tronco sai do QD (até 5 saídas, as do bloco) e é escolhida por busca (setores + troca de
    "pai" de cada luminária + partidas aleatórias + entrada do jardim por 3 cômodos). Nota, nesta
    ordem: bitola fora da tabela; bola > 8 bocas; ILUMINAÇÃO subindo de 1,5; outras bitolas
    subindo; trecho mais cheio; comprimento. Todo trecho que leva circuito de iluminação em
    1,5 mm² precisa ter no máximo 4 circuitos (17,5 x 0,65 x 0,94 = 10,69 A > 10 A).
  - QD com 6 SAÍDAS (Arthur, 11/12/2026, escolheu "1.5"): 4 na face + 2 nas pontas. Com 5 o
    AVA3 deixava a iluminação íntima em 2,5; com 6 toda iluminação fica em 1,5 mm² e nenhum
    trecho passa de 4 circuitos.
  - Bola com mais de 8 bocas e sem 2ª luminária (cozinha do AVA3: 8 pontos + tronco): uma
    tomada sai da TOMADA VIZINHA do mesmo cômodo, pelo canto da base do triângulo (ponto
    diferente da ponta); o ramal da tomada que alimenta leva também o circuito da outra.
  - A saída do tracejado do jardim conta como boca e usa uma boca livre.
  - TRONCO CURTO + 2 ELETRODUTOS (Arthur, 11/12/2026: "achei desnecessário um fio tão grande
    indo pra tão longe" — cozinha e garagem; escolheu "2 eletrodutos"): a árvore prefere o
    caminho curto (de luminária em luminária) e um tronco que passaria do lado de outra
    luminária sem entrar nela conta 3 m a mais. Se um trecho levaria mais circuitos do que eles
    aguentam juntos sem subir bitola, o trecho vira 2 (ou mais) eletrodutos LADO A LADO entre
    as mesmas caixas, cada um com o seu pacote (FCA de cada eletroduto separado). AVA3: QD ->
    cozinha quase reto (5,0 m em linha reta; pelo jantar seria 6,1 m e a bola do jantar iria a
    10 bocas); garagem pela luz do quarto 2 (curto); QD -> quarto 2, QD -> circulação e
    circulação -> banho com 2 eletrodutos; nenhum passa de 4 circuitos; iluminação toda 1,5 mm².
  - SEM CONFLITO DESDE O INÍCIO (Arthur, 11/12/2026: "a criação do início até o fim tem que
    ser pensada para que não seja conflitos"):
    1) árvore do tronco: trecho cuja linha reta passa por cima de porta conta +3 m por porta;
    2) QD com 4 bocas na frente e 4 atrás (o eletroduto que desce do QD corre na parede e pode
       ir para o cômodo de trás);
    3) curvas com "barriga" para o lado (desviam de porta/texto/eletroduto saindo reto da boca);
    4) pesos: cruzar eletroduto, porta ou símbolo = 8; passar sobre texto = 4; encostar = 1;
    5) eletrodutos lado a lado: testa as ordens de chegada até não se cruzarem;
    6) REFAZ: cada eletroduto com problema é redesenhado olhando TODOS os outros (4 rodadas);
    7) dois que se cruzam chegando na mesma caixa trocam de boca;
    8) tracejado do jardim escolhe a curva que não cruza texto, símbolo, eletroduto nem porta;
    9) rótulo/nome cortado por eletroduto, ou nome em cima de símbolo/texto, anda até 1,6 m.
  - Texto ROMANS (nome do cômodo) é medido com a largura REAL do AutoCAD (caixa_texto_real):
    a medida antiga dava ~40 % a menos (JANTAR 82 cm x 146 cm reais) e escondia conflitos.
    O verificar_cruzamentos.py usa a mesma medida e agora confere texto sobre texto e nome
    sobre símbolo (nº + letra do grupo, "2e", não conta).
  - AVA3: 35 conflitos (medida real) -> 7. Zero eletroduto sobre porta, zero texto sobre texto,
    todos os grupos no lugar. Sobram: 3 eletroduto x eletroduto (troncos QD -> sala passando no
    jantar), 1 risquinho sobre porta, 1 risquinho e 1 "#1,5" cortados, título do jardim.
    Rodada leva ~14 min (busca grande).
  - ROTAS POR GRUPO DE CÔMODOS (Arthur, 11/12/2026, desenho à mão: "com 3 saídas do quadro eu
    resolvo a casa toda ... fazer grupos de cômodos"): 1 rota do QD por grupo — ÍNTIMO
    (quartos, suíte), MOLHADO (circulação/corredor, banheiros, cozinha, serviço) e SOCIAL
    (jantar, sala, garagem). A rota vai do QD ao cômodo do grupo mais perto dele e segue de
    cômodo em cômodo pelo mais perto, sem pular de grupo. Cômodo sem grupo entra no do vizinho.
    Substitui a busca da árvore (rodada caiu de ~14 min para ~1 min).
  - FCA FIXO DO PROJETO (Arthur, 11/12/2026, "como você faz na vida real?"): igual ao AVA3
    entregue — cada circuito usa o FCA do quadro (0,70 padrão; 0,60 banheiro/chuveiro). UM
    eletroduto por trecho da rota; o traçado NÃO muda FCA nem bitola (vale também para os
    projetos novos — substitui o "FCA pelo traçado" e os "2 eletrodutos lado a lado"; os dois
    só voltam com FCA_TRACADO=1). O nº de circuitos por trecho só dimensiona o eletroduto pela
    taxa de 40 % (AVA3: QD -> circulação 10 circuitos = 1 1/4").
  - JARDIM ENTRA PELO CÔMODO DO INTERRUPTOR DELE (Arthur, 11/12/2026, foto do AVA3: "a linha
    tracejada saindo pela cozinha"): o circuito do jardim vai na rota desse cômodo.
    O ELETRODUTO DO JARDIM SAI DO INTERRUPTOR k,l,m (Arthur, 12/12/2026: "saindo do
    interruptor sai um fio até a arandela"): luminária -> interruptor = F + N + R k,l,m + T
    do jardim; das costas do interruptor sai o TRACEJADO, atravessa a parede e vai ao jardim.
    Nunca 2 eletrodutos saindo do mesmo ponto da luminária para o mesmo lugar.
  - MESMO PONTO DA PAREDE = UM ELETRODUTO (Arthur, 12/12/2026: tomada baixa com interruptor em
    cima): pontos a menos de 5 cm um do outro recebem um eletroduto só, com os circuitos dos dois.
    Interruptores lado a lado na mesma porta (até 20 cm) também: um eletroduto só até ali.
  - TOMADA REPETIDA NA CABECEIRA (Arthur, 12/12/2026, foto do quarto com "5 5" e 3 eletrodutos):
    a tomada do lado da cama e a tomada com interruptor da cabeceira caíam no MESMO ponto. Lado
    da cama que já tem a TM-IT1P não ganha outra tomada.
  - TOMADAS VIZINHAS NA MESMA PAREDE (< 60 cm, mesmo cômodo): a mais longe da luminária sai da
    mais perto (um eletroduto só da luminária até ali). A ligação curta vai de "ombro" a "ombro"
    do triângulo (canto da base, quase ao longo da parede) e, até 45 cm, não repete o grupo de
    risquinhos (leva os mesmos circuitos do grupo que chega na vizinha).
  - POTÊNCIA DO LADO DE FORA: o "100w" que ficaria entre o seu ponto e um ponto vizinho vai para
    o outro lado do próprio símbolo (o dono de cada texto é guardado quando ele é escrito).
  - QD com mais 2 bocas nas PONTAS (em cima/embaixo, ao longo da parede): o eletroduto corre por
    dentro da parede e entra no teto do cômodo vizinho (AVA3: QD -> circulação deixou de
    atravessar o Quarto 2 e a porta dele).
  - PORTA = arco + batentes + dobradiças: o planejamento desvia de TODAS as linhas da layer de
    portas (como o conferidor), não só do arco.
  - JARDIM: a árvore do tracejado não liga dois pontos por cima de texto do arquiteto (título
    "ÁREA VERDE"), de porta ou da casa (+3 m na conta), e escolhe outro caminho.
  - NOME DE CÔMODO: o eletroduto segue o caminho dele e o NOME anda para um lugar livre do
    próprio cômodo (de preferência a 3 cm de qualquer outro texto/símbolo).
  - MEDIDA DOS TEXTOS: os nomes do arquiteto no AVA3 vêm com rotação 180° + espelho (de trás
    para frente e de cabeça para baixo) = texto normal; a caixa era medida do lado errado e o
    conferidor não via eletroduto cortando nome. O STANDARD do AVA3 usa romans.shx: mesma
    largura real da ROMANS. Grupo de risquinhos usa a mesma largura real.
  - Raminho do grupo não passa por cima de símbolo (bolinha do interruptor, tomada, luz).
  - Mesmo resultado a cada rodada (a ordem das caixas é pela posição, não pela memória).
  - GRUPOS DE RISQUINHOS, ORDEM (22/12/2026): os de 5+ circuitos e os de eletroduto curto
    (< 90 cm) escolhem o lugar ANTES dos nomes e etiquetas; o programa ensaia várias ordens e
    desenha a melhor. Grupo de 5+ que não cabe numa fileira vai em 2 (9+: até 4), ligadas na
    ponta do raminho. Raminho não corta outro grupo e encosta na curva REAL (sem passar).
  - ETIQUETA PERTO DO DONO: depois de tudo no lugar, cada nº/letra/potência que foi para longe
    volta para o lugar livre mais perto do seu símbolo.
  - BANHEIRO É FIM DE LINHA: a rota de outro cômodo não passa pela luminária do banheiro (a
    cozinha do AVA3 ia pelo banho: 10 circuitos no trecho; agora CIRC. -> BANHO 5 e
    CIRC. -> COZINHA 5).
  - CÔMODO DO QD: tomada fica a mais de 1 m da passagem para a circulação (por ali entra o
    tronco mais cheio), se houver outra parede.
  - QD COSTAS COM QUARTO: atrás do QD deve haver cama/móvel, não parede livre de quarto (ali é
    lugar de tomada). AVA3: o QD desceu 35 cm.
  - QUARTO CHEIO, 1º recurso: TOMADA MÉDIA na parede livre mais longe das outras tomadas (entre
    a porta aberta e a cama, como o Arthur fez no Quarto 2 do AVA3). Só depois a tomada no
    interruptor da porta e a média ao lado da cama. Quarto 2 do AVA3: 3 TUGs, como a NBR pede.
  - INTERRUPTOR NUNCA DENTRO DO ARMÁRIO: o vão entre o armário e a parede atrás dele também é
    proibido (o 2f do Quarto 2 estava lá). Pedacinho de parede de 14 cm+ entre o batente e o
    armário serve.
  - AVA3 (22/12/2026): 0 conflitos, 0 grupos sem lugar, 27.510 W (A 8940 / B 9445 / C 9125),
    rodada de ~3,5 min.
  - SEMPRE rodar o eletrodutos.py com a mesma --janela do pontos (sem ela o importar lê a prancha
    inteira e a GARAGEM vira um polígono do tamanho da casa).
- PORTA PARA ÁREA SEM TETO = THREE-WAY (Arthur, 12/12/2026, AVA3: cozinha com porta para a área
  verde; "você que decide" — decisão do Claude: vale a pena, quem chega do jardim acende ali):
  cômodo (fora quarto) com porta para jardim/quintal leva three-way entre a entrada principal
  (S1, recebe a fase) e essa porta (S2). Nessa porta ficam DOIS símbolos separados: o paralelo
  da luz do cômodo (1d) e o k,l,m do jardim — são coisas diferentes. UM NA FRENTE DO OUTRO, como
  a tomada com interruptor (Arthur, 12/12/2026): o k,l,m encostado na parede (das costas dele
  sai o tracejado do jardim) e o paralelo logo à frente, encostado nele.
- tirar_eletrica.py também apaga as sobras elétricas do Arthur na layer TXT_0 (bolinha cheia do
  paralelo, interruptor, tracinhos) — estavam aparecendo como "bola dupla" na cópia de teste.
  - Ramal amarelo da luminária do cômodo a cada tomada/interruptor/TUE/2ª luz; jardim amarelo
    tracejado (enterrado) da luminária de dentro de casa mais perto e de ponto em ponto.
  - Risquinhos com F/N/T/R pelo tipo do ponto (three-way: S1 F+2 viajantes, S2 3 retornos).
  - FCA de cada circuito = trecho mais cheio por onde passa; se I_P < I_D < I_C não fecha, a
    bitola sobe sozinha (só até 10 mm², a tabela daqui) — aí o quadro/memorial têm de ser refeitos.
  - Eletroduto de cada trecho do tronco pela taxa de 40 % (tabela do caderno).
  - Rótulos de ponto (e nomes de cômodo) cortados por eletroduto andam para o lugar livre mais perto.
  - CP 70x70 NA DIVISA DO JARDIM (22/12/2026): o tracejado sai das costas do interruptor k,l,m,
    atravessa a parede RETO, entra na CP (bloco dele, esc. 32,4, layer PONTOS EXTERNOS) e dela
    segue para o jardim. A caixa fica do lado de fora, junto da parede, a 1 cm ou mais do batente
    da porta. O trecho interruptor-CP não repete o grupo de risquinhos. Etapa 6 liberada pelo
    Arthur em 22/12/2026 ("pode prosseguir").
- Etapa 7 (entrada.py, 22/12/2026): lê o _eletrodutos.dxf e grava _entrada.dxf/.txt +
  _unifilar.png e _trifilar.png. Desenhos embaixo do quadro de cargas, nas medidas do AVA3 dele.
  - ENTRADA: categoria pela carga instalada (tabela EDP daqui), sem demanda; memorial escrito
    no desenho. Só salva se I_P < I_D < I_C do alimentador fechar. U e D (mono/bifásico): PARA e
    avisa, porque os diagramas são só do trifásico. AVA3: 27.510 W = T2, 72,20 < 80 < 83,66,
    4x#25t(16), eletroduto do alimentador 1 1/4" pela taxa de 40 % (o AVA3 dele tinha 3").
  - UNIFILAR: padrão EDP (kWh + 80 A + terra cobre nu), alimentador, geral, DR e 1 ramo por
    circuito ("01-ILUMINAÇÃO 880W", fase em cima, 1 ou 2 traços = nº de polos).
  - TRIFILAR = ESPINHA DE PEIXE: costelas na sequência A, B, C; 220 V ocupa duas vizinhas (A-B,
    B-C ou C-A) com um disjuntor só e o laço em U; menor nº de costelas; 9 reservas embaixo.
    Confere que todo circuito aparece 1 vez, na fase do quadro.
  - DR/geral "80A-30mA/ DISJUNTOR 80A - 10KA" e "380V-4P": copiados do AVA3_revisado.
  - Quadro de cargas: a linha TOTAL mostra o disjuntor geral. Nº da folha nos títulos = "?/?"
    até montar a prancha.
  - Falta: comprimento medidor-QD (queda de tensão do alimentador) e lugar do medidor na planta.
  - tirar_eletrica.py apaga também os diagramas e a legenda antigos.
- Etapa 8 (prancha.py, 22/12/2026; etapa 7 liberada pelo Arthur no mesmo dia): lê o _entrada.dxf e grava
  _prancha.dxf (só a folha), _prancha.pdf (A1 real, 841 x 594 mm) e .png. Mesma --janela das outras etapas;
  `--carimbo casas/ava3_carimbo.json` (o que faltar sai "?????") e `--escala 1:30` só quando o Arthur informar.
  - Folha no lugar da 01/04 dele, plotagem 1/3 (1 mm = 3 cm, ou seja, a planta sai em 1:30). A folha dele
    tinha 859 mm de largura; aqui é A1 exato (margem 25 mm à esquerda, 10 mm nas outras).
  - ESCALA DA PLANTA DO AVA3 = 1:50 (Arthur, 22/12/2026). Com --escala a planta fica em cm reais no DXF e a
    folha cresce em volta (1:50 = plotagem 1/5). Sobrando altura, trifilar e tabela vão embaixo da planta.
    Em 1:50 os textos miúdos da planta saem com 0,6 a 0,8 mm no papel (bitola e potência).
  - Carimbo do AVA3 (Arthur, 22/12/2026): autor = Arthur; obra "CONDOMÍNIO RESIDENCIAL-TURMA N3".
    Ele não sabe o comprimento medidor-QD: tentar medir na implantação, na etapa do condomínio.
  - Legenda só com os símbolos usados; símbolo sem frase PARA o programa. Altura do QD 1.50m.
  - Interruptor k,l,m = círculo dividido em 3 (ADCE_INTS3, tirado do ADCE_TM-IT3 dele).
  - Tabela "ELETRODUTOS DO TRONCO" com o diâmetro de cada trecho (a planta não cota diâmetro).
  - Nome de cômodo cortado por raminho anda para o lugar livre mais perto. Textos conferidos com a
    largura real da romans.shx: 0 sobre outro, 0 fora da margem; o que não cabe é estreitado.
  - PDF: tronco azul, ramais em ocre (amarelo some no papel), resto preto, letra romans_pt.lff.
  - Layout "PRANCHA A1" no DXF, com a janela pronta para plotar.
  - Quadro de cargas ganhou a coluna TERRA (igual ao AVA3 dele).
- POSIÇÃO DO QD (Arthur, 11/12/2026: "gosto de colocar no meio da casa ... numa parede
  que não conflita com nada"; é também a forma profissional = CENTRO DE CARGAS):
  - Achar o centro de cargas: média das posições de todos os pontos ponderada pela
    potência (TUEs incluídas). O QD vai na parede LIVRE mais perto desse ponto.
  - Preferir área comum (circulação/corredor/hall; senão sala, jantar ou cozinha).
  - Nunca: banheiro ou perto de chuveiro/pia, dentro de quarto, atrás ou no giro de
    porta, atrás/em cima de móvel, parede com janela, em cima de tomada/interruptor.
  - Bloco Adce_QDG-E, h = 1,50 m, encostado na face da parede (como o interruptor).

## Caderno do Arthur (fotos de 11/12/2026)

O Arthur mandou 18 fotos do caderno da matéria (feito à mão, antes do Claude).
Transcrição completa no doc do Project "CADERNO_DO_ARTHUR.md".
- REGRA DE OURO (Arthur, 11/12/2026): o caderno tem erros de conta e atalhos da época
  ("foram erros meus do passado"). Copiar o MÉTODO e o jeito de DESENHAR; os VALORES
  e as decisões vêm deste arquivo. Se o caderno e este arquivo discordarem, vale este
  arquivo — "sempre siga nosso padrão (a forma certa)". Não perguntar de novo sobre as
  contas antigas do caderno.

### Dimensionamento — o passo a passo do caderno
- Antes: Tab. 33 → método nº 7 (condutor isolado em eletroduto embutido em alvenaria)
  = B1. Tab. 46 → nº de condutores carregados (2 em F+N e em F+F de 220 V; 3 no
  alimentador trifásico). Tab. 36 = PVC (as 37 a 39 são EPR/XLPE; usamos a 36).
- 1º passo — seção mínima (Tab. 47): iluminação 1,5 mm², força 2,5 mm²
  ("0,75 mm² — 11 A não pode").
- 2º passo — I_P = P/V e I_C = I0 × FCA × FCT; I_P < I_D < I_C (como acima).
  Tab. 36, B1, 3 condutores carregados (trifásico): 10 mm² → 50 A; 16 → 68 A; 25 → 89 A.
- 3º passo — queda de tensão (fórmula de "Queda de tensão" acima), ≤ 4 %. Exemplos do
  caderno: 9,45 A, 20 m, 127 V → 3,11 V = 2,45 %; 9,09 A, 10 m, 220 V → 1,49 V = 0,68 %.
  2,5 mm²: R = 8,87 Ω/km, X = 0,15 Ω/km. O padrão continua cos φ = 0,90 / sen φ = 0,44;
  a tabela do caderno abaixo é só para quando a questão der o tipo de carga:
  resistivo puro (chuveiro, LED) 1,00/0,00 · padrão da concessionária 0,95/0,31 ·
  motor de alto rendimento 0,92/0,39 · ar-condicionado/motor médio 0,90/0,44 ·
  motor em carga parcial 0,80/0,60 · muito indutivo/reator antigo 0,75/0,66 ·
  motor de indução sem carga 0,70/0,71.
- Neutro (Tab. 48): igual à fase até 25 mm². Terra (Tab. 58): igual à fase até 16 mm².
- BTU → W: Tab. 06 da Coletânea EDP (pág. 46): 12000 BTU = 1690 W; 18000 BTU = 2570 W
  (2860 VA).
- Trifásico: I = P / 380, onde 380 ≈ √3 × 220 (é o mesmo P/(√3 × 220) da seção EDP).

### FCA pelo traçado (etapa dos eletrodutos, projetos novos)
- O FCA de cada circuito sai do trecho de eletroduto MAIS CHEIO por onde ele passa:
  nº de circuitos nesse trecho → Tab. 42 (2 = 0,80; 3 = 0,70; 4 = 0,65; 5 = 0,60;
  6 = 0,57).
- No caderno, cada trecho leva escrito ao lado "nº = FCA" (ex.: "5 = 0,60",
  "6 = 0,57"). A ferramenta faz a conta e o memorial mostra o trecho usado.
- Até existir o traçado, a etapa 4 usa o FCA adotado (0,70; banheiro 0,60). Depois de
  traçar, se algum trecho juntar mais circuitos que isso, recalcular I_C (e a bitola).

### Eletroduto — taxa de ocupação de 40 %
- Soma das áreas EXTERNAS dos cabos ≤ 40 % da área interna do eletroduto.
  A = π × D² / 4 ; D_int = D_ext + tolerância − 2 × espessura.
- Cabos (mm² → Ø ext → área): 1,5 → 2,9 → 6,60 · 2,5 → 3,5 → 9,62 · 4 → 4,0 → 12,56 ·
  6 → 4,6 → 16,61 · 10 → 5,9 → 27,33 · 16 → 7,5 → 44,16 · 25 → 8,6 → 58,06 ·
  35 → 10,6 → 88,20 · 50 → 12,0 → 113,04 · 70 → 13,7 → 147,34 · 95 → 15,8 → 195,97 ·
  120 → 17,3 → 234,94 · 150 → 19,6 → 301,57 · 185 → 21,5 → 362,87 ·
  240 → 24,4 → 467,36 · 300 → 29,2 → 669,32.
- Eletroduto rosca (pol → D_ext / tol. / espessura / D_int → área útil 40 %):
  1/2" 21,1/0,3/2,5/16,4 → 84,45 · 3/4" 26,2/0,3/2,6/21,3 → 142,46 ·
  1" 33,2/0,3/3,2/27,1 → 230,60 · 1 1/4" 42,2/0,3/3,6/35,3 → 391,27 ·
  1 1/2" 47,8/0,4/4,0/40,2 → 507,49 · 2" 59,4/0,4/4,6/50,6 → 803,95 ·
  2 1/2" 75,1/0,4/5,5/64,5 → 1306,32 · 3" 88,0/0,4/6,2/76,0 → 1813,66.
- Exemplos do caderno: 3 × 6,60 + 9 × 9,62 = 106,38 mm² → 1/2" não cabe (84,45), vai
  3/4". Geral 4 × 16 mm² = 176,71 mm² → 1". Somar os cabos que o DESENHO mostra no
  trecho (F/N/T/R de cada circuito, como no AVA3).
- O caderno diz "terra pode ser compartilhado" (1 terra por eletroduto, ocupação menor).
  O desenho continua com o terra de cada circuito, como no AVA3, até o Arthur mudar.
- O ø20 mm das notas do professor ("eletrodutos não cotados") equivale ao 1/2" da tabela;
  só cotar na planta o trecho que der maior.

### Quadro de cargas (jeito do caderno)
- Colunas do AVA3: Nº | TIPO | POTÊNCIA | CONDUTOR | TERRA | FASE A | B | C | DISJUNTOR;
  a versão do condomínio tem mais a coluna ESPECIFICAÇÕES (o que é cada circuito).
- TUE de 220 V: metade da potência em cada fase. Linha TOTAL com a soma de cada fase.
- Meta de equilíbrio = total ÷ 3 por fase (no AVA3: 27755 / 3 = 9251 W).

### Espinha de peixe (distribuição dos circuitos nas fases)
Vai junto do quadro/unifilar (etapa da entrada). Como o Arthur desenha:
1. Retângulo em cima com o disjuntor geral (DJ); dele descem 3 barras verticais A, B, C.
2. Cada "costela" é uma linha horizontal com UM ponto cheio (●) numa fase; dela saem
   2 circuitos, um para a esquerda e um para a direita, cada um com o símbolo do
   disjuntor (meia-volta ⌒) e o nº do circuito na ponta.
3. Linha que cruza uma barra SEM ponto não liga nela.
4. Circuito de 220 V = laço em "U" juntando os pontos de duas fases vizinhas (A-B ou
   B-C), com um disjuntor só e o nº.
5. Embaixo, pontos de reserva alternando A, B, C (3 de cada).
6. Antes de desenhar, listar os circuitos por grupo (A, B, C, AB, BC, AC) e conferir no
   fim que TODOS aparecem (no caderno o circuito 12 ficou de fora — não repetir).

### AutoCAD (anotações do caderno)
- SPL spline · HATCH preenche área · LT tipo de linha (DASHED) · OS osnap · EXPLODE ·
  LA layers · DRAWORDER (frente/trás).
- Salvar em versão antiga (a referência do AVA3 é DXF 2018): File > Save As > Files of
  type > AutoCAD 2018/LT2018 Drawing. Para deixar de padrão: OP > aba Open and Save >
  File Save > "Save as" = AutoCAD 2018/LT2018 Drawing.

## Ambiente Linux (este PC) — acrescentado em 23/10/2026

As regras acima continuam valendo igual. Só muda a ferramenta:

- Aqui não há AutoCAD nem Windows. O desenho é gerado em **DXF** com a
  biblioteca `ezdxf` (abre direto no AutoCAD Electrical) e conferido por PNG.
- Rodar sempre `python3 projeto_eletrico.py`; ele só salva o DXF se todas as
  conferências passarem (mesma regra da versão Windows).
- Programa novo que mede ou desenha texto: `import fontes_fixas` logo depois do ezdxf.
  Só valem as fontes da pasta `fontes/`; com as do PC, o Windows dava outro resultado.
- Os blocos ADCE (luminária, interruptor, tomadas TB/TM/TA e QD) são
  importados do `referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf` (os ORIGINAIS
  do Arthur). O interruptor paralelo (ADCE_INTP1) é o círculo do ADCE_INTS1
  preenchido. Só se a referência faltar o programa usa blocos simplificados.
- A versão original para Windows/AutoCAD está guardada, sem alteração, em
  `windows_original/`. Não apagar.
