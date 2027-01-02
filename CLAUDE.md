# Regras do projeto elétrico (AVA3 — Arthur e Júllya)

Ferramenta que lê a planta do arquiteto (DXF/DWG) e gera o projeto elétrico até a prancha A1, no padrão do
Arthur (IFES), NBR 5410 e EDP-ES. Aqui fica só o que vale SEMPRE. O resto está em `docs/regras/`.

## Antes de mexer, ler o arquivo do assunto

| Vai mexer em... | Ler |
|---|---|
| conta, fio, disjuntor, FCA, queda de tensão, tamanho do eletroduto | `docs/regras/dimensionamento.md` |
| luz, tomada, interruptor, TUE, posição do QD, jardim | `docs/regras/pontos.md` |
| traçado dos eletrodutos, risquinhos, bocas, portas | `docs/regras/eletrodutos.md` |
| divisão de circuitos, quadro de cargas, EDP, unifilar, trifilar | `docs/regras/entrada-e-quadro.md` |
| símbolos, layers, textos, legenda, carimbo, escala, cotas, folha | `docs/regras/prancha.md` |
| leitura da planta, cômodos, unidade, DWG, comando único | `docs/regras/leitura-planta.md` |
| número de tabela da NBR, da EDP, de cabo ou eletroduto | `normas/*.json` (lido por `normas.py`) |
| condomínio (etapa separada, parada) | `docs/regras/condominio.md` |
| por que uma regra é assim, e quem decidiu | `docs/historico/decisoes.md` |
| resultados das casas já testadas | `docs/historico/casas-testadas.md` |

Onde paramos e o que vem a seguir: `PLANO.md`. Comentário no código que cita "CLAUDE.md" vale para `docs/regras/`.

## Regras de ouro

1. **Não inventar valor.** Faltou dado: perguntar. No desenho, dado desconhecido sai como `?????`.
2. **A escala e os dados do carimbo quem informa é o Arthur.** Nunca escolher por conta própria.
3. **I_P < I_D < I_C** em todo circuito, com I_C = I0 × FCA × FCT.
4. **Primeiro a casa, depois o condomínio**, como etapa separada.
5. **Nada sobre nada:** texto, risquinho, eletroduto, símbolo e porta separados. Precisão milimétrica.
6. Caderno antigo do Arthur: copiar o MÉTODO e o jeito de desenhar; os VALORES vêm destas regras.
7. Se tiver certeza de que o Arthur errou, corrigir e explicar o porquê (pedido dele).
8. O projeto gerado precisa ser conferido e assinado por responsável técnico habilitado.

## Arquivos que não se alteram

- `referencia/AVA3_RESIDENCIAL_2026_ARTHUR.dxf`: SOMENTE LEITURA.
- A planta do arquiteto: trabalhar sempre numa cópia.
- `C:\CAD` no PC do Arthur (tem o `BACKUP_AVA3.dwg`): avisar o que vai mudar antes de mexer.
- `windows_original/`: versão antiga do Windows, guardada. Não apagar.
- Plantas de terceiros não entram no repositório, que é público. Normas em PDF também não.

## Git

- Trabalho novo numa branch a partir do `main`, com PR. **O merge é sempre do Arthur.**
- Commits com o nome dele (arthur4tutu).

## Rodar e testar

Linux: `python3`. Windows do Arthur: **`py -3.12`** (escrever sempre a versão no comando).

```
python3 projeto.py planta.dxf --escala 1:50 --tues lista.json --carimbo carimbo.json   # projeto completo
python3 testes/testar.py                                                               # antes de cada commit
```

- Resultado em `projetos/<nome>/`. Mudou de propósito? Conferir as diferenças e rodar o teste com `--atualizar`.
- O teste usa o FCA do quadro: não acusa trecho com circuitos demais (ver `dimensionamento.md`).
- Programa novo que mede ou desenha texto: `import fontes_fixas` logo depois do `ezdxf`. Com as fontes do PC,
  cada computador dava um resultado.
- Número de tabela da norma só em `normas/`. Programa não tem cópia: usa `normas.I0_2C`, `normas.fca(n)` etc.
- Conferir por imagem, com zoom, antes de entregar.

## Como escrever regra nova

- No arquivo do assunto, uma vez só, no presente e sem história. A história vai para `decisoes.md`, com a data.
- Regra aprovada que o programa ainda não faz leva a marca **[FALTA PROGRAMAR]**.
- Regra que muda: trocar o texto antigo, não escrever outra embaixo.
