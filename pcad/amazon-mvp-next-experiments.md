# Amazon MVP: análise das falhas e próximos experimentos

Análise de 2026-11-19, sobre `pcad-qwen25-7b-r1`. Este documento define os
experimentos. A execução subsequente está registrada em
[B2-STATUS.md](B2-STATUS.md). A execução r1 permanece intacta.

## Evidências e conclusão

Foram examinados os contratos, os resultados e as respostas dos **207 candidatos
das 23 unidades escaladas**: três tentativas com três amostras por unidade.
As contagens e os caminhos de cada evidência estão em
[amazon-mvp-r1-failures.json](amazon-mvp-r1-failures.json).
Os artefatos originais ficam em
[`state/attempts/`](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/state/attempts/).

| Etapa de reprovação | Candidatos |
|---|---:|
| Testes | 186 |
| Imports | 13 |
| Sintaxe | 6 |
| Assinatura | 2 |

Essas chamadas consumiram 490.323 tokens de entrada, 108.000 de saída e 682,386 s
de latência somada de inferência. Não incluem o custo das unidades aceitas.
O quadro indica falhas semânticas e dificuldade de corrigir o próprio código,
mas não permite atribuir todas as reprovações à unidade indicada pelo harness.

**O principal achado é uma dependência aceita incorretamente.**
`DEALS_OF_THE_DAY`, na primeira e na última amostra, contém literalmente a
expressão exigida pelo contrato. A falha está no helper aceito `varied`, que não
tem testes próprios: ele preenche um Map com o primeiro produto de cada glyph,
depois apaga essas entradas e devolve apenas produtos repetidos. Uma reprodução
local do código aceito, transpilado com TypeScript, produziu `[echo2]` para
`[echo1, echo2, tv]`; o contrato exige `[echo1, tv, echo2]`.
Portanto, tentar corrigir apenas a declaração consumiria chamadas sem reparar a
causa. Outras unidades aceitas podem ter problemas semelhantes; isso ainda não
foi auditado exaustivamente.

O replay original passou em 378 unidades e 44 milestones, o que confirma que o
pipeline consegue executar a referência. Isso não demonstra que a atribuição de
falhas ou a cobertura de cada unidade gerada esteja correta.

## Diagnóstico das 23 unidades

Os identificadores completos e os arquivos de contrato estão no JSON. Os
impactos abaixo são descendentes atualmente bloqueados no grafo `uses` + `after`,
não o número garantido de unidades recuperadas. Há sobreposição entre eles.

| Unidade | Evidência observada e causa provável | Impacto | Experimento relevante |
|---|---|---:|---|
| `ProductImage` | Após erro de uma foto, retorna glyph se ele existe. O contrato exige placeholder nesse caso; glyph só se não houver foto. Apenas duas respostas distintas em nove candidatos. | 64 | Modelo; feedback |
| `authClient` | O `catch` envolve também os erros HTTP lançados pelo próprio cliente; converte validação e credenciais inválidas em erro de rede. JSON inválido também não recebe o fallback exigido. | 53 | Modelo; feedback |
| `pageWindow` | Mantém 24 e 25 em `pageWindow(25, 20)`, embora só deva manter páginas entre 1 e 20. | 52 | Modelo; feedback |
| `CorporateBody` | Falta o header com h2 nos blocos que não são split/cta. O teste recebe apenas parte dos títulos, inclusive sem o título de FAQ. Houve também dois erros de sintaxe. | 27 | Modelo; feedback |
| `productPresentation` | Trata `image`, que é `{src, alt}`, como string, produzindo `src: {src, alt}` e substituindo o alt da fixture pelo nome do produto. | 20 | Modelo; feedback |
| `accountClient` | Passa objeto diretamente em `fetch.body`, sem `JSON.stringify`. Uma tentativa posterior importa `node-fetch`, proibido e desnecessário no browser. | 9 | Modelo; feedback |
| `checkoutClient` | Define um helper chamado `fetch` e chama esse mesmo helper no corpo: recursão infinita em vez da API global. O feedback final é dominado pelos sintomas de stack overflow. | 8 | Modelo; feedback |
| `CustomerArticle` | Trata `CUSTOMER_PAGE_ORDER: CustomerPageKey[]` como array de objetos e lê `item.group/key/href`. Também exclui a página atual, apesar de precisar marcá-la no sidebar. | 8 | Modelo; feedback; checagem de tipos |
| `searchTokens` | Descarta palavras de uma letra mesmo quando são as únicas. Na última resposta, `/\p{L}\p{N}/u` exige letra seguida de número, em vez de implementar a condição global descrita. | 5 | Modelo; feedback |
| `summarize` | Conta os baselines duas vezes e monta distribuição incorreta; count esperado 5510 vira 11018. Um candidato atingiu o limite de 512 tokens, mas oito terminaram normalmente. | 5 | Modelo; feedback; limite de saída |
| `formatCardNumber` | Regex `/\d{4}(?=\d)/g` perde o último grupo; 16 dígitos viram três grupos de quatro. | 5 | Modelo; feedback |
| `formatPurchaseDate` | Usa `toUpperCase()` no mês inteiro: `JAN`/`DEZ` em vez de `Jan`/`Dez`, exigidos pelo contrato e exemplos. | 5 | Modelo; feedback |
| `cartClient` | Envia `{}` nos headers de requests sem corpo e deixa escapar a exceção do parse de JSON. Dois candidatos foram cortados em 512 tokens. | 4 | Modelo; feedback; limite de saída |
| `orderYear` | Recria formatter sem `America/Sao_Paulo`, ignorando `yearOnly` já disponível. No limite do ano, 2026 em vez de 2025. Seis candidatos tentam importar `date-fns-tz`, não permitido. | 4 | Modelo; feedback |
| `parseBrowseParams` | Usa `[0]` também para valores string, lendo só o primeiro caractere; chama helper com undefined sem tratá-lo. | 3 | Modelo; feedback; checagem de tipos |
| `DEALS_OF_THE_DAY` | A expressão pedida está correta; `varied`, já aceito, viola seu contrato e elimina os primeiros produtos de cada glyph. Falha de dependência/cobertura, não evidência suficiente de erro da declaração. | 3 | Cobertura de dependências, antes de nova geração |
| `priceLabel` | Não implementa o ramo `min === 0` para um teto conhecido: produz `R$ 0 a R$ 50` em vez de `Até R$ 50`. Também houve imports proibidos. | 2 | Modelo; feedback |
| `rankRelated` | Compara `sharedCategories` ausente sem aplicar default 1. Usa `return` dentro de `forEach` para tentar parar, mas retorna mais itens que o limite. Inventa campos fora dos tipos disponíveis. | 2 | Modelo; feedback; checagem de tipos |
| `AccountIssues` | Renderiza `IssueText` diretamente em blocos text, embora possa ser array com objetos `{text, href}`. React rejeita esses objetos como children. O helper com useId também merece verificação das regras de Hooks. | 1 | Modelo; feedback; checagem de tipos |
| `PaymentTransactions` | Inverte nomes dos parâmetros do comparador, mas mantém a expressão literal `b.placedAt.localeCompare(a.placedAt)`: o efeito passa a ser ordenação ascendente. | 1 | Modelo; feedback |
| `variantDimensions` | Exige igualdade também na dimensão sendo trocada e usa `memberOption.member`, campo que não existe. Perde escolhas e o fallback para a primeira variante compatível. | 1 | Modelo; feedback; checagem de tipos |
| `productReviews` | Marca como own apenas reviews do produto atual, perdendo reviews próprios dos irmãos. Omite o tratamento de fetch rejeitado e detalhes da query; testes falham com API down. | 1 | Modelo; feedback |
| `SellLanding` | h1 contém dois espaços entre trechos separados por br, em vez do texto exato exigido. Há warnings de keys repetidas; esses warnings, isoladamente, não são o motivo da reprovação registrada. | 1 | Modelo; feedback |

As cinco primeiras unidades alcançam **99 dos 122 bloqueados**, pela união dos
descendentes, sem somar impactos sobrepostos. Elas são a primeira prioridade de
observação, mas todas as 23 entram no painel para evitar escolher apenas casos
favoráveis.

## Limites da evidência

- **100/207 erros registrados contêm truncamento**. `trim_output` preserva a
  cauda de aproximadamente `700 * 3,5 = 2450` caracteres, não 700 tokens medidos.
  Logs de DOM e stacks podem esconder a asserção principal. Aumentar esse limite
  é uma hipótese a testar, não uma correção comprovada.
- Só **3/207 candidatos** terminaram por `length`, em `summarize` e `cartClient`.
  Aumentar todas as saídas não explica os outros 204 candidatos. O quarto corte
  da execução inteira foi em `CustomerIcon`, que acabou aceito.
- A janela efetiva foi 32768, e o maior prompt observado na execução inteira
  foi 6036 tokens. Não há evidência de estouro do contexto nessas 23 unidades.
- As assinaturas e tipos aparecem nos prompts, mas o teste de TypeScript do
  projeto não roda em cada candidato. Vitest/Jest conseguem executar código com
  erros de tipo. `strict_annotations` verifica anotações; não substitui `tsc`.
- Não foi demonstrada incompatibilidade de uma asserção com o original nesses
  casos. Não reduzir asserções, liberar imports novos ou copiar implementações
  do original para fazer as unidades passarem.

## Preparação obrigatória: revisão b2 de avaliação

Antes de gastar GPU, criar uma variante do bundle, preservando b1/r1:

1. Acrescentar testes próprios de `varied`: glyphs únicos, glyph repetido,
   exclusões por identidade, ordem, limite e ausência de mutação. O código de
   referência deve passar; o código r1 deve falhar. Revisar também os testes das
   outras dependências diretas das 23 unidades, começando pelas sem teste próprio.
   Gerar o helper novamente pelo SLM; não corrigi-lo manualmente.
2. Verificar a coerência contrato/teste/tipos nas 23 unidades. Preservar assertions
   atuais. Qualquer alteração de descrição deve ser comum a todos os braços e
   registrada como mudança do benchmark, não atribuída ao modelo.
3. Repetir validate, equivalência, suíte do harness e replay original completo
   na variante. Exigir 378/378 e 44/44 antes de geração definitiva.
4. Não plugar `tsc` do monorepo inteiro como filtro de cada unidade: stubs e
   dependentes ainda incompletos podem reprovar código válido. Definir uma
   verificação por módulo com diagnóstico localizado e testar contra o scaffold
   incompleto antes de torná-la gate. Até lá, manter typecheck/build finais e
   reportar falhas separadamente, como em r1.

Esta etapa mede qualidade da avaliação. O resultado antigo de 61,6% continua
reportado com a revisão b1; resultados b2 não devem substituir retrospectivamente
as métricas de r1.

## Painel diagnóstico e controles

O painel tem as 23 unidades, mais `varied` como sentinela de dependência. Para
cada alvo, usar workspace independente, criado a partir do scaffold e do mesmo
snapshot r1 de dependências aceitas, sem resposta anterior do alvo. Referências
originais não entram no namespace do modelo. Toda dependência semântica necessária
deve estar aceita; `--unit` não gera automaticamente a closure de dependências.

Dois estratos devem ser registrados: dependências r1 intactas, para reproduzir
contaminação; e dependências validadas por testes b2, para medir o alvo. Usar o
mesmo snapshot em cada braço de um estrato. Se uma dependência não passar,
classificar o alvo como inconclusivo nesse estrato, sem trocar silenciosamente
a dependência. Não somar resultados desse painel aos 233 aceitos de r1.

Executar três repetições independentes por braço/unidade, com run_names novos,
sem reaproveitar candidatos entre braços. Registrar seeds se o runtime oferecer
controle verificado; não declarar determinismo com base apenas na temperatura.
O painel foi escolhido após observar as falhas: seus resultados são exploratórios,
não uma estimativa imparcial da taxa de sucesso do projeto.

## Experimentos definidos

Valores comuns: contexto efetivo 32768, backend openai/Ollama 0.40.16,
temperatura 0,2, exploration 0,7, samples 3, max_attempts 3, lazy, regression
related e sanitize mantido. No painel, usar max_milestone_repairs 0 em todos os
braços para não gerar código fora dos alvos; na rodada completa, restaurar 6.
Congelar código, bundle,
prompts, quantização e hardware dentro de cada comparação.

| Braço | Mudança isolada em relação ao controle | Pergunta |
|---|---|---|
| **E0: controle 7B** | Nenhuma: Qwen2.5-Coder 7B Q4_K_M, erro 700, limites de saída b1 | O comportamento se repete no mesmo snapshot e qual é a variabilidade? |
| **E1: feedback ampliado** | Só `budget.max_error_tokens: 2800`; mesmo 7B e mesmos limites de saída | Exibir mais do erro permite corrigir condições e formatos já descritos? |
| **E2: capacidade 14B** | Só `model.model: qwen2.5-coder:14b`, Q4_K_M; erro 700 e saídas b1 | Um modelo maior da mesma família melhora sem mudar o problema? |
| **E3: saída ampliada** | Só os limites das unidades `summarize` e `cartClient`: 512 → 1024; mesmo 7B e erro 700 | Os cortes observados impedem soluções corretas nessas duas unidades? |

E3 roda apenas nos dois alvos e é comparado aos mesmos alvos de E0. Mudar apenas
`model.max_output_tokens` não funciona aqui: os limites por unidade têm precedência;
a variante da spec precisa registrar esses dois overrides. Validar o orçamento
com o novo limite antes de iniciar. Não ampliar contexto nem retries.

E0/E1/E2: no máximo 621 chamadas por braço para os 23 alvos, em três repetições.
E3: no máximo 54. Total máximo do painel principal: **1917 chamadas**; testes de
dependências/sentinela e eventual estrato adicional são orçamento separado.
Encerrar cada amostra assim que aceita, conforme lazy. Não lançar uma nova rodada
porque uma unidade terminou escalated. Até cinco alocações por execução apenas
para recuperação operacional, como no controlador existente.

O catálogo oficial lista o [14B](https://ollama.com/library/qwen2.5-coder:14b) como
14,8B parâmetros, Q4_K_M e arquivo de aproximadamente 9 GB; o
[7B](https://ollama.com/library/qwen2.5-coder:7b) mantém o digest curto
`dae161e27b0e` observado em r1. Fixar o digest completo do 14B após o download.
Esses tamanhos não garantem VRAM suficiente com KV cache 32k. Fazer smoke check
em RTX 4090; se não couber integralmente na GPU, usar L40S para **todos** os braços
da comparação de custo/tempo. Não reduzir contexto ou trocar quantização
silenciosamente. Nenhum download ou teste do 14B foi feito nesta análise.

## Métricas, decisão e rodada completa

Salvar por unidade/repetição: aprovação, estágio da falha, tipo da causa,
passagem na primeira amostra e primeira tentativa, respostas distintas exatas,
tokens, finish_reason, latência, tempo dos testes e VRAM. Calcular cobertura de
dependências, quantos erros preservam a asserção útil e quais defeitos reaparecem.
Reportar matriz pareada por alvo e variação entre repetições, não só média geral.

Promover um braço quando houver saldo de pelo menos três alvos adicionais
aprovados, considerando um alvo aprovado quando passa em pelo menos duas das
três repetições, sem mais de um alvo perdido contra E0. Esse é um critério
operacional pré-definido, não um teste de significância estatística. Para E3,
promover o limite apenas nos alvos com ganho repetido (2/3) e menor incidência de
corte. Se E1 e E2 melhorarem, testar a combinação **E4 = 14B + erro 2800** contra
E2 no mesmo painel antes de promovê-la; não presumir que efeitos se somam.

Se nenhum braço melhorar, parar a expansão. Inspecionar os erros restantes e
desenhar outro experimento explicitamente, por exemplo contexto com dados/tipos
mais precisos ou decomposição de componentes, cada um com revisão de bundle e
novo controle. Mais tentativas indiscriminadas não são o próximo experimento.

Depois do painel, executar controle 7B e a configuração escolhida **do zero nas
378 unidades**, com três repetições por configuração, mesmo bundle b2 e run_names
novos. Esse conjunto completo inclui as 122 unidades bloqueadas que nunca foram
avaliadas em r1 e evita contabilizar o resgate do painel como reconstrução.
O máximo teórico é 3402 chamadas por run (378 × 9), antes de reparos de milestones;
submeter de forma sequencial e avaliar o custo antes de cada repetição.

Relatar separadamente: 378 unidades implementáveis, 510 fornecidas, unidades com
e sem teste próprio, 44 milestones, TypeScript, build e suítes de integração.
Reconstrução integral exige aprovação das verificações integradas. Concluir
experimentalmente com escalated/blocked é permitido, mas não equivale a obter
uma aplicação funcional.

## Trabalho operacional necessário antes da submissão

Os scripts atuais fixam o run_name r1, o modelo 7B, seu digest e os caminhos das
configs principalmente em `amazon-mvp.sbatch`, `sandbox.sh` e `resume.py`;
`run.py` e `assess.py` já recebem caminhos por argumento, mas seus chamadores
também precisam ser verificados.
Copiar YAML com outro nome não basta. Antes dos novos jobs, adaptar a seleção
explícita de config/run e testar isolamento, piloto e retomada contra os novos
nomes, incluindo o watcher, sem qualquer escrita em r1. Os snapshots diagnósticos
exigem preparação e seleção de alvo além de `--max-units`.

**Não executado na análise original:** novos jobs, download do 14B, alterações no
harness/bundle e geração adicional. A reprodução local confirmou `varied`; os
demais diagnósticos decorrem dos contratos, testes e 207 registros existentes.
