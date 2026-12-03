# Amazon MVP — prévia local do checkpoint PCAD

Iteração local separada que combina os componentes visuais aproveitáveis do melhor
checkpoint Qwen 14B no PCAD com o fluxo estático estável do demo reduzido.

A interface usa a hierarquia visual reconhecível da Amazon: cabeçalho azul-marinho,
busca em destaque, navegação secundária, ações amarelas e catálogo em cartões claros.
É uma referência educacional, sem representar ou se conectar ao site real.

## Executar

Requer Python 3.11+ (sem pacotes adicionais). Na raiz do repositório:

```powershell
python -m http.server 4174 --bind 127.0.0.1 --directory deliverables/amazon-mvp-pcad-preview
```

Abra <http://127.0.0.1:4174>. Para encerrar, use `Ctrl+C` no terminal.

## O que funciona

- Busca por nome, categoria e tipo de produto.
- Filtros por categoria.
- Sacola com quantidades, remoção e subtotal.
- Sacola salva no `localStorage` do navegador.
- Checkout demonstrativo com confirmação local.
- Layout adaptado para celular e navegação por teclado.

O smoke test local confirmou a renderização dos 8 produtos, busca, sacola e checkout demonstrativo em desktop e celular.

## Limites desta versão

- Produtos e preços são dados ilustrativos; não representam estoque nem ofertas reais.
- Não há API, banco de dados, autenticação, cálculo de frete, pagamento ou envio de pedidos.
- A confirmação é local e não envia dados para nenhum serviço.
- Para zerar a sacola, remova os itens na interface ou limpe os dados locais do site no navegador.

## Proveniência

O conteúdo promocional e a composição visual foram derivados do componente
`sf.components.amazon.hero-banner.HeroBanner` aceito no run
`pcad-amazon-iterate-r3-qwen14b-explore09`. O catálogo e o carrinho usam a base
estática do demo reduzido para que a página rode mesmo com `HomePage`,
`ProductCard`, `ProductCollections` e `AmazonHeader` ainda incompletos no PCAD.
Esta adaptação local não conta como novas unidades aceitas pelo SLM.

As oito imagens locais foram reaproveitadas dos assets demonstrativos do bundle. A fonte indicada pelo bundle é DummyJSON; veja `projects/amazon-mvp/spec/scaffold/apps/storefront/public/images/home/SOURCES.md`. Não há chamadas de rede para imagens durante a execução.
