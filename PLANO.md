# PLANO DO PROJETO — "Tecnologia do Arthur + Claude" (atualizado em 11/12/2026)

Ler isto PRIMEIRO num chat novo. As regras técnicas completas estão no `CLAUDE.md`
(sempre valem). Aqui está **onde paramos, o que já funciona e o que vem a seguir**.

## Objetivo

Ler a planta do ARQUITETO (DXF, só leitura) e gerar sozinho o projeto elétrico no padrão
do AVA3 do Arthur (IFES, NBR 5410, EDP-ES): pontos → interruptores → circuitos →
eletrodutos → quadro/unifilar → prancha. Serve para o AVA3, para freelance e para o
portfólio (repo público `arthur4tutu/ava3-projeto-eletrico`, PR #14 aberto — o Arthur
faz o merge).

## Como rodar (Linux)

```
python3 importar_planta.py  planta.dxf  [--janela x0 y0 x1 y1]     # etapa 1: cômodos
python3 pontos_na_planta.py planta.dxf  [--janela ...] --saida pasta # etapas 2 e 3
python3 circuitos.py        pasta/planta_pontos.dxf                  # etapa 4
```
Teste do AVA3: `--janela 100250 -8000 101900 -6350` (cópia do DXF do Arthur sem a
parte elétrica = "planta do arquiteto"). Teste 2: `casa_media.dxf`.

## O que JÁ FUNCIONA (aprovado pelo Arthur)

1. **Leitura da planta** (`importar_planta.py`): cômodos, áreas, perímetros, portas
   (lado do giro), janelas, divisas sem porta, nome em 2 linhas, vaso = banheiro.
   AVA3 10/10 cômodos, casa média 14/14.
2. **Luminárias** no cruzamento das diagonais, face a face da parede, 0,0 mm
   (conferência automática; layer "CONFERENCIA DIAGONAIS" não imprime).
   2 luzes só com > 300 W ou cômodo ≥ 7,5 m e 2,5× mais comprido.
3. **Tomadas** pela NBR (perímetro, 600 W nas molhadas, garagem 600 W), a 30 cm dos
   cantos, fora do giro das portas, NUNCA atrás/em cima de móvel (armário inteiro conta).
4. **Interruptores "como na vida real"**: lado do trinco, 15 cm do batente, encostado
   na face da parede, fora do giro; sala na porta da rua; circulação three-way;
   quartos three-way porta + cabeceira. A cama é LIDA do desenho do arquiteto
   (senão deduzida). Cabeceira = tomada com interruptor paralelo (ADCE_TM-IT1P).
   Quarto cheio: tomada média (ADCE_TM_2P) ao lado da cama.
5. **Área sem teto (jardim)**: arandelas no muro, espetos nos cantos, balizadores no
   caminho (símbolos copiados do AVA3), 70 W cada; interruptor dentro de casa na porta
   do jardim ("-n- k,l,m").
6. **Circuitos** (`circuitos.py`): iluminação ≠ tomada; < 1270 W por circuito;
   banheiro sozinho (FCA 0,60, curva C); molhadas só delas (curva C); jardim fio 1,5
   (forma certa, 11/12/2026; sobe a bitola só se I_C não passar);
   I_P < I_D < I_C; fases A/B/C equilibradas; letras a, b, c…; textos na planta;
   QUADRO DE CARGAS no DXF (ELTEX00) + CSV + MEMORIAL (fórmula → números).
   AVA3: 10 circuitos, 8470 W (A 2720 / B 2600 / C 3150).
7. Figura de conferência = o próprio DXF desenhado (`_pontos.png`, `_circuitos.png`).

## PRÓXIMAS ETAPAS (em ordem)

1. **TUEs** (chuveiro, ar-condicionado, máquina de lavar…): decidir com o Arthur se o
   chuveiro de 5400 W entra sozinho em todo banheiro com box ou se tudo vem de uma lista.
   AVA3 já tem: chuveiro 5400 W (10 mm², 32 A 2P), ar 18000 BTU/2570 W sala de jantar,
   2 × 12000 BTU/1690 W garagem, 12000 BTU/1690 W suíte, máquina 600 W (TUE).
   Desenhar o ponto (ADCE_TA_2PT a 2,00 m para 220 V) e entrar no quadro (220 V em 2 fases).
2. **QD** (quadro de distribuição, Adce_QDG-E, h = 1,50 m): onde fica (perto da entrada,
   área de serviço/cozinha/circulação) — perguntar ao Arthur a regra dele.
3. **Eletrodutos** no padrão do AVA3 (CLAUDE.md, seção "Fiação"): tronco azul de
   luminária em luminária saindo do QD, ramais amarelos em spline, 8 bocas fixas por
   caixa, nada cruzando, risquinhos F/N/T/R/paralelo com nº em cima e bitola embaixo,
   raminho a 65°. Reaproveitar o que já existe em `fiacao.py` / `conectar_eletrodutos.py`
   / `verificar_*.py` (feitos para a casa de teste). Bitola do eletroduto pela taxa de
   40 % e FCA conferido pelo traçado (CLAUDE.md, seção "Caderno do Arthur").
4. **Entrada EDP** (categoria pela carga instalada, sem fator de demanda), **espinha de
   peixe** (CLAUDE.md, "Caderno do Arthur"), **unifilar e trifilar** (QDLF - APT),
   **legenda** só com os símbolos usados, **carimbo** IFES.
5. **Prancha A1** completa e plotagem em PDF.
6. Depois: condomínio (etapa separada) e transformar em ferramenta/app.

## Pendências / decisões em aberto

- TUEs e QD: FEITOS e aprovados pelo Arthur (11/12/2026, CLAUDE.md etapa 5).
- Posição do QD: DECIDIDA (11/12/2026) — centro de cargas, parede livre no meio da casa
  (CLAUDE.md, etapa 4).
- Fotos do caderno (11/12/2026): LIDAS. Regras no CLAUDE.md, seção "Caderno do Arthur";
  transcrição completa no doc do Project "CADERNO_DO_ARTHUR.md". O caderno tem erros
  antigos: vale o método, não os números.
- Terra compartilhado no eletroduto (o caderno permite): por enquanto o desenho segue o
  AVA3, com o terra de cada circuito — o Arthur pode mudar.

## Regras de trabalho com o Arthur

- Respostas diretas; fórmula primeiro, depois a substituição; contas pelo caminho mais
  rápido na Casio fx-991.
- Não inventar valor: se faltar dado, perguntar. Não mexer em `C:\CAD` sem avisar
  (BACKUP_AVA3.dwg). `referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf` é SOMENTE LEITURA.
  A planta do arquiteto nunca é alterada (sempre cópia).
- Não fazer merge: o Arthur faz. Commits com o nome dele (arthur4tutu).
- Conferir tudo visualmente (zoom no PNG) antes de entregar; precisão milimétrica.

## Etapa 6 — eletrodutos (22/12/2026: sem conflitos no AVA3, liberada pelo Arthur)
- 3 rotas do QD por grupo de cômodos (íntimo, molhado, social); FCA fixo do projeto (0,70;
  0,60 banheiro/chuveiro); eletroduto pela taxa de 40 %; jardim sai do interruptor k,l,m.
- Banheiro é fim de linha; grupos grandes escolhem o lugar primeiro; etiquetas perto do dono.
- AVA3: 0 conflitos, 0 grupos sem lugar, 17 circuitos, 27.510 W (A 8940 / B 9445 / C 9125).
- CP 70x70 na divisa do jardim: feita.

## Etapa 7 — entrada EDP, unifilar e trifilar com espinha de peixe (`entrada.py`, 22/12/2026)
- `python3 entrada.py saida/<nome>_eletrodutos.dxf` -> _entrada.dxf/.txt, _unifilar.png, _trifilar.png
- AVA3: T2, 72,20 < 80 < 83,66 A, 4x#25t(16) ø1 1/4"; 17 circuitos em 12 costelas + 9 reservas.
- Liberada pelo Arthur. Falta: comprimento medidor-QD e lugar do medidor na planta.

## Etapa 8 — prancha A1 e PDF (`prancha.py`, 22/12/2026)
- `python3 prancha.py saida/<nome>_entrada.dxf --janela ... --carimbo casas/ava3_carimbo.json --escala 1:50`
- Aguardando o Arthur aprovar. Escala 1:50, autor Arthur, turma N3. Falta: proprietário, endereço, ART, nº, data da revisão.
- Próxima: condomínio (etapa separada).
- Aberto: `projeto_eletrico.py` (casa de teste antiga) para num rótulo "AR 12000 BTU".
