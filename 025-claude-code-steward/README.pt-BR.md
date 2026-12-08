# Claude Code depois do PR: o que delegar ao agente?

[Read in English](README.md) · [Aula e vídeo na Knowvore](https://knowvore.com/pt-br/025/)

O PR já está aberto. Um check falha enquanto você trabalha em outra tarefa. No guia de Addy Osmani para o Claude.dev, o Claude Code pode assumir parte desse acompanhamento. A Knowvore usou a ideia em uma simulação de CI com um filtro de chamados. [Guia original](https://claude.dev/blog/the-work-after-you-open-a-pr/).

## Escolha o comando pelo estado do PR

| Situação | Comando | O que esperar |
|---|---|---|
| Quero revisar as mudanças antes de pedir revisão | `/code-review` | Investiga potenciais bugs e mostra os achados. |
| Quero revisar a mudança e dar início ao fluxo do PR | `/ship` | Pode preparar commit, fazer push, abrir o PR e acompanhar os checks. Confira a árvore de trabalho antes. |
| Já tenho um PR meu e quero acompanhá-lo | `/steward` | Na branch do PR, inicia o acompanhamento sem uma nova rodada inicial de revisão. |

Para experimentar em um PR seu no GitHub, confira se a branch está selecionada e leia `/steward terms`. Rode `/steward` e acompanhe quais checks falham e quais mudanças aparecem. O acompanhamento pode fazer push de correções. Use `/steward stop` para encerrá-lo. Antes do merge, confira o diff, a evidência do teste e os requisitos de aprovação do repositório. [Documentação oficial](https://code.claude.com/docs/en/ship-command).

## Reproduza a falha em dois comandos

Baixe [check_fila.py](check_fila.py), que usa apenas a biblioteca padrão. Rode na pasta onde salvou o arquivo.

```bash
python3 check_fila.py antes
python3 check_fila.py depois
```

O primeiro comando deve falhar. Na fila de exemplo, o chamado nº 42 aguarda uma resposta e ainda precisa aparecer. O filtro inicial reconhece apenas os chamados novos. O segundo comando aceita os dois estados ativos e continua excluindo o chamado resolvido. Na revisão, procure a mudança de condição e o teste que exige o nº 42 no resultado.

O teste local reproduz a regressão e a correção. O acompanhamento pelo Claude Code é encenado no vídeo. Para adoção em equipe, o guia também cobre critérios duráveis de revisão, skills de verificação e proteção da branch. [Guia de adoção](https://claude.dev/blog/the-work-after-you-open-a-pr/#across-your-teams-prs).
