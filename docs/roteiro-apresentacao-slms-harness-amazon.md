# Roteiro de apresentação do SLMs-harness e do Amazon MVP

Apresentação técnica ou acadêmica de **25 minutos**, incluindo uma demonstração de quatro minutos, com perguntas depois. O roteiro assume uma audiência que conhece desenvolvimento de software e pode precisar de uma introdução a SLMs, grafos de dependência e aos critérios do experimento. A fala está em primeira pessoa do plural para ser adaptada por quem vai apresentar. [Relatório retrospectivo](relatorio-slms-harness-amazon.md)

## 1. A pergunta do projeto · 00:00–01:30

**Na tela.** Título e a pergunta “Até onde um modelo pequeno consegue reconstruir uma aplicação a partir de contratos e testes?”

**Fala.**

> O SLMs-harness nasceu de uma pergunta sobre geração de software. Dado um projeto existente, conseguimos dividir o seu comportamento em tarefas pequenas e usar um modelo de linguagem menor para escrever cada uma delas? Nesse arranjo, cada tarefa recebe um contrato e tem critérios de aceitação. Um orquestrador determina a ordem, executa os checks e registra o que ficou bloqueado.
>
> Escolhemos um MVP educacional inspirado na Amazon porque ele vai além de exercícios de lógica isolada. Ele tem frontend, API, banco e jornadas que atravessam essas camadas. O resultado do trabalho foi uma reconstrução parcial que conseguimos medir, e uma versão Lite que dá para demonstrar. Vou mostrar como chegamos aos dois resultados.

## 2. O que precisava ser reconstruído · 01:30–03:15

**Na tela.** Diagrama com três caixas, Storefront Next.js, API NestJS e PostgreSQL/Prisma. Abaixo, pacotes de contratos e configuração. No rodapé, a referência `44e776b`.

**Fala.**

> O alvo era um monorepo TypeScript. No storefront, havia catálogo, busca, detalhe de produto, avaliações, carrinho, checkout e páginas de conta e conteúdo. A API NestJS tratava serviços como catálogo, autenticação e pedidos. Ela usava PostgreSQL via Prisma. Os pacotes compartilhados definiam tipos, rotas e configuração.
>
> Fixamos um commit para que a referência fosse a mesma do começo ao fim. O orquestrador recebeu um scaffold com os elementos declarativos, como dados de demonstração, estilos, migrations e configurações. Reservamos ao modelo a implementação de 378 unidades comportamentais. Para considerar o alvo reconstruído, precisávamos aprovar essas unidades e os 44 milestones, incluindo as suítes com banco, o typecheck e o build.

## 3. Como o planner criou os módulos e testes · 03:15–05:30

**Na tela.** Um contrato YAML real, com destaque para assinatura, descrição, `uses`, `after` e testes. Ao lado, três números, 267 implementações, 111 integrações e 510 unidades fornecidas. Use uma unidade do catálogo para conectar o exemplo à demonstração. [Contratos do catálogo inicial](../projects/amazon-mvp/spec/contracts/apps/storefront/src/features/home/catalog-mock.yaml)

**Fala.**

> A preparação começou pelo compilador TypeScript. Ele reconhecia declarações e resolvia símbolos para encontrarmos as dependências. Uma função de formatação podia virar uma unidade pequena. Um serviço podia virar uma classe inteira, com assinatura e decoradores. Um trecho de lógica que roda quando o arquivo é carregado exigia relações de precedência, porque o teste poderia atingir um stub já durante o import.
>
> Dentro do contrato, o planner explicitava comportamento, tipos, condições de erro e exemplos. Em componentes React, isso chegava a textos, estados de renderização e atributos que os testes consultavam. Aproveitamos testes originais, repartimos casos que cabiam na cadeia de dependências de uma unidade e acrescentamos testes para comportamentos isoláveis. Acima desses testes havia os milestones, que exercitavam a composição ou o workspace inteiro.
>
> A especificação precisava cumprir duas funções. Ela dava instruções ao modelo e também definia o que seria possível verificar. Se o contrato ou o teste omitia uma regra, aquele comportamento podia escapar da aceitação mesmo com a execução funcionando como planejado.

## 4. O que o orquestrador fazia com uma resposta · 05:30–07:45

**Na tela.** `unidade pronta → prompt → candidato → verificações → aceite ou retry → milestone`. Mostre os estados `done`, `escalated` e `blocked` embaixo.

**Fala.**

> O orquestrador era código Python. Ele validava o bundle, montava o workspace e procurava uma unidade com dependências prontas. O prompt levava o contrato e o contexto necessário. O modelo respondia com texto. O harness extraía o código e verificava sintaxe, assinatura, nomes e imports antes de executar os testes disponíveis.
>
> Se uma amostra passasse, a unidade era gravada e podia liberar outras. Em caso de erro, a tentativa seguinte recebia o código anterior e o feedback. Se o orçamento de tentativas acabasse, a unidade era escalada. Um componente que dependesse dela podia ficar bloqueado antes de qualquer chamada de geração para ele.
>
> Guardar estado e código aceito separadamente foi importante porque pudemos retomar sem recomputar o que já havia passado. Também pudemos conferir exatamente quais testes e erros levaram a cada decisão. Esse registro é o que nos permite analisar os resultados agora.

## 5. Replay, piloto e resultado do 7B · 07:45–10:00

**Na tela.** Três etapas. Replay `378/378 e 44/44`. Piloto `5/5`. Run 7B `233 aceitas, 23 escaladas, 122 bloqueadas, 5/44 milestones`.

**Fala.**

> Primeiro rodamos o código original como respostas fixas. Chama-se replay. Ele põe a referência no mesmo mecanismo de montagem e testes que vai julgar a geração. Se falhasse, deveríamos investigar a preparação antes de gastar GPU. No replay real, passaram 378 unidades e os 44 milestones, incluindo as suítes com PostgreSQL, TypeScript e Next.js.
>
> Depois fizemos um piloto com cinco unidades reais. As cinco passaram na primeira amostra, com testes próprios em três. Esse piloto confirmou que a inferência e a verificação estavam conectadas. Em seguida, retomamos o estado inicial no run completo com Qwen2.5-Coder 7B, quantizado em Q4_K_M, numa RTX 4090 no PCAD.
>
> Em 486 chamadas, aceitamos 233 de 378 unidades, ou 61,6%. Vinte e três escalaram e 122 ficaram bloqueadas. Cinco milestones passaram. Quando checamos o workspace completo, TypeScript e Next.js falharam. A distinção entre as 233 unidades aceitas e os cinco milestones é o dado que explica por que ainda não tínhamos uma aplicação completa para apresentar.

## 6. Um erro observado e seu efeito · 10:00–12:45

**Na tela.** Duas linhas para entrada e resultado de `varied`, seguidas pelos cinco nomes que concentraram o bloqueio.

```text
Entrada      echo1, echo2, tv
Esperado     echo1, tv, echo2
Observado    echo2
```

**Fala.**

> Uma oferta na home falhava nos testes. Quando fomos olhar o código, a declaração da oferta continha a expressão exigida. O resultado vinha errado de `varied`, um helper aceito anteriormente. Para três produtos, dois com o mesmo glyph, ele deveria preservar o primeiro de cada glyph antes de completar o resultado com o repetido. A implementação gerada devolvia só o repetido. A gente podia insistir na declaração da oferta e obter a mesma falha, porque o helper permanecia aceito.
>
> Havia outro efeito tão importante quanto esse. Entre as 23 unidades escaladas, cinco compartilhadas alcançavam 99 dos 122 bloqueios. Para dar um exemplo, `ProductImage` deveria mostrar placeholder quando uma foto falhasse ao carregar. O código gerado usava o glyph nesse caso. Essa diferença parecia pequena no contrato, mas o componente aparecia em muitos caminhos no grafo.
>
> O teste unitário permite pegar um erro dessas dimensões. O caso de `varied` mostra o que acontece quando ele falta em uma dependência central. Entre as 233 aceitas do primeiro run, 151 não tinham teste próprio declarado. Parte da dívida só ficou visível quando fizemos a avaliação completa.

## 7. O que tentamos para destravar · 12:45–15:30

**Na tela.** Painel com E0 controle, E1 feedback ampliado, E2 modelo 14B e E3 saída ampliada em dois casos. Depois, a sequência de marcos `233 → 264 → 264` com “checkpoint reutilizado” expresso entre as duas últimas etapas.

**Fala.**

> A investigação mostrou casos de feedback truncado, erros de semântica e poucas respostas cortadas pelo limite de geração. Montamos o painel b2 para variar um fator por vez. O controle era o 7B, e os braços testavam mais feedback, um modelo maior, e mais tokens de saída nos dois alvos em que havia evidência de corte. O 14B resolveu alvos adicionais, mas perdeu três que o controle aprovava. Isso ultrapassou o limite de regressões que tínhamos definido. Ao acabar os 213 casos, nenhum braço havia atingido o critério de promoção.
>
> Fizemos também um run exploratório de 14B do zero. Ele aceitou 221 unidades e sete milestones. Depois, o resgate iterativo tentou recuperar as raízes escaladas reaproveitando código aceito e levando adiante o último candidato e o erro. A melhor rodada chegou a 264 unidades e dez milestones. Mais duas estratégias, somando 640 chamadas, ficaram no mesmo patamar. TypeScript e build continuaram reprovados.
>
> O PCAD ajudou a executar essas explorações, mas trouxe uma variável de prazo. Tivemos espera por GPU e timeout de carregamento do modelo no painel. Nas rodadas completas, a geração chegou ao fim e o resultado continuou parcial. Na prática, tínhamos problemas de calendário e um trabalho técnico de integração que ainda precisava avançar.

## 8. A decisão de apresentar o Lite · 15:30–17:30

**Na tela.** Linha do tempo com “21/11 · prazo de três dias”, “fluxo local aprovado” e “pesquisa retomada no PCAD”. Mostre uma captura do catálogo e liste os quatro passos da jornada.

**Fala.**

> Em 21 de novembro, surgiu a necessidade de entregar algo executável em três dias. Naquele momento, ainda não tínhamos um build integrado, e o job diagnóstico aguardava GPU sem uma previsão. A decisão foi reduzir o escopo da apresentação a uma jornada de compra simulada. O job pendente foi cancelado antes de usar GPU. A reconstrução e o painel voltaram a rodar depois, em paralelo à preparação da entrega.
>
> A versão Lite reuniu catálogo, busca e filtros, sacola persistida no navegador e confirmação simulada. Fizemos uma montagem estática que roda localmente. Dos resultados gerados pelo modelo, temos o reaproveitamento explícito do formatador BRL. A interface e a lógica da sacola e do checkout foram montadas para a demonstração.
>
> A prioridade visual cresceu nos dias seguintes. Houve uma tentativa de produzir um recorte visual pelo PCAD e criamos uma prévia executável derivada do checkpoint, preenchida com HTML estático onde ainda havia stubs. Na demonstração de hoje, vou usar o Lite para mostrar a jornada completa.

## 9. Demonstração ao vivo · 17:30–21:30

**Prepare antes de apresentar.** Sirva o Lite a partir da raiz do repositório e deixe a aba aberta com a busca vazia e a sacola limpa. Use o mesmo endereço durante recargas para que a origem do `localStorage` permaneça igual. [Instruções do Lite](../deliverables/amazon-mvp-lite/README.md)

```powershell
python -m http.server 4173 --bind 127.0.0.1 --directory deliverables/amazon-mvp-lite
```

Abra `http://127.0.0.1:4173`. O título dos botões pode variar conforme a revisão do Lite usada na apresentação.

| Tempo | Ação | Fala sugerida |
| --- | --- | --- |
| 17:30–18:10 | Mostrar o catálogo e a barra de busca | “Este é o catálogo demonstrativo. Os produtos e seus preços são ilustrativos. Toda a jornada que vou mostrar acontece neste navegador.” |
| 18:10–18:50 | Buscar `mixer` e limpar a busca. Aplicar um filtro se houver tempo | “A busca afunila os resultados e o filtro por categoria permite voltar a explorar o catálogo.” |
| 18:50–19:40 | Adicionar um produto, abrir a sacola e mudar a quantidade | “A sacola acompanha quantidade e subtotal. O preço usa o formatador de reais reaproveitado de uma unidade aceita no primeiro run.” |
| 19:40–20:15 | Recarregar a mesma página e abrir de novo a sacola | “A sacola permaneceu porque está salva no armazenamento local deste navegador.” |
| 20:15–21:05 | Abrir o checkout, confirmar e mostrar a sacola zerada | “O checkout é simulado. Ao confirmar, a interface encerra a jornada e limpa a sacola. A confirmação fica no navegador.” |
| 21:05–21:30 | Mostrar em largura de celular, se estiver preparado | “A versão móvel preserva o acesso à busca e à sacola.” |

**Contingência de apresentação.** Se a abertura local falhar, use as [capturas históricas do Lite](../pcad/results/visual-loop/demo-desktop.png) e do [layout móvel](../pcad/results/visual-loop/demo-mobile.png), se estiverem disponíveis na máquina de apresentação. São capturas históricas e podem ter textos diferentes da cópia local atual. Mostre o catálogo e descreva os passos de sacola e checkout sem depender de um job remoto.

## 10. Resultado e encerramento · 21:30–25:00

**Na tela.** Tabela curta com referência `378/378 e 44/44`, checkpoint gerado `264/378 e 10/44`, e Lite `catálogo → busca → sacola → confirmação`.

**Fala.**

> O replay validou que o código de referência podia ser remontado e passar por todos os critérios. Com o Qwen, observamos que a geração modular alcançou centenas de unidades, mas perdeu capacidade de avançar quando funções compartilhadas falharam e impediram que dependentes chegassem à geração. Também vimos que uma unidade aprovada com cobertura limitada podia causar erro em outro ponto do grafo.
>
> O melhor checkpoint terminou com 264 unidades aceitas de 378 e dez milestones aprovados de 44. O typecheck e o build continuaram falhando. Assim, o resultado experimental foi de reconstrução parcial. O Lite responde à necessidade de apresentar um fluxo funcional com um escopo menor e execução local.
>
> O caso que eu destacaria é o helper de catálogo: a declaração que reprovava estava correta para o contrato, e o motivo aparecia só quando testávamos a dependência. Isso mostra o quanto a qualidade do resultado depende da forma como cortamos o código, cobrimos dependências compartilhadas e interpretamos as falhas.

Reserve o tempo restante para revisitar a tabela ou explicar a diferença entre uma unidade escalada e uma unidade bloqueada.

## Perguntas e respostas

**Que significa “reconstruir do zero” neste projeto?** O SLM recebeu contratos para gerar 378 unidades de comportamento. Tipos, dados, DTOs, wiring declarativo e scaffold compunham a base fornecida. O original era consultado na preparação e reproduzido no replay de referência.

**O modelo também escreveu os testes que julgaram a própria resposta?** A preparação dos oráculos ocorreu no planejamento. Foram reaproveitadas suítes do original, separados casos e criados testes verificados contra a referência. Na geração, os candidatos eram julgados por esses testes e pelas verificações configuradas.

**Por que um projeto com 69,8% de unidades aceitas ainda não roda como a referência?** Um percentual de unidades dá o mesmo peso a uma função pequena e a uma dependência que libera dezenas de caminhos. No melhor checkpoint ainda havia 16 unidades escaladas, 98 bloqueadas e falhas nas verificações integradas. É o build e o comportamento das jornadas que sustentam a afirmação de que o sistema recomposto funciona.

**O Qwen 14B foi pior que o 7B?** No run exploratório, o 14B aceitou menos unidades e passou mais milestones. No painel pareado sobre casos difíceis, ganhou 12 alvos em relação ao controle e perdeu três. O resgate que chegou a 264 reaproveitou um checkpoint e teve outro desenho. Cada número responde à pergunta do processo que o produziu.

**Por que não aumentaram simplesmente a janela ou o número de tentativas?** A janela efetiva era de 32k e o maior prompt enviado no 7B r1 teve pouco mais de 6k. O histórico também inclui mais feedback, mais amostras e mais tentativas. A continuação não aprovou unidades adicionais. Um próximo teste de pesquisa teria de isolar outra hipótese, por exemplo a granularidade de uma classe ou a cobertura de uma dependência central.

**O que teria acontecido se o cluster tivesse GPU liberada no dia do pivô?** Outro job poderia começar mais cedo. Os registros anteriores já indicavam necessidade de novas correções e avaliação integrada, e as retomadas posteriores terminaram sem build aprovado. A disponibilidade de GPU ajudaria o calendário do experimento, com resultado de produto ainda em aberto.

**O Lite foi gerado pelo Qwen?** A montagem estática e a lógica de compra foram implementadas para a demonstração. O README do Lite identifica `formatBRL` como reutilização do r1. Já a prévia PCAD deriva parte da composição visual do checkpoint e usa também HTML estático.

**O que significa o status `FAILED` no Slurm?** Depende do job. No 7B r1 e na continuação final, o controlador encerrou com saída 1 por reconstrução incompleta. Houve também falhas operacionais específicas, como timeout de carregamento no painel, e um job visual que parou no preflight. O job cancelado por causa do pivô nunca iniciou.

## Versão curta para uma apresentação de oito minutos

| Tempo | Conteúdo |
| --- | --- |
| 0:00–1:00 | Pergunta, referência e critério `378 + 44`. |
| 1:00–2:15 | Contrato, testes e ciclo do orquestrador. |
| 2:15–3:45 | Replay, r1 e um exemplo de propagação ou de atribuição incorreta. |
| 3:45–4:45 | Melhor checkpoint, build reprovado e decisão de entrega em três dias. |
| 4:45–7:15 | Catálogo, busca, sacola e checkout simulado. |
| 7:15–8:00 | Fechamento com 264/378, 10/44 e proveniência do Lite. |

Dados para as falas e perguntas. [Plano do bundle](../projects/amazon-mvp/docs/plan.md) · [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md) · [Diagnóstico de falhas](../pcad/amazon-mvp-next-experiments.md) · [Painel b2](../pcad/B2-STATUS.md) · [Estado final do PCAD](../pcad/STATUS.md) · [Checkpoint do pivô](../pcad/AMAZON-MVP-CHECKPOINT.md)
