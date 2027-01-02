# Plano: onde paramos e o que vem a seguir (01/01/2027)

**Objetivo:** ler a planta do arquiteto e gerar sozinho o projeto elétrico, no padrão do AVA3 do Arthur. Serve para o
AVA3, para freelance e para o portfólio.

**Situação:** vai da planta até a prancha A1 com um comando, no Linux e no Windows. Casas de qualquer carga até 41 kW.

| Fase | O que entrega | Situação |
|---|---|---|
| 0. Proteger | tudo no `main` e testes automáticos | feita (PRs #15 e #16) |
| 1. Organizar os `.md` | `CLAUDE.md` curto e `docs/regras/` | feita (PR #17) |
| 2. Norma num lugar só | tabelas da NBR e da EDP em arquivo, por edição | feita (PR #18) |
| 3. Reparos | item 1 neste PR |
| 4. `--revisao` | a planta mudou: refaz só o necessário | |
| 5. As built | prancha do que foi executado | |
| 6. Reforma | levantamento do que já existe | |
| 7. Lista de materiais | quantidades em planilha | |

**Fase 3, em ordem**

1. ~~No máximo 4 circuitos por eletroduto e chuveiro em eletroduto próprio.~~ Feito.
2. ~~Queda de tensão por circuito.~~ Feito.
3. ~~Casa até 15 kW (mono e bifásica).~~ Feito.
4. ~~Cômodo com 3 luzes ou mais.~~ Feito.
5. ~~Textos da prancha do AVA3 e encostos.~~ Feito. Ficaram 8 cruzamentos de ramal ou tronco nas casas de teste (AVA3: 0).
6. Símbolo do chuveiro sem tomada; conferência das 2 tomadas acima da bancada.
7. `projeto_eletrico.py` não salva (rótulo "AR 12000 BTU").

**Perguntar ao professor Ralf:** ver o fim da tabela em `docs/historico/decisoes.md`.

Uma fase por PR; a próxima começa depois do merge do Arthur.
