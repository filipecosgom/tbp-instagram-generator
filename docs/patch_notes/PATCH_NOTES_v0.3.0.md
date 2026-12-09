# Patch 0.3.0

## Manipulação direta da imagem no preview

- A imagem principal pode agora ser arrastada diretamente na previsualização.
- O movimento é convertido para coordenadas reais do canvas de 1080 × 1350 px.
- Os campos **Deslocamento X** e **Deslocamento Y** são atualizados durante o arrasto.
- A posição é guardada individualmente na configuração da imagem selecionada.
- O cursor muda para uma mão fechada durante a operação.

## Preview automático com controlo de desempenho

- Foi acrescentada a opção **Preview automático**, ativa por predefinição.
- Alterações nos campos visuais são atualizadas após um debounce curto.
- Alterações de texto usam um atraso ligeiramente maior para evitar renders a cada tecla.
- Durante o arrasto, a atualização é limitada a uma frequência controlada para impedir filas de renders.
- O botão **Atualizar preview** continua disponível.
- O preview automático pode ser desativado em computadores mais lentos.

## Otimização do motor de renderização

- A imagem de origem é mantida em cache enquanto estiver em uso.
- O fundo desfocado é reutilizado quando apenas as coordenadas mudam.
- A imagem principal redimensionada é reutilizada quando apenas X/Y mudam.
- O gradiente, textos e elementos gráficos são guardados numa camada de overlay reutilizável.
- Uma alteração apenas de posicionamento deixa de recalcular wrapping, tipografia, gradiente e blur.

Num benchmark local de desenvolvimento, depois do primeiro render, alterações apenas de X/Y passaram de aproximadamente 120 ms para cerca de 15 ms por render. O valor real depende do computador e da imagem.

## Painel de definições responsivo

O separador **Definições visuais** passa a reorganizar automaticamente os grupos:

- uma coluna em áreas estreitas;
- duas colunas em larguras médias;
- três colunas quando existe espaço suficiente.

Os grupos foram mantidos por função:

- imagem principal;
- watermark;
- categoria e linha;
- headline;
- call-to-action;
- gradiente.

## Overlays de diagnóstico

Foi acrescentado o botão **Mostrar overlays / Ocultar overlays**.

Os overlays são apresentados apenas na previsualização e identificam:

- limites da imagem principal;
- watermark;
- categoria;
- linha divisória;
- área útil da headline;
- caixa efetiva da headline;
- call-to-action.

Cada elemento mostra coordenadas X/Y e dimensões em píxeis. Os overlays nunca são incluídos no PNG exportado.

## Compatibilidade

- Mantém compatibilidade com os projetos criados nas versões 0.1.x e 0.2.0.
- Mantém suporte para `BigShoulders-Bold.ttf`, `Poppins-SemiBold.ttf` e `Serithai-Regular.ttf`.
- O patch não substitui nem remove a pasta `app/assets/fonts/`.

## Testes

Resultado automatizado:

```text
30 passed
```

Foram acrescentados testes para:

- arrasto e conversão de coordenadas do preview;
- sincronização dos offsets X/Y com o painel;
- preview automático e modo manual;
- reorganização responsiva em uma, duas e três colunas;
- overlays;
- geometria devolvida pelo renderer;
- cache das camadas fotográficas e gráficas.
