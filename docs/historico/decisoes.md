# Decisões: data, o que foi decidido e por quê

O texto completo de antes da limpeza está em `CLAUDE_ate_2027-01-01.md`. Se ele discordar de `docs/regras/`, vale
`docs/regras/`.

| Data | Decisão | Por quê |
|---|---|---|
| 30/10/2026 | 8 bocas fixas na luminária | caixa octogonal real |
| 30/10/2026 | Curva C também em cozinha e serviço | áreas molhadas |
| 30/10/2026 | Blocos e jeito do AVA3, sem poluição visual | ser fiel ao padrão do Arthur |
| 01/11/2026 | Manter I_C = I0 x FCA x FCT na tabela | a forma do professor dá a mesma bitola |
| 01/11/2026 | AVA3 é T2: 80 A, 25 mm² | 27.755 W = 72,8 A > 63 A; revisão em `AVA3_revisado.dxf` |
| 01/11/2026 | Carimbo fica revisão 01 | o "3" é só do nome do arquivo |
| 10/12/2026 | Luz no cruzamento das diagonais, pela face | pelo eixo errava 4 cm |
| 10/12/2026 | Interruptor encostado, do lado do trinco | "interruptor entrando na parede e dentro de uma porta" |
| 10/12/2026 | Cabeceira = tomada com interruptor paralelo | escolha do Arthur |
| 10/12/2026 | Garagem é molhável; jardim 70 W por ponto | valores "da vida real" |
| 10/12/2026 | Circuito de 127 V abaixo de 1270 W | 10 A x 127 V; "é melhor prevenir" |
| 11/12/2026 | Jardim em 1,5 mm², dividindo o circuito | o 2,5 foi atalho da época |
| 11/12/2026 | Caderno: vale o método, não os valores | "foram erros meus do passado" |
| 11/12/2026 | QD no centro de cargas, no meio da casa | "numa parede que não conflita com nada" |
| 11/12/2026 | 3 rotas do QD por grupo de cômodos | "com 3 saídas do quadro eu resolvo a casa toda" |
| 11/12/2026 | FCA fixo (0,70 e 0,60) e um eletroduto por trecho | igual ao AVA3 entregue. REVISTO em 01/01/2027 |
| 12/12/2026 | Jardim sai do interruptor k,l,m | "saindo do interruptor sai um fio até a arandela" |
| 12/12/2026 | Three-way na porta para o jardim | quem chega do jardim acende ali |
| 22/12/2026 | Tronco passa pelas portas | "evitando ao máximo atravessar paredes" |
| 22/12/2026 | Escala da planta do AVA3: 1:50 | informada pelo Arthur |
| 22/12/2026 | "l" de comando vira L maiúsculo | "Quarto 2 não tem letra na lâmpada" |
| 23/12/2026 | Cotas no padrão do prof. Marcello Dório | pedido do Arthur |
| 01/01/2027 | Só as fontes da pasta `fontes/` | no Windows a prancha parava no carimbo |
| 01/01/2027 | No máximo 4 circuitos por eletroduto | Tab. 42: 11 circuitos = 0,50, e a conta não fecha |
| 01/01/2027 | Chuveiro em eletroduto próprio | NBR 5410, 6.2.10.2: 10 mm² não anda com 1,5 e 2,5 |
| 01/01/2027 | Cada eletroduto leva um pacote, direto do QD quando não cabe | empilhar lado a lado passaria de 8 bocas na CIRC. do AVA3 |
| 01/01/2027 | Etiqueta colada no interruptor; risquinho nunca na parede | "entrando na parede / passando da parede, e identificação muito longe" |
| 01/01/2027 | AVA3: QD - GARAGEM direto, pela laje do QUARTO 2 | aprovado pelo Arthur; pela sala passaria de 4 circuitos |
| 01/01/2027 | Queda de tensão sem pé-direito: dizer até que altura passa | o Arthur não sabe o do AVA3 e o desenho não tem; não inventar |
| 02/01/2027 | Casa até 15 kW: menor categoria da EDP em que I_P < 63 A | 9 kW na U dariam 70,9 A; e a U não tem 220 V |
| 02/01/2027 | Curva gravada por pontos de controle | com pontos de ajuste, a curva desenhada saía até 28 cm da conferida |
| 02/01/2027 | 1 luz para cada 300 W, em fila ou em grade | a sala de 43 m² pede 640 W; 2 luzes dariam 320 W cada |
| 01/01/2027 | Condomínio pelo enunciado; 4550 W descartado | confirmado pelo Arthur |
| 01/01/2027 | QD a 1,50 m | as legendas antigas diziam 1,30 m |
| 01/01/2027 | `CLAUDE.md` curto, regras em `docs/regras/` | 990 linhas com regras repetidas e contraditórias |
| 01/01/2027 | Tabelas das normas em `normas/`, um arquivo por edição | estavam copiadas em 5 programas |

Confirmar com o professor Ralf: máximo de 4 circuitos, chuveiro separado, terra compartilhado, DPS e símbolo do chuveiro.

## Erros que não devem voltar

- Diagonal saindo do cômodo ou passando sobre parede.
- Circulação engolindo o banheiro; sala invadindo o jantar.
- Interruptor dentro da parede, da porta ou do armário.
- Duas tomadas no mesmo ponto da cabeceira.
- Circuito esquecido na espinha de peixe (o 12, no caderno).
- Texto medido com a largura errada, escondendo conflito.
- Risquinhos sumindo no papel porque a layer ELETRODUTOS não existia.
