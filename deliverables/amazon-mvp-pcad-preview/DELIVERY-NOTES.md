# Notas da prévia PCAD

- Recorte aprovado: catálogo, busca, filtros, sacola persistente no navegador e checkout simulado.
- A revisão visual usa cabeçalho `#131921`, navegação `#232f3e`, busca `#febd69`,
  acento `#ff9900` e ações `#ffd814`, mantendo o aviso de demonstração educacional.
- O loop PCAD separado processa somente 38 unidades da closure visual; seu código
  gerado continua contabilizado à parte e não altera a proveniência deste demo.
- Implementação isolada em `deliverables/amazon-mvp-pcad-preview/`; não altera os
  workspaces experimentais nem o demo lite.
- A composição promocional, os textos de campanha e a navegação foram derivados
  do checkpoint `pcad-amazon-iterate-r3-qwen14b-explore09`. Componentes ainda em
  stub foram substituídos pelo HTML estático já validado para permitir execução.
- A interface e a lógica de carrinho/checkout foram montadas como demo, não pelo harness e não devem ser contabilizadas como sucesso do Qwen. O formatador BRL reaproveita a unidade aceita `sf.features.home.catalog-mock.formatBRL` de r1.
- Verificação local no navegador: servidor HTTP respondeu 200; renderizou 8 produtos; adicionar à sacola, busca por "mixer", checkout simulado e limpeza do carrinho funcionaram. Capturas desktop 1440px e mobile 390px conferidas; sem overflow horizontal no mobile.
- O painel diagnóstico Slurm `839249` foi cancelado ainda `PENDING`, com tempo de execução zero, porque deixou de ser o caminho da entrega reduzida. O progresso dos experimentos anteriores continua preservado em `pcad/results/b2/`.
- Para executar, siga o README. Não requer Node, pnpm, banco de dados ou acesso ao PCAD.
