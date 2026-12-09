# PATCH NOTES — v0.7.0

Esta versão é um bloco de estabilização e produtividade. A aplicação passa a guardar projetos completos, recuperar trabalho automaticamente e executar renderizações pesadas fora da thread principal da interface.

## 1. Projetos completos

Foram adicionados os comandos:

- **Novo projeto**
- **Abrir projeto**
- **Guardar projeto**
- **Guardar projeto como**

O formato usado é:

```text
nome_do_projeto.tbp.json
```

O projeto guarda:

- imagens carregadas;
- categoria, headline e highlights de cada imagem;
- estado de seleção de cada imagem;
- configurações visuais individuais;
- pasta de exportação;
- item atualmente selecionado;
- configuração padrão do projeto.

Se uma imagem deixar de existir no caminho original, o projeto continua a abrir e o item é assinalado como erro, sem perder o texto ou as settings associadas.

## 2. Autosave e recuperação

As alterações relevantes ativam um autosave com debounce. A recuperação é guardada separadamente do projeto principal.

No arranque, quando existe uma recuperação mais recente, a app pergunta se o utilizador pretende restaurá-la.

## 3. Undo e redo

Foram adicionados:

- `Ctrl + Z` — desfazer;
- `Ctrl + Shift + Z` / atalho padrão do sistema — refazer.

O histórico acompanha o item atualmente editado e inclui:

- headline;
- highlights;
- categoria;
- seleção;
- settings visuais e tipográficas;
- reposicionamento da imagem;
- carregamento de presets.

O histórico é limitado a 120 estados para evitar crescimento ilimitado de memória.

## 4. Validação pré-exportação

Antes da exportação é apresentado um painel de validação com:

- imagens prontas;
- imagens com warnings;
- imagens com erros;
- detalhes por ficheiro.

São verificados, entre outros:

- headline vazia;
- ficheiro inexistente ou inválido;
- highlights não encontrados;
- fontes em fallback;
- resolução original baixa;
- headline, CTA ou watermark fora do canvas, quando existe geometria de preview disponível.

A exportação prossegue apenas com os itens sem erros.

## 5. Aplicação parcial de settings em lote

O painel **Definições visuais** permite agora escolher que grupo aplicar às imagens marcadas:

- Layout completo;
- Imagem principal;
- Watermark;
- Categoria e linha;
- Headline;
- Call-to-action;
- Gradiente;
- Tipografia.

Isto evita substituir configurações individuais que não pertencem ao grupo selecionado.

## 6. Dados em pasta de utilizador

Settings, presets, autosaves e logs deixam de depender da pasta de instalação.

No Windows são guardados em:

```text
%APPDATA%\TheBlackPlanetGenerator\
```

Estrutura principal:

```text
settings\
autosave\
logs\
```

Isto evita problemas de permissões quando a app for instalada em `Program Files` e preserva dados entre atualizações.

## 7. Renderização em background

Os previews e as exportações passam a ser processados através de `QThreadPool` / `QRunnable`.

Melhorias:

- a interface permanece responsiva durante o render;
- resultados antigos de preview são ignorados quando existe um pedido mais recente;
- exportação em lote ocorre em segundo plano;
- a exportação pode ser cancelada;
- progresso e estado por item são atualizados através de signals Qt.

## 8. Schema e compatibilidade

- Projetos usam `schema_version: 1`.
- Settings e presets passam a incluir versão de schema.
- O formato antigo de presets e settings da v0.6.0 continua a ser lido e é migrado de forma transparente.

## Atalhos principais

```text
Ctrl + N          Novo projeto
Ctrl + O          Abrir projeto
Ctrl + S          Guardar projeto
Ctrl + Shift + S  Guardar projeto como
Ctrl + Z          Desfazer
Ctrl + Shift + Z  Refazer
Ctrl + Shift + O  Adicionar imagens
Ctrl + E          Exportar marcadas
Delete            Remover imagem selecionada
```
