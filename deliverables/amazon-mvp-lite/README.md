# Amazon MVP Lite — demonstração local

Protótipo executável de uma jornada curta de compra: explorar o catálogo, buscar ou filtrar produtos, adicionar itens à sacola e concluir uma compra simulada.

A interface usa a hierarquia visual reconhecível da Amazon: cabeçalho azul-marinho,
busca em destaque, navegação secundária, ações amarelas e catálogo em cartões claros.
É uma referência educacional, sem representar ou se conectar ao site real.

## Executar

Requer Python 3.11+ (sem pacotes adicionais). Na raiz do repositório:

```powershell
python -m http.server 4173 --bind 127.0.0.1 --directory deliverables/amazon-mvp-lite
```

Abra <http://127.0.0.1:4173>. Para encerrar, use `Ctrl+C` no terminal.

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

Este é um demo reduzido separado do bundle experimental original. A interface e a lógica de carrinho/checkout foram montadas para entregar um fluxo executável; **não contam como unidades implementadas pelo SLM**. O formatador de moeda reaproveita a unidade aceita `sf.features.home.catalog-mock.formatBRL` da execução r1. O workspace e os resultados r1 do harness permanecem preservados em `projects/amazon-mvp/runs/pcad-qwen25-7b-r1/`.

As oito imagens locais foram reaproveitadas dos assets demonstrativos do bundle. A fonte indicada pelo bundle é DummyJSON; veja `projects/amazon-mvp/spec/scaffold/apps/storefront/public/images/home/SOURCES.md`. Não há chamadas de rede para imagens durante a execução.
