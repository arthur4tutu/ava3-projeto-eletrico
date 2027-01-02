# Leitura da planta do arquiteto e comando único

Programas: `importar_planta.py` (etapa 1), `dwg_para_dxf.py`, `tirar_eletrica.py` e `projeto.py`.
Conferir sempre a figura `_planta.png` antes de usar os números.

## Cômodos

- Paredes pela layer (PAREDE, WALL, ALVENARIA... ou `--layer-paredes`). Portas pelos arcos de 55 a 125 cm. Janelas pelas
  layers de esquadria e peitoril.
- Parede desenhada em outra layer é recuperada: linha comprida, paralela a uma parede, a 5 a 30 cm dela.
- Nome em 2 linhas vira um só. Nome em inglês vira português (BEDROOM 2 = QUARTO 2, PRIMARY BATH = BANHEIRO SUÍTE).
- Vaso sanitário em espaço sem nome = BANHEIRO.
- Portão (linha de 2 a 7 m da layer de portas, com as pontas na parede) fecha a garagem. Varanda e calçada com contorno
  próprio (PAVE, DECK, VARANDA) usam esse contorno.
- Miolo de parede não é cômodo. O perímetro fecha as frestas.
- Móvel reconhecido pelo tamanho e posição: box, bancada, máquina, criado-mudo, cama.

## Divisa sem porta

Só é usada quando separa dois nomes. Nesta ordem:

1. **Medida escrita pelo arquiteto:** se as áreas batem até 1 %, a divisa é exatamente ali.
2. **Linha da parede:** da ponta da parede até a da frente (até 3,50 m), ou ligando ponta a ponta (até 1,20 m). O corte
   mais curto vale primeiro. Perto do corte pela área (até 40 cm), vai para a linha da parede que termina ali, ou para a
   METADE do que sobra até a parede da frente.
3. **Meio entre os nomes:** "dividido sem parede". Conferir com o Arthur.

A listagem mostra a área lida e a escrita.

## Unidade

A porta manda mais que o cabeçalho: vale a MAIOR unidade que dá porta de 55 a 125 cm. A ferramenta trabalha numa cópia
em cm.

## Comando único

`python3 projeto.py planta.dxf --escala 1:50 --tues lista.json --carimbo carimbo.json` (ou `--config casa.json`)
roda DWG -> cotas -> pontos -> circuitos -> eletrodutos -> entrada -> prancha.

- Grava em `projetos/<nome>/`, fora do git. `RELATORIO.txt` tem o resumo e a lista CONFERIR.
- Etapa que não passa: PARA, diz por quê e guarda o que fez em `etapas/`.
- Para também: planta que já tem símbolo ADCE; QD sem lugar (em geral, cômodo sem nome escrito); casa até 15 kW.
- Sem escala: "ESC. ?????" e sem cotas. Sem lista de TUEs: só chuveiro, e avisa.
- `--janela x0 y0 x1 y1`: nas medidas do arquivo do arquiteto (AVA3: `100250 -8000 101900 -6350`).

## Cópia de trabalho

- Nomes no padrão do AVA3; os traduzidos ficam longe da luminária. Nome sem lugar encolhe até a metade.
- As medidas e a área escrita do arquiteto não vão para a cópia, depois de lidas.
- Cada ponto guarda tipo, cômodo, W, circuito e letra no XDATA `AVA3PONTO`.
- Divisas ficam na layer CONFERENCIA DIVISAS.

## DWG

`dwg_para_dxf.py planta.dwg` converte sem AutoCAD (LibreDWG, precisa do Node). No Windows: Save As no AutoCAD.

## Testar com o AVA3

```
python3 tirar_eletrica.py referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf /tmp/AVA3_arquiteto.dxf
python3 projeto.py /tmp/AVA3_arquiteto.dxf --escala 1:50 --tues casas/ava3_tues.json \
    --carimbo casas/ava3_carimbo.json --janela 100250 -8000 101900 -6350
```

Casa descrita em JSON, sem planta (`casas/*.json`): `python3 projeto_eletrico.py casas/casa_media.json`.
