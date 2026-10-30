# casa_teste — versão para este PC (Linux, DXF)

Mesmo projeto do handoff (`HANDOFF.md`), com as mesmas regras (`CLAUDE.md`). Aqui não há
AutoCAD: o desenho é gerado em **DXF** (abre direto no AutoCAD Electrical) com a biblioteca
`ezdxf`, e todas as conferências são refeitas em Python puro. O código original do Windows
está intacto em `windows_original/`.

## Instalar (uma vez)
```
pip install --break-system-packages ezdxf matplotlib shapely
```

## Rodar
| Objetivo | Comando |
|---|---|
| Projeto completo do zero (prancha, planta, pontos, quadro, unifilar, fiação, conferências) | `python3 projeto_eletrico.py` |
| Igual, mas se falhar grava `saida/casa_teste_RASCUNHO.dxf` para inspecionar | `python3 projeto_eletrico.py --rascunho` |
| Ver por que cada curvatura de tronco foi aceita/recusada | `DEBUG_FIACAO=1 python3 projeto_eletrico.py` |
| Só a prancha + planta (sem elétrica) | `python3 criar_casa_teste.py` |
| PNG da prancha inteira | `python3 render_png.py saida/casa_teste_preview.png` |
| PNG de uma região (x1 y1 x2 y2 em cm) | `python3 render_png.py saida/planta.png 290 240 1300 1500` |
| PNG de outro DXF | `python3 render_png.py --dxf outro.dxf saida.png` |

Saídas em `saida/`: `casa_teste.dxf`, `quadro_de_cargas_casa_teste.csv`,
`casa_teste_preview.png`, `casa_teste_planta.png`.

**O `casa_teste.dxf` só é gravado se todas as conferências passarem** (como no Windows):
I_P < I_D < I_C em todos os circuitos, 0 sobreposição de texto (caixa real), pontas a 0 cm da
borda e sem invasão, tronco tocando só nas bolas, máx. 8 bocas, nenhum eletroduto sobre
risquinho ou texto, letra de comando acima do retorno.

## O que mudou em relação ao Windows
| Windows (COM/AutoCAD) | Aqui (DXF) |
|---|---|
| Copia layers, estilos, moldura, legenda, carimbo e blocos ADCE de uma cópia do AVA3 | O AVA3 não está aqui: `simbolos.py` recria os blocos com o **mesmo nome** e desenha moldura, legenda e carimbo nas mesmas regiões. No AutoCAD, inserir o AVA3 por cima redefine os blocos pelos originais |
| Paredes por região booleana + Explode | União/subtração com `shapely` |
| `GetBoundingBox` dos textos | Caixa medida com a fonte (romans), com perna (g, vírgula) e acento das maiúsculas — já usada no planejamento, não só na conferência |
| `IntersectWith`, `Explode`, `FitPoints` | Interseções em Python sobre a curva real da spline e o bloco "explodido" sem alterar o desenho |
| Spline: o AutoCAD calcula a curva dos pontos de ajuste | Grava os pontos de ajuste **e** os pontos de controle calculados como o AutoCAD faz; desvio planejado × real: 0,0000 cm |
| Ativar janela / reaplicar alinhamento de texto | Não é necessário |
| `--fiacao` (refaz só a fiação num dwg existente) | Cada execução gera o DXF do zero |

Melhorias feitas na passagem (pontos em aberto do handoff):
- **Tronco e ramais planejados juntos**: se um ramal não consegue fugir de um tronco, aquela
  curvatura do tronco é descartada e tudo é replanejado (resolveu Banheiro → Quarto 2 × ramal do C9).
- **Nome em duas linhas** para cômodo estreito ("ÁREA DE" / "SERVIÇO", altura 14,4 em vez de
  8,1) — alternativa listada no item 5.2 do handoff. Só vale quando as duas linhas têm 4+ letras.
- Raio da bola lido do bloco em `verificar_tronco.py` (antes estava fixo).
- Funções mortas removidas (`borda`, `quad`, `pontas`, `poligonal`, `curva`, `evitar`,
  `conferir_pontas`, `amostra_spline`) — continuam em `windows_original/` para consulta.
- Docstring do `projeto_eletrico.py` corrigida (chuveiro FCA 0,60 → I_C 32,15 A).

## Ainda em aberto (do handoff)
Medidor e alimentador tracejado; fator de demanda do geral; campos "?????" do carimbo;
arredondamento 13,53 × 13,54; cores das layers do AVA3 (provisórias aqui).

## Regras aplicadas em 30/10/2026 (Complementos do AVA3)
- Curva do disjuntor no quadro ("10 B", "10 2P C", "32 2P C"), no unifilar e no CSV:
  B em C1–C4; C em C5–C13 (cozinha e área de serviço = área molhada, decisão do Arthur).
- Quadro com coluna de fase C, sempre em branco (fornecimento bifásico); o programa confere
  que A + B fecha com o total (8230 + 8070 = 16300 W) antes de desenhar.
- Carimbo: IFES - Campus Vitória, Técnico em Eletrotécnica, campo ART, ESCALA: INDICADAS.
  Quadro e unifilar "SEM ESCALA"; planta "ESC. ?????" até o Arthur informar
  (`ESCALA_PLANTA` em `criar_casa_teste.py`).
- Legenda: QDC h = 1,50 m e interruptor paralelo (three-way, bloco ADCE_INTP1).
- Three-way nos dois quartos (porta + cabeceira) e na circulação (porta da sala + porta da
  cozinha): Lum→S1 = F + 2 viajantes; Lum→S2 = 2 viajantes + retorno.
- Planejamento: se o grupo de risquinhos de um tronco não cabe, aquela curvatura é descartada
  e a fiação é refeita do zero (até 8 tentativas).

## Correções de 30/10/2026 (caixa de passagem real e cruzamentos)
- **Bocas fixas da caixa:** cada bola tem 8 bocas, em cruz (0°, 90°, 180°, 270°) e no X
  (45°, 135°, 225°, 315°). Cada eletroduto sai reto (radial) por uma boca própria. O QD tem
  3 entradas na face e 1 em cada ponta; tomada e interruptor têm 1 entrada, perpendicular à
  parede (`conectar_eletrodutos.portas`).
- **Ordem das bocas:** os eletrodutos (troncos e ramais juntos) ocupam as bocas na mesma
  ordem em que estão os seus destinos em volta da caixa. Se houver conflito, o planejador
  testa outras distribuições das caixas envolvidas e fica com a melhor.
- **Curvas:** cada eletroduto é uma curva que sai reta da boca e chega reta na outra boca;
  a ponta fica exatamente na borda do símbolo, sem cortar.
- **Novas conferências** (o DXF só é salvo com tudo zerado): ponta fora das 8 bocas, boca
  com 2 eletrodutos, saída não radial, eletroduto × eletroduto (todos com todos),
  eletroduto sobre porta, texto/risquinho sobre porta.
- **Cozinha alimentada pela sala** (QD → Circulação → Sala → Cozinha): o caminho
  Área de Serviço → Cozinha só existia passando sobre a porta entre os dois cômodos.
- **Nomes dos cômodos** são posicionados DEPOIS dos eletrodutos, no espaço livre mais longe
  das curvas reais e fora dos arcos de porta.
