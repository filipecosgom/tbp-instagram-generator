# Patch 0.4.0

## Novas funcionalidades

- Controlo de zoom do preview entre 10% e 400%.
- Presets de 25%, 50%, 75%, 100%, 125%, 150%, 200%, 300% e 400%.
- Modo **Fit/Ajustar** para mostrar toda a composição.
- Botão **100%** para visualização em tamanho real.
- Zoom através de `Ctrl + roda do rato`, ancorado à posição do cursor.
- Duplo clique para alternar entre Fit e 100%.
- Pan da vista ampliada com `Espaço + arrastar` ou botão central do rato.
- Separação entre pan da vista e arrasto da imagem principal: navegar no preview não altera X/Y.
- Percentagem atual sincronizada em tempo real com o controlo da interface.

## Compatibilidade

O patch deve ser extraído sobre a versão 0.3.0. A pasta `app/assets/fonts/` não é alterada.

## Testes

33 testes automatizados aprovados, incluindo zoom, limites, Fit, tamanho real, pan e sincronização dos controlos.
