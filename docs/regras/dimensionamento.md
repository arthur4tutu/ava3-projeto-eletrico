# Dimensionamento

## Conta de cada circuito

1. **I_P = P / V** (ex.: 5400 / 220 = 24,55 A).
2. **Bitola mínima** (Tab. 47): iluminação 1,5 mm²; tomada e força 2,5 mm².
3. **I_C = I0 × FCA × FCT** (ex.: 24 × 0,65 × 0,94 = 14,66 A).
4. **Disjuntor:** menor valor comercial com **I_P < I_D < I_C**. Nunca abaixo de 10 A em TUG e iluminação.
   Valores: 10, 16, 20, 25, 32, 40, 50, 63 A.
5. Não existe disjuntor entre os dois? Subir a bitola e refazer.
6. **Queda de tensão** até 4 %.

Na tabela aparece I_C = I0 × FCA × FCT. Não mostrar a forma I' = I_P / (FCA × FCT), que dá a mesma bitola.

## Tabelas

O programa lê os números de `normas/`. As tabelas daqui são para consulta: mudou lá, mudar aqui.

Método nº 7 da Tab. 33 (condutor isolado em eletroduto embutido em alvenaria) = **B1**. Tab. 46: 2 condutores
carregados em F+N e em F+F; 3 no alimentador trifásico. Tab. 36 = PVC (as 37 a 39 são EPR/XLPE, não usamos).

**I0 (Tab. 36, B1, cobre, PVC)**

| mm² | 1,5 | 2,5 | 4 | 6 | 10 | 16 | 25 |
|---|---|---|---|---|---|---|---|
| 2 carregados (A) | 17,5 | 24 | 32 | 41 | 57 | 76 | 101 |
| 3 carregados (A) | | | | | 50 | 68 | 89 |

**FCT (Tab. 40, PVC):** 30 °C = 1,00; **35 °C = 0,94 (o nosso)**; 40 °C = 0,87.

**FCA (Tab. 42, circuitos no mesmo eletroduto)**

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 a 11 | 12 a 15 | 16 a 19 | 20 ou mais |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1,00 | 0,80 | 0,70 | 0,65 | 0,60 | 0,57 | 0,54 | 0,52 | 0,50 | 0,45 | 0,41 | 0,38 |

## Circuitos no mesmo eletroduto

- **No máximo 4 circuitos por eletroduto** (FCA 0,65). Iluminação em 1,5 mm²: 17,5 × 0,65 × 0,94 = 10,69 A > 10 A.
- **Chuveiro em eletroduto próprio**, no máximo 2 juntos (FCA 0,80): 57 × 0,80 × 0,94 = 42,86 A > 32 A.
- Bitolas dentro de 3 valores seguidos da série 1,5 - 2,5 - 4 - 6 - 10 (NBR 5410, 6.2.10.2).
- **O quadro usa o FCA do pior caso da regra:** 0,65 em todos e 0,80 nos chuveiros. Assim a conta fecha em qualquer
  trecho, e quadro, memorial e desenho dizem a mesma coisa.

Como os circuitos são repartidos: ver `eletrodutos.md`.

## Casos já definidos

- **Chuveiro 5400 W / 220 V:** 10 mm², disjuntor 32 A bipolar, curva C. Com 6 mm² não fecha com 32 A (41 × 0,80 × 0,94 = 30,83 A); 25 A ficaria a
  98 % da carga. Ligação direta, sem tomada (NBR 9.5.2.3) **[FALTA PROGRAMAR o símbolo]**.
- **Tomada de banheiro 600 W:** 2,5 mm², 10 A curva C: 4,72 < 10 < 14,66.
- **Máquina de lavar 600 W / 127 V:** TUE, circuito só dela.
- **Ar 220 V:** W pela Tab. 06 da EDP (tabela no fim). 18000 BTU: 4 mm², 16 A.
- **Circuito de 127 V com disjuntor de 10 A:** abaixo de **1270 W** (10 × 127). Passou, divide em outro circuito.
- **Iluminação sempre em 1,5 mm²**, inclusive o jardim: dividir o circuito em vez de subir a bitola.

## Curvas do disjuntor

- **B:** iluminação e TUG seca (sala, quartos, circulação).
- **C:** motor, ar, chuveiro, banheiro, cozinha, área de serviço e garagem.

## Neutro e terra

- Neutro = bitola da fase até 25 mm² (Tab. 48). Nunca compartilhado entre circuitos.
- Terra = bitola da fase até 16 mm² (Tab. 58). Alimentador de 25 mm²: terra de 16 mm².
- Terra compartilhado no mesmo eletroduto: a NBR permite, com a seção da maior fase (6.4.3.1.5). O desenho continua
  com o terra de cada circuito, até o Arthur mudar.

## Queda de tensão (`queda.py`)

    2 condutores:  dV = 2 × I × L × (R × cos φ + X × sen φ)        L em km
    trifásico:     dV = √3 × I × L × (R × cos φ + X × sen φ)
    dV% = dV × 100 / V        limite 4 % nos circuitos terminais

- **L** = do QD ao ponto mais longe, medido no desenho: sobe do QD (1,50 m) ao teto, segue os eletrodutos e desce até a
  altura do ponto. Jardim: desce do interruptor ao chão e vai enterrado; arandela a 2,50 m.
- A carga toda é contada no ponto mais longe (pior caso).
- **Pé-direito quem informa é o projetista:** `--pe-direito 2.80`. Sem ele, a ferramenta não inventa: diz até que pé-direito
  todos os circuitos passam. Resultado em `<nome>_queda.txt` e no relatório.
- Não passou: dividir o circuito antes de subir a bitola.

Padrão do curso: **cos φ = 0,90 e sen φ = 0,44**; chuveiro 1,00 e 0,00. No resto, só usar a tabela abaixo se a questão der o tipo de carga:

| Carga | cos φ | sen φ |
|---|---|---|
| resistivo puro (chuveiro, LED) | 1,00 | 0,00 |
| padrão da concessionária | 0,95 | 0,31 |
| motor de alto rendimento | 0,92 | 0,39 |
| ar-condicionado, motor médio | 0,90 | 0,44 |
| motor em carga parcial | 0,80 | 0,60 |
| muito indutivo, reator antigo | 0,75 | 0,66 |
| motor de indução sem carga | 0,70 | 0,71 |

Ω/km, cabo em eletroduto de PVC (Prysmian, Tab. 20, material do prof. Ralf):

| mm² | 1,5 | 2,5 | 4 | 6 | 10 | 16 | 25 | 35 |
|---|---|---|---|---|---|---|---|---|
| R | 14,48 | 8,87 | 5,52 | 3,69 | 2,19 | 1,38 | 0,87 | 0,63 |
| X | 0,16 | 0,15 | 0,14 | 0,13 | 0,13 | 0,12 | 0,12 | 0,11 |

Para conferir o programa (cos φ 0,92): 9,45 A, 20 m, 127 V = 3,11 V = 2,45 %; 9,09 A, 10 m, 220 V = 1,49 V = 0,68 %.

## Tamanho do eletroduto

Soma das áreas externas dos cabos ≤ **40 %** da área interna (3 cabos ou mais; 53 % com 1 cabo e 31 % com 2).
A = π × D² / 4; D_int = D_ext + tolerância − 2 × espessura. Somar os cabos que o DESENHO mostra no trecho.

| mm² | Ø ext (mm) | área (mm²) | | mm² | Ø ext (mm) | área (mm²) |
|---|---|---|---|---|---|---|
| 1,5 | 2,9 | 6,60 | | 70 | 13,7 | 147,34 |
| 2,5 | 3,5 | 9,62 | | 95 | 15,8 | 195,97 |
| 4 | 4,0 | 12,56 | | 120 | 17,3 | 234,94 |
| 6 | 4,6 | 16,61 | | 150 | 19,6 | 301,57 |
| 10 | 5,9 | 27,33 | | 185 | 21,5 | 362,87 |
| 16 | 7,5 | 44,16 | | 240 | 24,4 | 467,36 |
| 25 | 8,6 | 58,06 | | 300 | 29,2 | 669,32 |
| 35 | 10,6 | 88,20 | | 50 | 12,0 | 113,04 |

| Rosca | D_ext | tol. | espessura | D_int | 40 % (mm²) |
|---|---|---|---|---|---|
| 1/2" | 21,1 | 0,3 | 2,5 | 16,4 | 84,45 |
| 3/4" | 26,2 | 0,3 | 2,6 | 21,3 | 142,46 |
| 1" | 33,2 | 0,3 | 3,2 | 27,1 | 230,60 |
| 1 1/4" | 42,2 | 0,3 | 3,6 | 35,3 | 391,27 |
| 1 1/2" | 47,8 | 0,4 | 4,0 | 40,2 | 507,49 |
| 2" | 59,4 | 0,4 | 4,6 | 50,6 | 803,95 |
| 2 1/2" | 75,1 | 0,4 | 5,5 | 64,5 | 1306,32 |
| 3" | 88,0 | 0,4 | 6,2 | 76,0 | 1813,66 |

Exemplos: 3 × 6,60 + 9 × 9,62 = 106,38 mm² = 3/4"; 4 × 16 mm² = 176,71 mm² = 1".
O ø20 mm das notas do professor equivale ao 1/2".

## Ar-condicionado em 220 V (EDP, Tab. 06)

| BTU/h | 7500 | 8500 | 10000 | 12000 | 14000 | 18000 | 21000 | 30000 | 48000 | 60000 |
|---|---|---|---|---|---|---|---|---|---|---|
| W | 990 | 1390 | 1490 | 1690 | 1880 | 2570 | 2770 | 3560 | 4970 | 5740 |

O programa conhece todos esses. Com outro valor ele para e pede a potência.
