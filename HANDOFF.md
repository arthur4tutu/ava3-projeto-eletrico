# HANDOFF — Projeto elétrico "casa_teste" (AutoCAD Electrical + Python)

Gerado em 22/10/2026 a partir dos arquivos em `C:\CAD` (versão Windows). Guardado neste PC em
23/10/2026. O código original do Windows está em `windows_original/`; as regras em `CLAUDE.md`.
A versão que roda neste PC (Linux, DXF via ezdxf) está na raiz — ver `LEIA-ME.md`.

---

## 1. O que o código faz e para que serve

É um conjunto de scripts Python que **controla o AutoCAD Electrical 2027 já aberto** (via COM:
`pywin32`, com `comtypes`/`pyautocad` em scripts auxiliares) para gerar, do zero, a prancha
elétrica de uma **casa de teste de 8 × 10 m**. O padrão visual e as regras de cálculo são os
do projeto real **AVA3 (Arthur e Júllya)** e do curso de Eletrotécnica do IFES.

O que ele produz em `C:\CAD\casa_teste.dwg`:

1. **Prancha no padrão do AVA3**: copia de uma *cópia* do AVA3 (via ObjectDBX, sem abrir o
   original) as 53 layers, os estilos de texto, a moldura, a legenda (com os blocos ADCE do
   AutoCAD Electrical: tomadas, interruptores, ponto de luz, quadro) e o carimbo.
2. **Planta baixa**: paredes de 15 cm, 9 portas com arco, nome e área de cada cômodo, cotas.
   Cômodos: Sala 4×5, Cozinha 4×3, Quarto 1 e Quarto 2 3×3, Banheiro 2×3, Área de serviço 2×3
   e Circulação (os 18 m² restantes).
3. **Pontos elétricos** (NBR 5410): 27 tomadas, 9 luminárias, 7 interruptores e o QD.
4. **Quadro de cargas** no estilo do AVA3, com nº, tipo, potência, tensão, I_P, condutor,
   terra, disjuntor, I_C, conferência `I_P < I_D < I_C`, fases A/B e ambiente. Também gera
   `quadro_de_cargas_casa_teste.csv`.
5. **Diagrama unifilar**: entrada, disjuntor geral + DR, barramento, 13 circuitos e 2 reservas.
6. **Fiação no padrão REAL do AVA3**, estudado na cópia do AVA3:
   - **tronco azul** (cor 143) **encadeado** de luminária em luminária (QD → Banheiro →
     Quarto 2 → Quarto 1; QD → Circulação → Sala; QD → Área de serviço → Cozinha);
   - **ramais amarelos** (cor 52) em spline curvo, da luminária-hub até cada tomada ou
     interruptor do cômodo;
   - **risquinhos** F/N/T/R ao lado de cada eletroduto, com nº em cima, bitola embaixo e letra
     de comando acima do retorno;
   - **verificações automáticas** antes de salvar (ver seção 4).

Todo o dimensionamento segue o `CLAUDE.md`: `I_C = I_0 × FCA × FCT`, `I_P < I_D < I_C`.

### Quadro de cargas final

| Circ. | Tipo | Ambiente | W | V | I_P | Fio | FCA | Disj. | I_C | Fases A/B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Iluminação | Sala, Cozinha e Área de Serviço | 540 | 127 | 4,25 | 1,5 | 0,70 | 10 | 11,51 | 540 / 0 |
| 2 | Iluminação | Quartos 1 e 2, Banheiro e Circulação | 580 | 127 | 4,57 | 1,5 | 0,70 | 10 | 11,51 | 0 / 580 |
| 3 | TUG | Sala e Circulação | 900 | 127 | 7,09 | 2,5 | 0,70 | 10 | 15,79 | 900 / 0 |
| 4 | TUG | Quartos 1 e 2 | 600 | 127 | 4,72 | 2,5 | 0,70 | 10 | 15,79 | 600 / 0 |
| 5 | TUG | Cozinha (bancada) | 1200 | 127 | 9,45 | 2,5 | 0,70 | 10 | 15,79 | 1200 / 0 |
| 6 | TUG | Cozinha | 700 | 127 | 5,51 | 2,5 | 0,70 | 10 | 15,79 | 0 / 700 |
| 7 | TUG | Área de Serviço | 1200 | 127 | 9,45 | 2,5 | 0,70 | 10 | 15,79 | 0 / 1200 |
| 8 | TUG | Área de Serviço | 600 | 127 | 4,72 | 2,5 | 0,70 | 10 | 15,79 | 600 / 0 |
| 9 | TUG | Banheiro | 600 | 127 | 4,72 | 2,5 | **0,60** | 10 | 13,54 | 0 / 600 |
| 10 | TUE | Chuveiro – Banheiro | 5400 | 220 | 24,55 | **10** | **0,60** | **32 2P** | 32,15 | 2700 / 2700 |
| 11 | TUE | Máquina de lavar – Área | 600 | 127 | 4,72 | 2,5 | 0,70 | 10 | 15,79 | 0 / 600 |
| 12 | TUE | Ar 12000 BTU – Quarto 1 | 1690 | 220 | 7,68 | 2,5 | 0,70 | 10 2P | 15,79 | 845 / 845 |
| 13 | TUE | Ar 12000 BTU – Quarto 2 | 1690 | 220 | 7,68 | 2,5 | 0,70 | 10 2P | 15,79 | 845 / 845 |
| Geral | 2F+N+T | — | 16300 | 220/127 | 70,15 | 3#25 (T#16) | 1,00 | 80 2P + DR 30 mA | 94,94 | 8230 / 8070 |

Premissas: cargas mínimas da NBR 5410 (9.5.2). TUEs confirmados pelo Arthur: chuveiro
5400 W, máquina de lavar 600 W e um ar de 1690 W por quarto. Capacidade I_0 pela tabela do
CLAUDE.md (2,5 mm² → 24 A etc.; 25 mm² → 101 A pela NBR 5410, tab. 36, B1). FCT 0,94. O
disjuntor geral foi calculado **sem fator de demanda** (dado não fornecido). O C2 passa pelo
banheiro mas ficou com FCA 0,70, seguindo o precedente do circuito 17 do AVA3 (1,5 mm² / 10 A).

---

## 2. Como usar / rodar no Windows (versão original, em `windows_original/`)

### 2.1 Ambiente
- Windows 11, **AutoCAD Electrical 2027** (versão educacional).
- **Python 3.12.10** em `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` (não está no PATH).
- Pacotes: `pywin32`, `comtypes`, `pyautocad`, `matplotlib`.

Em outra máquina:
```
winget install --id Python.Python.3.12 -e --scope user
python -m pip install pywin32 comtypes pyautocad matplotlib
```

### 2.2 Antes de rodar
1. Abra o AutoCAD e deixe-o aberto (os scripts se conectam à instância em execução).
2. **Cópia do AVA3 para leitura.** O `criar_casa_teste.py` e o `inspecionar_ava3_fiacao.py`
   leem uma **cópia** do AVA3, cujo caminho está na constante `AVA3_COPIA` do
   `casa_layout.py`. Ela apontava para uma pasta temporária de uma sessão antiga. Faça uma
   cópia, por exemplo
   `copy "C:\CAD\AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg" C:\CAD\ava3_copia.dwg`,
   e atualize `AVA3_COPIA` para `r"C:\CAD\ava3_copia.dwg"`.
3. ObjectDBX: a versão que funciona neste AutoCAD é `ObjectDBX.AxDbDocument.26`.

### 2.3 Comandos (no PowerShell, dentro de `C:\CAD`)
```
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
```

| Objetivo | Comando |
|---|---|
| Criar a prancha + planta do zero (apaga e recria **só** o casa_teste.dwg) | `& $py criar_casa_teste.py --refazer` |
| Projeto elétrico completo num casa_teste novo (pontos, quadro, unifilar, fiação) | `& $py projeto_eletrico.py` |
| **Refazer só a fiação** e atualizar o quadro (uso mais comum) | `& $py projeto_eletrico.py --fiacao` |
| Gerar imagem de conferência (prancha inteira) | `& $py render_png.py casa_teste_preview.png` |
| Imagem de uma região (x1 y1 x2 y2 em cm do desenho) | `& $py render_png.py planta.png 290 240 1300 1500` |
| Imagem de outro .dwg (só leitura, via ObjectDBX) | `& $py render_png.py --dbx C:\CAD\ava3_copia.dwg saida.png x1 y1 x2 y2` |
| Conferências avulsas | `& $py verificar_cruzamentos.py`, `& $py verificar_tronco.py`, `& $py conectar_eletrodutos.py` |

Fluxo completo do zero: `criar_casa_teste.py --refazer` e em seguida `projeto_eletrico.py`.

### 2.4 O que o `projeto_eletrico.py --fiacao` faz, em ordem
1. Recalcula todos os circuitos e **aborta** se algum não passar em `I_P < I_D < I_C` ou se
   algum disjuntor de TUG/iluminação não for 10 A.
2. Grava o CSV.
3. **Ativa a janela do casa_teste** (textos alinhados só são ajustados pelo AutoCAD no
   documento ativo) e, no final, devolve a janela que estava ativa.
4. Atualiza no quadro os valores de condutor, terra, disjuntor, I_C e conferência.
5. Gira os interruptores conforme a parede.
6. `fiacao.redesenhar`: apaga a fiação antiga; reserva o espaço dos nomes de cômodo; planeja e
   desenha o tronco azul e os ramais amarelos; escreve numeração, rótulos e risquinhos.
7. Re-projeta os raminhos dos grupos sobre a curva real.
8. Verifica as pontas: na borda real do símbolo e sem entrar nele.
9. Reaplica o alinhamento dos textos e reposiciona as letras de comando.
10. Confere a sobreposição de textos pelas caixas reais.
11. Confere que o tronco toca só nas bolas e que nenhuma bola tem mais de 8 bocas.
12. Confere que nenhum eletroduto cruza risquinho ou texto.
13. **Só salva se tudo passar.** Caso contrário imprime "Conferência falhou — desenho NÃO foi
    salvo."

Se aparecer `A chamada foi rejeitada pelo chamado` (AutoCAD ocupado), é só rodar de novo.

### 2.5 Arquivos (versão Windows)

| Arquivo | Papel |
|---|---|
| `casa_layout.py` | Geometria da casa (cômodos, paredes, portas), caminhos, helpers COM |
| `criar_casa_teste.py` | Cria o dwg, copia o padrão do AVA3 (ObjectDBX), paredes, portas, nomes, cotas |
| `projeto_eletrico.py` | Cálculo, pontos, quadro de cargas, unifilar, verificações e salvamento |
| `fiacao.py` | Fiação: planejamento (bocas ≤ 8, desvios, reservas), splines, risquinhos, rótulos |
| `conectar_eletrodutos.py` | Contorno real dos blocos (com bulges), conexão, verificação de pontas, raminhos |
| `mover_letras_retorno.py` | Letra de comando acima do meio-traço do retorno |
| `verificar_tronco.py` | Tronco azul só nas bolas; contagem de bocas por bola |
| `verificar_cruzamentos.py` | Nenhuma spline sobre risquinho ou texto |
| `render_png.py` | Preview PNG com matplotlib (somente leitura) |
| `cad_util.py`, `listar_textos.py`, `inspecionar_ava3*.py` | Estudo do AVA3 (leitura) |

---

## 3. Regras de segurança que seguimos
- **O AVA3 nunca é alterado pelos scripts.** Tudo que vem dele é lido de uma **cópia** via
  ObjectDBX. Existe também `BACKUP_AVA3.dwg.dwg`.
- **Atenção:** só *ler* propriedades como `GetBoundingBox` faz o AutoCAD marcar o desenho como
  modificado (DBMOD 17). Ao fechar o AutoCAD, **não salve o AVA3** se você não mexeu nele.
- **Ocorrência:** o `AVA3_RESIDENCIAL_2026_ARTHUR E JÚLLYA 3.dwg` foi **salvo em 04/10/2026 às
  00:43** (562 709 → 563 567 bytes; `.bak` com a data original, 19/06/2026). Nenhum script chama
  `Save` no AVA3; provavelmente foi o "Sim" ao fechar o AutoCAD. A versão de 19/06 está no
  `.bak` (renomeie para `.dwg` se quiser voltar) e no `BACKUP_AVA3.dwg.dwg`.
- O `criar_casa_teste.py --refazer` só apaga e recria o próprio `casa_teste.dwg`.
- Se o casa_teste tiver edições manuais, o `--fiacao` **apaga e redesenha** tudo nas layers
  ELETRODUTOS / ELETRODUTO PISO e todos os textos de TEXTO ELETRICO.

---

## 4. Problemas já resolvidos (em ordem)

1. **Python não instalado.** Instalado o 3.12 via winget, mais os pacotes.
2. **`comtypes` não lia `GetAttributes`** (SAFEARRAY de objetos). Ajuste de `_vartype_to_ctype`;
   depois a migração para `pywin32`.
3. **AVA3 aberto marcado como modificado durante a leitura.** Passou-se a ler uma cópia via
   ObjectDBX.
4. **`CopyObjects` (pywin32)** devolve (objetos, pares de ID), e os objetos precisam de `Dispatch`.
5. **Regiões multi-contorno** explodiam em sub-regiões. Explosão recursiva até virar linha.
6. **Fontes ausentes** (ROMANS9.SHX, GOTHIC, Arial). Substituídas por `romans.shx`.
7. **Renderizador:** escala de fonte, alinhamentos, arcos de polilinha (bulge), splines e
   leitura de outro dwg via `--dbx`.
8. **Chuveiro:** 6 mm² com I_C fixo de 43,51 A não fechava com FCA 0,70. Por decisão do
   Arthur, **2#10 + 32 A 2P**, depois formalizado no CLAUDE.md (FCA 0,60 → 32,15 A).
9. **Método de cálculo:** o CLAUDE.md mudou duas vezes. A versão final é
   `I_C = I_0 × FCA × FCT`, com FCA 0,70 padrão e 0,60 no banheiro.
10. **Eletrodutos sem encostar nos símbolos.** Ponto de conexão pela geometria real do bloco.
11. **Linha amarela entrando na tomada.** O triângulo tem cantos arredondados (bulge -0,596),
    e o nariz avança cerca de 1,1 cm além do vértice. A conexão usa o **contorno real**, e a
    curva é cortada no primeiro toque.
12. **Interruptor metade dentro da parede** (rotação 0 em parede horizontal). Agora é girado
    conforme a parede.
13. **Letra de comando** ao lado do retorno. Agora fica acima do meio-traço; o "g" sobe mais
    por causa da perna.
14. **188 textos com geometria desatualizada** porque o AVA3 era o documento ativo. O script
    ativa o casa_teste, reaplica o alinhamento e devolve a janela.
15. **Sobreposição de textos.** Posicionamento por candidatos com checagem estimada e depois
    pelas **caixas reais** do AutoCAD.
16. **Três tipos de linha**: azul contínua, amarela em arco, azul tracejada.
17. **Tronco vazio / "ônibus".** O tronco passou a ser encadeado, com risquinhos de todos os
    circuitos e a quantidade diminuindo a cada luminária.
18. **3 tomadas** das paredes x = 3 e x = 6 dos quartos subiram de y = 8,5 para 9,1 m para não
    ficarem no caminho do tronco Banheiro → Q2 → Q1.
19. **Tudo em spline curvo**, tronco tocando só nas bolas e **limite de 8 bocas**: a bola da
    circulação teria 9; a tomada do C3 passou a sair da 2ª luminária da circulação.
20. **Splines passando sobre risquinhos e textos.** O AutoCAD desenhava a spline de 3 pontos
    diferente da curva planejada. Agora são **9 pontos de ajuste** (diferença ≤ 0,04 cm), com
    folga de 1,5 cm, raminho que não cruza outro eletroduto e reserva do espaço dos nomes.

Resultado da última rodada salva (Windows): 0 sobreposições de texto, 0 cruzamentos de
eletroduto com risquinho ou texto, 86 pontas a 0,0000 cm da borda, 0 invasões, máximo de 8
bocas por bola e tronco sem encostar em nada.

---

## 5. O que ainda falta / pontos em aberto

1. **Alimentador tracejado (medidor → QD) foi retirado.** O medidor não tem posição definida, e
   qualquer rota até a parede externa cruzaria um tronco azul. Hoje há só uma nota abaixo do
   título da planta e a informação no unifilar. **Falta:** definir onde fica o medidor e traçar
   o tracejado (retas, quinas de 90°) sem cruzar troncos.
2. **"ÁREA DE SERVIÇO" com altura 8,1** (original 18), sobre o arco da porta: é o único lugar
   sem eletroduto naquele cômodo de 2 m. Quarto 1 e Quarto 2 ficaram com 14,4. Alternativas:
   nome em duas linhas ou reorganizar os pontos da área.
3. **Trecho Área de serviço → Cozinha** sai da bola a menos de 20° de um ramal. É só critério
   de planejamento; a verificação real diz que o tronco não encosta em nada.
4. **Raminhos dos grupos são oblíquos** (como no AVA3). Se quiser tudo ortogonal, mudar em
   `Fiacao.grupo`.
5. **Fiação de piso / por condutor**: os risquinhos mostram F/N/T/R, mas não há marcação de
   "paralelo" nem desenho de fiação externa ou de condomínio.
6. **Disjuntor geral sem fator de demanda** (80 A, 3#25(16)). Se houver dado da concessionária
   ou do curso, recalcular.
7. **Carimbo:** campos com "?????" vieram assim do AVA3; só TÍTULO, OBRA e PRANCHA trocados.
8. **Legenda** copiada inteira do AVA3, inclusive itens que a casa não usa.
9. **Limpeza de código:** em `fiacao.py` sobraram funções antigas não usadas (`borda`, `quad`,
   `pontas`, `poligonal`, `curva`) e o parâmetro `evitar`. `conferir_pontas` foi substituída
   por `verificar_pontas`. Em `verificar_tronco.py`, `amostra_spline` não é usada.
10. **`AVA3_COPIA`** aponta para uma pasta temporária antiga (ver 2.2).
11. Arquivo lixo `C:\CAD\--dbx.png` pode ser apagado.
12. O próprio projeto **AVA3** não foi tocado por este trabalho. O casa_teste foi o teste do
    método.

Observações levantadas ao reler o código (23/10/2026):
- A docstring do `projeto_eletrico.py` (Windows) ainda fala do chuveiro com FCA 0,70
  (I_C 37,51 A) e de "no máximo 3 circuitos por trecho"; o código usa FCA 0,60 → 32,15 A.
- O CLAUDE.md escreve 24 × 0,60 × 0,94 = 13,53 (truncado); a conta é 13,536 e o quadro mostra
  13,54 (arredondado). Falta decidir o padrão.
- `verificar_tronco.py` usa o raio da bola fixo (`0.25 * XScaleFactor`) em vez de lê-lo do bloco.
