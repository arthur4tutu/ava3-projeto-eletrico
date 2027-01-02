# Circuitos, quadro de cargas, entrada, unifilar e trifilar

Programas: `circuitos.py` (etapa 4) e `entrada.py` (etapa 7).

## Divisão dos circuitos

- Iluminação separada de tomada.
- **Luz:** social, depois íntima, juntando cômodos vizinhos. Luzes do mesmo cômodo no mesmo circuito. Jardim separado.
- **TUG seca:** social e íntima. **Área molhada** (cozinha, copa, serviço, lavanderia, garagem): circuitos só delas.
- **Cada banheiro** no seu circuito de tomada. **Cada TUE** no seu.
- Circuito de 127 V abaixo de 1270 W.
- **220 V = 2 fases**, bipolar, metade da potência em cada fase, sempre no par mais leve.
- **Fases equilibradas:** maior carga primeiro, na fase mais leve. Meta = total / 3.

## Quadro de cargas

- Colunas: nº, descrição/local, tensão, potência, I_P, fio, terra, FCA, I_C, disjuntor, A, B, C. Linha TOTAL com o
  disjuntor geral. Condomínio: mais a coluna ESPECIFICAÇÕES.
- **A + B + C = total**, sempre conferido.
- Descrição com o LOCAL exato. Nada de texto genérico ("Tomada Micro-ondas", "Fogão").
- O quadro bate com o memorial, e o memorial mostra TODOS os circuitos (correção do professor: "E o resto?").
- SEM ESCALA, layer ELTEX00, num lugar vazio ao lado da planta.

## Entrada (EDP-ES, PT.DT.PDN.00061 v12, rede 127/220 V)

| Categoria | Carga instalada | Disjuntor | Entrada | Terra (cobre nu) |
|---|---|---|---|---|
| U (monofásico) | até 9 kW | 63 A unipolar | 16 mm² | 10 mm² |
| D (bifásico) | até 15 kW | 63 A bipolar | 16 mm² | 10 mm² |
| T1 (trifásico) | até 26 kW | 63 A tripolar | 16 mm² | 10 mm² |
| T2 (trifásico) | 26 a 34 kW | 80 A tripolar | 25 mm² | 16 mm² |
| T3 (trifásico) | 34 a 41 kW | 100 A tripolar | 35 mm² | 16 mm² |

- Pela **carga instalada, sem fator de demanda**. I = P / (√3 × 220), ou P / 380.
- I_C do alimentador: I0 de 3 condutores carregados, FCA 1,00, FCT 0,94. AVA3: 89 × 0,94 = 83,66 A, com
  72,20 < 80 < 83,66. O de 16 mm² não atende (68 × 0,94 = 63,92 A).
- Alimentador da casa: 3 fases + neutro + terra (`4x#25t(16)`). Diâmetro do eletroduto pela taxa de 40 %.
- **Casa até 15 kW:** a ferramenta escolhe a menor categoria que serve.
  - **U** (fase + neutro): só sem circuito de 220 V, e com P / 127 < 63 A. Na prática, até 8 kW.
  - **D** (2 fases + neutro): I_P = soma dos I_P dos circuitos da fase mais carregada, e tem de ficar abaixo de 63 A.
  - Não serviu: sobe para a próxima e avisa. I_C: 76 × 0,94 = 71,44 A na U e 68 × 0,94 = 63,92 A na D.
  - Quadro só com as colunas das fases que existem, e "diagrama multifilar" no lugar do trifilar. Reservas: 3 por fase; 4 na U.
  - DR: 2 polos na U e 4 polos na D (um fica livre). **A conferir com o professor.**
  - A Tab. 1 da EDP (individuais v10) pede eletroduto de PVC 32 mm na U e 40 mm na D no padrão de entrada.
- Faltam: comprimento medidor-QD e lugar do medidor. O Arthur não sabe; tentar medir na implantação.
- Terra da T3: lido na versão 10 da norma. Conferir na versão em vigor.
- A conferir: a EDP (individuais v10, Tab. 1) pede eletroduto de entrada de PVC 50 mm para T1 e T2.

## Unifilar

- Padrão EDP: medidor kWh, disjuntor do padrão, terra de cobre nu, alimentador, geral, DR e um ramo por circuito
  ("01-ILUMINAÇÃO 880W", fase em cima, 1 ou 2 traços = nº de polos).
- **DR único de 30 mA no geral:** aceito pela NBR (comentário do 5.1.3.2.2). Textos "80A-30mA/ DISJUNTOR 80A - 10KA" e
  "380V-4P" vêm do `AVA3_revisado`.
- **DPS:** hoje não aparece. Pode ser obrigatório com ramal aéreo (NBR 5.4.2.1.1). Perguntar ao professor.
- O desenho cresce com o nº de circuitos.

## Trifilar = espinha de peixe

1. Retângulo em cima com o DJ geral; dele descem as barras A, B e C.
2. Cada costela tem UM ponto cheio numa fase e leva 2 circuitos, um de cada lado, com o símbolo do disjuntor e o nº.
3. Cruzar uma barra SEM ponto não liga nela.
4. Costelas na sequência A, B, C. 220 V ocupa duas vizinhas (A-B, B-C ou C-A), com laço em U e um disjuntor.
5. Menor nº de costelas. Embaixo, 9 reservas, 3 de cada fase (a NBR pede 4 para 13 a 30 circuitos).
6. Todo circuito aparece UMA vez, na fase do quadro. O programa não salva se faltar algum.
