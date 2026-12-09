# Patch 0.1.1

## Alterações

- A fotografia principal passa a ser escalada proporcionalmente até ocupar exatamente 1350 px de altura.
- A fotografia fica posicionada no topo e centrada horizontalmente.
- Imagens largas, incluindo 16:9, são recortadas simetricamente nas laterais.
- Imagens estreitas ou verticais mantêm o rácio original e usam o fundo desfocado nas áreas laterais.
- O gradiente continua a ser aplicado sobre toda a composição.
- Foram adicionados os nomes exatos das fontes:
  - BigShoulders-Bold.ttf
  - Poppins-SemiBold.ttf
  - Serithai-Regular.ttf
- Versão atualizada para 0.1.1.
- 18 testes automatizados aprovados.

## Aplicação do patch

Extraia o conteúdo deste ZIP sobre a pasta da versão 0.1.0 e aceite substituir os ficheiros existentes.

A pasta `app/assets/fonts/` não é alterada pelo patch, pelo que as fontes que já colocou localmente permanecem intactas.
