# Condomínio (etapa separada, PARADA)

Só voltar depois da casa. Nada aqui deve ser apagado.

## Cargas da administração: vale o ENUNCIADO do professor (QDL-Guarita)

- Motor do portão de veículos: 1 cv / 220 V
- Portão de pedestre: 600 W / 127 V
- 2 tomadas: 600 W / 220 V
- Iluminação: definida pelo projetista

DESCARTADO, só registro: o quadro antigo de 4550 W (iluminação 800, TUGs de jardim 1200, motor do portão 750, interfone e
CFTV 300, bomba da cisterna 1500).

## Casas

- Cada casa é uma unidade consumidora, com o seu padrão de entrada. A administração é outra.
- AVA3: cada casa é trifásica, T2 (80 A, 25 mm², terra 16 mm²), 126 m².
- **PENDENTE:** 4 casas (A, B, C, D) ou 12 (1A-6A / 1B-6B, como no DXF)? Perguntar ao professor.

## Rede externa

- Eletroduto subterrâneo: azul tracejada, RETA, com quinas de 90°, pelas paredes e ruas. Liga o Centro de Medição às CPs e
  ao quadro de cada casa. Rota guiada pelas cotas do terreno (verde).
- Rede e CGM atendem a soma de tudo, sem fator de demanda (regra do curso).
- QDL-6A na área externa (JARDIM/POMAR / QUINTAL): TUGs de serviço, tartarugas e balizadores.
- Iluminação da rua: SEM retorno, com fotocélula no quadro da administração. Só fase + neutro + terra, de ponto em ponto.
- Caixa de aterramento: quadrado com X, no Centro de Medição.

| Caixa | Medida |
|---|---|
| CA.5 | alvenaria 50x50x50 cm, tampa de ferro |
| CA.8 | alvenaria 80x80x60 cm, tampa de concreto |
| CP-10 | piso 10x10x6 cm, alumínio |
| CP 70x70 | alvenaria no piso (`ADCE_CP-ALV-70x70`); não confundir com a CP-10 |

## Demanda pela EDP (PT.DT.PDN.00052 v8, item 5.5, critério RTD 27)

Só residencial, com 4 unidades ou mais.

1. Área útil média das unidades -> kVA de uma unidade (Tab. 11).
2. Multiplicar pela diversidade do nº de unidades (Tab. 12).
3. Condomínio: luz = 100 % até 10 kW + 25 % do resto; tomadas = 20 %; motores e bombas pela Tab. 13.
4. Total = 1,20 x (unidades + condomínio). Recomenda-se não ficar abaixo de 26 kVA + condomínio.

O exemplo 5.5.4 da norma (30 apartamentos = 125,07 kVA) serve de teste. DPS obrigatório no barramento da medição.
O método é para edificação coletiva: confirmar com o professor se vale para este condomínio de casas.

## O que o professor apontou na T4 (8/15)

Quadro geral não batia com 80 A / 25 mm² por casa, unifilar errado, faltou o layout da medição e os alimentadores.
