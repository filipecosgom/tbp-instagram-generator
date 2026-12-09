# Patch 0.2.0

## Alterações visuais

- Removido o antigo limite rígido de 260/320 px da headline.
- A headline passa a ser ancorada à parte superior do CTA.
- Headlines curtas e médias deixam de ser empurradas desnecessariamente para cima.
- A distância predefinida entre a headline e o CTA passa a ser 24 px.
- A categoria e a linha divisória foram deslocadas para baixo para aproximar o resultado do design final fornecido.
- Corrigida a origem vertical da fonte da headline, para que o gap visual corresponda ao valor calculado.
- A seta do CTA passa a ser desenhada vetorialmente e deixa de aparecer como um quadrado quando a fonte não possui o carácter `→`.

## Painel de definições visuais

Foi acrescentado o separador **Definições visuais**, com controlos por imagem para:

- escala e posicionamento X/Y da imagem principal;
- desfoque e escurecimento do fundo;
- margens e tamanho do watermark;
- posição e tamanho da categoria;
- posição, largura e espessura da linha divisória;
- margens, limite superior, gap, offset, tamanhos e espaçamento da headline;
- posição, tamanho e espaçamento do CTA;
- dimensões da seta;
- stops principais do gradiente.

Também foram acrescentados:

- **Repor predefinições**;
- **Aplicar layout às marcadas**;
- botão de atualização do preview dentro do painel.

## Imagem principal

A predefinição mantém o comportamento da versão anterior:

- escala proporcional para 1350 px de altura;
- centragem horizontal;
- posicionamento inicial no topo;
- fundo desfocado para preencher áreas não cobertas.

A escala e os offsets podem agora ser ajustados manualmente.

## Compatibilidade das fontes

Mantém suporte explícito para:

- `BigShoulders-Bold.ttf`;
- `Poppins-SemiBold.ttf`;
- `Serithai-Regular.ttf`.

O patch não substitui nem remove a pasta `app/assets/fonts/`.

## Testes

Resultado:

```text
23 passed
```
