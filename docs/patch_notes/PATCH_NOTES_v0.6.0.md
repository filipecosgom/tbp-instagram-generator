# PATCH NOTES — v0.6.0

## Novidades principais

### 1) Presets tipográficos e de layout
Foi adicionado um sistema de presets no separador **Definições visuais**.

Agora é possível:
- carregar presets incorporados;
- guardar o layout atual como preset personalizado;
- apagar presets personalizados;
- aplicar um preset ao item atual e depois, se desejado, usar **Aplicar layout às marcadas**.

### 2) Guardar settings para reutilização futura
Foi adicionada persistência de configurações para facilitar o trabalho no futuro.

A app passa a suportar:
- **última configuração usada** (guardada automaticamente);
- **configuração padrão de arranque** (guardada manualmente pelo utilizador);
- carregamento dessa configuração padrão em sessões futuras;
- novas imagens a herdarem automaticamente a configuração padrão guardada.

### 3) Presets incorporados
Foram incluídos presets de arranque:
- `Predefinição padrão`
- `TBP Slim Headline`
- `TBP Slim + Tight CTA`
- `TBP Report Compact`

Estes presets servem como ponto de partida e podem ser combinados com as escolhas manuais de fonte.

### 4) Melhorias estruturais
- novo módulo `settings_store.py` para gerir presets e settings persistentes em JSON;
- atualização do painel de definições para suportar presets e sessão;
- atualização da janela principal para integrar presets, default settings e autosave da última configuração.

## Onde são guardadas as settings
Na pasta local do projeto:
- `user_data/presets.json`
- `user_data/session.json`
- `user_data/startup_default.json`

## Recomendações de fontes
Para aproximar melhor o visual do design original, é recomendável colocar várias variantes em `app/assets/fonts/`, por exemplo:

### Headline (Big Shoulders Display)
- BigShouldersDisplay-Regular.ttf
- BigShouldersDisplay-Medium.ttf
- BigShouldersDisplay-SemiBold.ttf
- BigShouldersDisplay-Bold.ttf

### Categoria / CTA (Poppins ou equivalente)
- Poppins-Regular.ttf
- Poppins-Medium.ttf
- Poppins-SemiBold.ttf

### Watermark
- Serithai-Regular.ttf

Isto permite escolher pesos mais adequados para cada elemento sem depender de um único ficheiro por família.
