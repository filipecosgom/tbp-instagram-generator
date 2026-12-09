# Patch Notes v0.10.0

## Interface e organização
- O painel **Definições Slide 2** passa a reorganizar automaticamente os grupos em 1, 2 ou 3 colunas, tal como o painel do Slide 1.
- Todos os ficheiros `PATCH_NOTES_v*.md` foram movidos da raiz para `docs/patch_notes/`.
- Foi criada a pasta `saved_projects/` na raiz da aplicação.
- `saved_projects/` passa a ser a localização predefinida dos diálogos **Guardar projeto como** e **Abrir projeto**.

## Drag & drop de elementos
- O preview permite agora arrastar diretamente os elementos visuais.
- Os valores X/Y correspondentes são atualizados imediatamente nas respetivas caixas de definições.

### Slide 1
- imagem principal;
- watermark;
- categoria;
- linha divisória;
- headline;
- CTA.

### Slide 2
- fundo desfocado;
- watermark;
- headline;
- linha divisória;
- corpo do resumo;
- QR code;
- crédito/autoria.

## Seleção e remoção de imagens
- A ação foi renomeada para **Remover marcadas**.
- A remoção utiliza agora todas as linhas com visto, em vez de apagar apenas a linha atualmente selecionada.
- É apresentada confirmação com o número total de imagens a remover.
- Quando não existem linhas marcadas, a ação usa a linha atualmente selecionada como fallback.

## Correção dos destaques do Slide 2
- Corrigido o matching parcial que podia destacar letras ou palavras curtas por estarem contidas dentro de uma expressão marcada.
- Exemplo corrigido: com `SUNN O))); SERRALVES`, a palavra seguinte `A` já não fica laranja.
- O matching passa a respeitar tokens e expressões completas.

## Projetos
- Schema de projeto atualizado para **v4**.
- Projetos antigos continuam a abrir com os novos offsets a zero.
- As novas posições X/Y ficam incluídas em projetos, autosave e undo/redo.

## Testes
- **69 testes automatizados aprovados**.
