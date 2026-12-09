# PATCH NOTES — v0.5.0

## Novidades principais

### 1) Seletor de fontes por elemento
Foi adicionada seleção individual de fonte para:
- Headline
- Categoria (`NEWS`, `REPORT`, etc.)
- CTA — texto esquerdo (`Read about it here`)
- CTA — domínio (`theblackplanet.org`)
- Watermark (`@THEBLACKPLANET_ZINE`)

A aplicação analisa automaticamente a pasta `app/assets/fonts/` e apresenta cada fonte no painel **Definições visuais**.

### 2) Suporte a múltiplas variantes da mesma família
Agora é possível colocar várias variantes `.ttf` / `.otf` na pasta de fontes e escolhê-las manualmente.
Isto permite usar pesos e estilos diferentes (por exemplo Regular, Medium, SemiBold, Bold) para cada elemento do layout.

### 3) Novos controlos tipográficos
Foram adicionados controlos para:
- tracking do watermark
- tracking da categoria
- tracking do CTA esquerdo
- tracking do domínio do CTA
- tracking da headline
- escala horizontal da headline
- escala vertical da headline

Isto ajuda a aproximar a composição do design original quando a família tipográfica não coincide exatamente com a referência.

### 4) Renderização tipográfica melhorada
A renderização foi atualizada para suportar:
- escolha manual de fonte por elemento
- tracking por carácter
- headline com escala horizontal/vertical
- medição do CTA com fontes diferentes no texto esquerdo e no domínio
- persistência correta da seleção de fontes no painel

## Compatibilidade
- Continua a funcionar com fallback automático quando faltam fontes.
- Continua compatível com instalações anteriores.
- A pasta `app/assets/fonts/` não é alterada pelo patch.
