# Patch Notes v0.11.0

## Carrossel com até 10 slides

- Adicionado suporte estrutural e de exportação para **Slides 3–10**.
- Slides de galeria podem conter uma ou duas fotografias.
- A exportação cria uma sequência coerente `_slide1.png` até `_slideN.png`.

## Imagem Base e Galeria

- A lista de imagens passa a distinguir:
  - **Base (Slides 1–2)**;
  - **Galeria (Slides 3–10)**.
- Só pode existir uma imagem base.
- A primeira fotografia importada é definida automaticamente como Base.
- As restantes são disponibilizadas na Galeria.
- Adicionados os comandos:
  - **Definir como base**;
  - **Adicionar à Galeria**;
  - **Remover marcadas**.
- Corrigida e reforçada a remoção baseada nos vistos, incluindo atualização das montagens afetadas.

## Montagem sugerida

- Novo botão **Montagem sugerida**.
- A orientação é determinada pelas dimensões da fotografia.
- Regras automáticas:
  - duas horizontais → composição empilhada;
  - duas verticais → composição editorial assimétrica;
  - imagem horizontal isolada → largura total com fundo blur;
  - imagem vertical isolada → imagem integral e centrada;
  - quantidade ímpar → a fotografia sobrante fica sozinha.
- Nenhuma montagem aplica crop destrutivo ou distorção de proporção.
- Máximo de oito slides de galeria; fotografias excedentes permanecem disponíveis e é mostrado um aviso.
- Uma fotografia da montagem pode ser trocada clicando nela no preview ou através do painel **Definições Galeria**.

## Slide 2

- O fundo do Slide 2 passa a partir da composição fotográfica do Slide 1 e acompanha em tempo real:
  - escala da imagem;
  - deslocamento X;
  - deslocamento Y;
  - tratamento de background do Slide 1.
- A linha divisória do Slide 2 passa a ter controlos de:
  - X;
  - Y;
  - largura;
  - espessura.
- A headline pode:
  - herdar a headline do Slide 1;
  - usar texto próprio quando a sincronização é desativada.
- QR code com deslocamento independente em X e Y.

## Watermark do fotógrafo

- Nova watermark vertical no lado esquerdo.
- Leitura de baixo para cima.
- Disponível no Slide 1, Slide 2 e individualmente em cada Slide 3–10.
- Checkbox independente por slide.
- Texto editável por slide.
- Herda o campo de autoria quando o texto próprio está vazio.
- Usa `PHOTOGRAPHER` como placeholder quando não existe autoria.

## Interface

- Todos os controlos numéricos dos painéis visuais foram substituídos por sliders horizontais com valor visível.
- Sliders compatíveis com a roda do rato.
- O dropdown de slides foi substituído por uma coluna vertical com dez botões.
- Os botões mostram miniaturas depois de cada slide ser renderizado.
- A lista de imagens e os separadores de edição encontram-se num splitter vertical redimensionável.
- Painéis Slide 1 e Slide 2 mantêm reflow responsivo em 1, 2 e 3 colunas.
- Novo separador **Definições Galeria**.

## Persistência

- Schema de projeto atualizado para **v5**.
- Projetos e autosave passam a guardar:
  - papéis Base/Galeria;
  - headline própria do Slide 2;
  - montagens dos Slides 3–10;
  - watermarks por slide;
  - novas definições e posições.
- Projetos antigos continuam a ser migrados; quando não existe papel Base, a primeira imagem assume essa função.

## Testes

- 59 testes core/renderer executados com sucesso no ambiente de entrega.
- 30 testes de GUI preparados, incluindo seleção Base/Galeria, remoção por vistos, sliders, splitter, botões de slides e montagens.
- A suite GUI não pôde ser executada neste ambiente porque o runtime não disponibiliza PySide6; o código completo passou `compileall`.
