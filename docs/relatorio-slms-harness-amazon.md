# Relatório retrospectivo do SLMs-harness e do Amazon MVP

O SLMs-harness foi criado para medir até onde um modelo pequeno de linguagem consegue reconstruir um projeto de software quando recebe tarefas bem delimitadas, contratos e testes independentes. O primeiro alvo real foi o Amazon MVP, um monorepo educacional em TypeScript. O código de referência passou pelo pipeline inteiro. Entre as rodadas de geração, o melhor checkpoint chegou a **264 de 378 unidades aceitas e 10 de 44 milestones aprovados**, com falhas no typecheck e no build do Next.js. A entrega para apresentação passou a ser o **Amazon MVP Lite**, uma jornada local de catálogo, busca, sacola e checkout simulado.

O recorte histórico vai de 16 de novembro a 3 de dezembro de 2026. A reconstrução técnica se baseia nos contratos, relatórios e checkpoints do repositório. A sequência das decisões foi cruzada com a sessão local iniciada em 17/11, que inclui as conversas de 19 a 25/11, e com a sessão de 03/12 sobre a entrega executável. O [roteiro de apresentação](roteiro-apresentacao-slms-harness-amazon.md) acompanha este relatório.

## Objetivo e critério de sucesso

A hipótese era que um SLM, um modelo pequeno de linguagem, poderia atacar um sistema grande se o problema de planejamento fosse resolvido antes da geração. A pergunta tinha duas escalas. Na primeira, interessava saber se o modelo implementava funções, classes e componentes a partir de uma especificação. Na segunda, interessava saber se essas implementações formavam uma aplicação que mantinha o comportamento da referência. Havia ainda interesse em medir chamadas, tokens e tempo, e em identificar onde amostragem, feedback de erro e testes de regressão mudavam o resultado. [Conceito do harness](01-concept.md) · [Guia de pesquisa](06-research.md)

A referência foi o projeto educacional Amazon MVP fixado no commit `44e776b`. Ele abrangia um storefront Next.js/React em português, uma API NestJS, PostgreSQL com Prisma, contratos compartilhados, configuração por feature flags e scripts de infraestrutura. As jornadas incluíam conta e autenticação, catálogo, busca, produto, avaliações, carrinho, checkout simulado, pedidos e páginas de conteúdo. A meta de reconstrução correspondia a **378 unidades geradas aprovadas, 44 milestones aprovados e passagem nas verificações integradas**, incluindo as oito suítes de API com PostgreSQL, o typecheck e o build. [Inventário e plano](../projects/amazon-mvp/docs/plan.md) · [Registro de execução](../pcad/STATUS.md)

## Como o trabalho foi dividido

O planner tinha acesso à referência. Sua primeira tarefa foi transformar a arquitetura e o comportamento observável em um bundle de especificação. O extrator usava o compilador TypeScript para identificar declarações, resolver símbolos, coletar imports e montar dependências. O plano registra nove agentes de planejamento por área para descrições e testes adicionais. O trabalhador SLM recebia a especificação de uma unidade por chamada, com assinatura, descrição, exemplos, convenções, imports e contexto das dependências. As implementações originais das unidades a reconstruir ficavam reservadas à preparação e ao replay da referência. [Plano do bundle](../projects/amazon-mvp/docs/plan.md) · [Extrator TypeScript](../projects/amazon-mvp/tools/planner/extract.cjs) · [Montagem do prompt](../harness/prompts.py)

| Categoria | Quantidade | O que entrava |
| --- | ---: | --- |
| `implement` | 267 | Funções, classes e declarações comportamentais |
| `integrate` | 111 | Unidades de composição e integração, incluindo alguns arquivos inteiros |
| `provided` | 510 | Tipos, interfaces, constantes de dados, DTOs e wiring declarativo |
| Total catalogado | 888 | 378 unidades destinadas ao modelo e 510 fornecidas |

Arquivos de configuração, CSS, imagens, schema e migrations do Prisma e infraestrutura entravam pelo scaffold. O trabalho do SLM correspondia à reconstrução comportamental sobre essa base fornecida. Entre as 378 unidades, 301 pertenciam ao storefront, 55 à API, 15 aos pacotes compartilhados e sete ao banco. Funções e arrow functions viravam unidades. Classes de serviço, guards e controllers carregavam assinaturas e decoradores. Um helper privado de uso exclusivo podia permanecer junto à declaração que o utilizava. Arquivos com lógica no topo, como certos seeds e entry points, podiam ser unidades de arquivo inteiro. [Inventário e regras de recorte](../projects/amazon-mvp/docs/plan.md)

**Dependências de contexto e dependências de execução.** `uses` identifica unidades relevantes para o contrato e o prompt e também entra no grafo. `after` acrescenta relações de precedência, por exemplo quando importar um arquivo já executa um helper ou quando a preparação de um teste usa um segundo componente. O planner acrescentou relações para preservar efeitos de carregamento, além de contexto de tipos transitivo. Um caso de teste só era associado a uma unidade quando as dependências que ele alcançava cabiam no seu conjunto transitivo. Leituras de arquivos por padrões dinâmicos e casos envolvendo vários ramos podiam ficar no nível de milestone. [Regras de recorte e atribuição](../projects/amazon-mvp/docs/plan.md) · [Grafo no harness](../harness/dag.py)

**Testes com três origens.** O bundle aproveitou suítes originais, repartiu casos existentes em testes por unidade e acrescentou testes para comportamentos isoláveis sem cobertura própria. O plano de preparação registra 96 arquivos de testes repartidos, 49 novos e cobertura própria declarada para 139 de 378 unidades. Os novos testes de lógica pura foram verificados contra a referência antes do registro. Os milestones reuniam cenários de integração e os checks do workspace. O runner encaminhava storefront e configuração para Vitest, API para Jest, aplicava migrations nas suítes de integração e reconstruía os pacotes compartilhados quando necessário. Para a contagem final de milestones vale o manifesto executado, com 44, e os relatórios de replay. O plano preliminar tem uma passagem com uma soma diferente. [Manifesto executado](../projects/amazon-mvp/spec/project.yaml) · [Plano de testes](../projects/amazon-mvp/docs/plan.md) · [Runner](../projects/amazon-mvp/tools/workspace/harness-test.mjs)

## O papel do orquestrador

O harness é a camada Python que lê o bundle, valida referências, ciclos, caminhos e orçamentos, cria um workspace com scaffold e stubs e seleciona unidades cujas dependências estão prontas. O orquestrador controla a ordem, os limites de tentativas e os testes. O mesmo modelo pode atuar como implementador, corretor ou reparador de integração, conforme o prompt. A geração oferece candidatos em texto. A aceitação depende das verificações. [Arquitetura](02-architecture.md) · [Orquestrador](../harness/orchestrator.py)

```text
Referência fixada → planner → contratos, testes, scaffold e grafo
                                     ↓
                         orquestrador escolhe a unidade
                                     ↓
                          SLM propõe uma implementação
                                     ↓
                       verificações estáticas e testes
                            ↙                    ↘
                 aceita e libera o grafo      feedback e nova tentativa
                            ↓                    ↓
                    milestones prontos       escala ao atingir o limite
```

O ciclo individual extraía o código, verificava sintaxe, aplicava sanitização limitada e conferia assinatura, nomes e imports. Depois vinham os comandos configurados e os testes disponíveis, com regressão relacionada quando aplicável. Se uma amostra passasse, a estratégia `lazy` podia evitar as demais daquela tentativa. Se a tentativa falhasse, o prompt seguinte incluía o candidato anterior e o feedback. Esgotado o limite, a unidade ficava `escalated`. O grafo classificava seus dependentes ainda não concluídos como `blocked`. Um bloqueio podia significar que aquela unidade jamais chegou ao modelo. [Arquitetura da verificação](02-architecture.md) · [Orquestrador](../harness/orchestrator.py)

O orquestrador era o único escritor de estado. Guardava código aceito, tentativas, resultados e escaladas em arquivos separados. O workspace podia ser reconstruído com o bundle e o código aceito. Quando a cadeia de dependências ficava pronta, os milestones testavam a composição. O harness podia tentar reparos orientados pelo erro de integração, com orçamento e proteção dos milestones já aprovados. Essa separação viabilizou pilotos, retomadas e avaliação posterior do workspace sem mudar as respostas geradas. [Estado e retomada](../harness/state.py) · [Arquitetura](02-architecture.md) · [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md)

## Cronologia da execução

| Data | Evento | Resultado |
| --- | --- | --- |
| 16–17/11 | Base do harness, exemplo Python, adaptador TypeScript e bundle Amazon | A referência foi decomposta e remontada em replay estático. |
| 17–19/11 | Preparação do PCAD, Ollama, Qwen, runners e banco descartável | O replay de referência com os runners reais passou 378/378 e 44/44. |
| 19/11 | Piloto e execução integral 7B r1 | Piloto com 5/5. Execução integral com 233 aceitas, 23 escaladas e 122 bloqueadas. |
| 19–21/11 | Diagnóstico de r1 e início de b2 | Falhas concentradas em dependências compartilhadas, sentinela reprovado, deadline de alocação e timeout de carregamento do 14B. |
| 21/11 | Prazo de três dias e autorização do recorte | Job diagnóstico `839249` cancelado ainda pendente. Lite preparado para rodar localmente. |
| 23/11 | Retomada experimental | Run independente 14B e painel b2 concluídos. Nenhum braço b2 atingiu o critério de promoção. |
| 23–25/11 | Resgate iterativo, continuação e caminho visual | Melhor checkpoint em 264 aceitas e 10 milestones. Prévia estática separada baseada nesse checkpoint. |
| 03/12 | Preparação da versão executável para mostrar | A sessão registra a busca pelo executável e ajustes de texto e marca na interface. |

Fontes da cronologia. [Histórico do harness](07-review-and-roadmap.md) · [Execução PCAD](../pcad/STATUS.md) · [Checkpoint com o pivô](../pcad/AMAZON-MVP-CHECKPOINT.md) · [Painel b2](../pcad/B2-STATUS.md) · [Notas da prévia](../deliverables/amazon-mvp-pcad-preview/DELIVERY-NOTES.md)

### Validação no PCAD e primeiro run

O ambiente de execução precisou de Node, pnpm, Python, TypeScript, PostgreSQL e Ollama em um cluster Slurm sem esses serviços prontos no nó de login. Os scripts mantiveram dependências fixadas, banco descartável e isolamento do workspace gerado. A preparação do replay revelou diferenças de resolução do Jest e Express, dependências de leituras de páginas que precisavam aparecer nos milestones e um teste de pedidos sensível ao relógio. A preparação passou a fixar a data na fixture já existente, preservando as asserções. A sessão de 17/11 registra a escolha de usar o PCAD por SSH e a autorização para preparar Ollama e Qwen. [Execução e ambiente](../pcad/STATUS.md) · [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md)

O replay real `838721` reintroduziu o código original num backend mock para verificar a montagem e o oráculo de testes. Passou as 378 unidades e os 44 milestones, incluindo PostgreSQL, typecheck e build. O piloto `838723` exercitou cinco unidades com inferência real. As cinco passaram na primeira amostra, três com teste próprio. O run `838724` retomou essas unidades usando Qwen2.5-Coder 7B Q4_K_M com contexto efetivo de 32.768 tokens e residência integral em GPU. Encerrou em 26m32s com 486 chamadas, 800.303 tokens de entrada, 169.393 de saída e 233 aceitas, ou 61,6% do denominador de 378. O maior prompt efetivamente observado teve 6.036 tokens. [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md)

### Comparação das rodadas

| Marco | Aceitas | Escaladas | Bloqueadas | Milestones | Typecheck e build |
| --- | ---: | ---: | ---: | ---: | --- |
| Replay da referência | 378 | 0 | 0 | 44/44 | Passaram |
| Qwen 7B r1, job `838724` | 233 | 23 | 122 | 5/44 | Falharam na avaliação posterior |
| Qwen 14B exploratório do zero, job `840120` | 221 | 17 | 140 | 7/44 | Falharam |
| Melhor resgate, terceira estratégia de `840263` | 264 | 16 | 98 | 10/44 | Falharam |
| Continuação do melhor resgate, job `840435` | 264 | 16 | 98 | 10/44 | Falharam |

O replay mede a referência dentro do pipeline. O 7B e o 14B exploratório começaram rodadas independentes, enquanto o resgate reutilizou checkpoints e candidatos anteriores. O 14B exploratório terminou com menos unidades aceitas que o 7B, mais milestones e outra distribuição de bloqueios. A comparação de duas execuções individuais não estabelece um ranking geral de capacidade. Os 69,8% de aceitação do melhor resgate são uma medida de unidades com os critérios do harness. A aprovação do produto integrado exige seus próprios checks. [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md) · [Checkpoint 14B](../pcad/AMAZON-MVP-CHECKPOINT.md) · [Estado final e continuação](../pcad/STATUS.md)

## Por que o projeto travou

### Erros locais tiveram impacto no grafo inteiro

O r1 encerrou com 23 unidades escaladas e 122 bloqueadas. `ProductImage`, `authClient`, `pageWindow`, `CorporateBody` e `productPresentation` alcançavam, em conjunto, **99 dos 122 bloqueados**. Os conjuntos se sobrepunham. Entre os defeitos observados, `ProductImage` usava o glyph após erro no carregamento de foto, quando o contrato pedia um placeholder. `authClient` capturava os próprios erros HTTP e os convertia em erros de rede. `pageWindow` incluía posições acima do limite. Um erro em uma unidade compartilhada bloqueava novos candidatos mesmo em áreas que o modelo poderia conseguir implementar. [Diagnóstico das 23 unidades](../pcad/amazon-mvp-next-experiments.md)

### A unidade reprovada podia estar usando uma dependência incorreta

`DEALS_OF_THE_DAY` reproduziu a expressão exigida pelo contrato e ainda falhou em teste. A investigação local mostrou que o helper `varied`, já aceito e sem teste próprio, apagava do resultado os primeiros produtos de cada glyph. Para a entrada `[echo1, echo2, tv]`, devolvia `[echo2]` onde se esperava `[echo1, tv, echo2]`. Reamostrar apenas a declaração consumia inferência sem alterar a causa. O sentinela incorporou testes do helper. A primeira execução 7B falhou nos nove checks, evidência direta de dificuldade naquele comportamento. [Diagnóstico e reprodução](../pcad/amazon-mvp-next-experiments.md) · [Sentinela no painel b2](../pcad/B2-STATUS.md)

### Aceitação local tinha cobertura desigual

Entre as 233 unidades aceitas no r1, 82 tinham testes próprios declarados e 151 dependiam das verificações estáticas e regressões disponíveis. Os runners podiam executar código que ainda tinha erros de tipos. A avaliação posterior encontrou nomes ausentes, tipos de retorno incompatíveis e acessos a propriedades inexistentes, além de erros de stubs. O build Next.js, por exemplo, encontrou `Metadata` ausente em página ainda incompleta. Essas categorias exigem triagens diferentes. Um erro em um stub aponta para uma unidade ainda pendente no grafo. Um erro num candidato já aceito expõe um limite da validação local. [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md)

### Havia problemas de semântica, granularidade e qualidade do feedback

Dos 207 candidatos das 23 unidades escaladas, 186 reprovaram em testes, 13 em imports, seis em sintaxe e dois em assinatura. Cem registros de erro estavam truncados. Em logs com DOM ou stack extensos, o feedback podia perder a asserção útil, o que motivou experimentar um limite maior. Só três respostas desse subconjunto bateram no limite de saída. A janela de 32k estava disponível e os prompts observados ficaram abaixo dela. Assim, o diagnóstico sustenta problemas de semântica e de avaliação, com possível contribuição do feedback. As unidades grandes previstas no plano, como `CheckoutContent`, continuaram um risco para futuras rodadas. O r1 não mede a capacidade do modelo em todas as unidades que ficaram bloqueadas. [Diagnóstico](../pcad/amazon-mvp-next-experiments.md) · [Plano do bundle](../projects/amazon-mvp/docs/plan.md)

### A infraestrutura reduziu a previsibilidade do calendário

A preparação exigiu alocação de GPU e dependências de sistema. No painel, um job encerrou pela janela operacional planejada e o 14B em outro job estourou o timeout de carregamento do Ollama. O aumento do timeout foi validado em uma retomada que carregou o modelo integralmente na GPU. Na manhã do pivô, o job `839249` aguardava recursos, sem horário conhecido de início. Em outra frente, o job visual `840386` detectou zero offload para GPU e parou antes de chamar o modelo. Já os jobs 7B r1 e 14B integral exploratório concluíram a avaliação e saíram com código 1 por causa do resultado incompleto. O diagnóstico de cada caso depende do status e da etapa em que o job parou. [Checkpoint operacional](../pcad/AMAZON-MVP-CHECKPOINT.md) · [Painel b2](../pcad/B2-STATUS.md) · [Registro dos jobs](../pcad/STATUS.md)

## O que a equipe tentou após o diagnóstico

O painel b2 escolheu as 23 unidades escaladas do r1, com `varied` como sentinela à parte. Houve três repetições por alvo nos braços principais. E0 foi o controle 7B. E1 ampliou o feedback de 700 para 2.800 tokens de orçamento. E2 trocou o 7B pelo 14B. E3 elevou de 512 para 1.024 tokens o limite de saída de duas unidades com cortes observados. Os 213 casos concluídos correspondem a 69 em cada um de E0, E1 e E2, mais seis em E3. A seleção após r1 torna o painel um diagnóstico de falhas conhecidas. O critério de promoção exigia ganho líquido de pelo menos três alvos, com no máximo uma perda em relação ao controle, e aprovação em pelo menos duas das três repetições para contar o alvo. E1 ganhou dois e perdeu dois. E2 ganhou 12 e perdeu três. E3 não obteve aprovação robusta. A combinação E4 e a coorte completa independente prevista ficaram sem execução. [Desenho do painel](../pcad/amazon-mvp-next-experiments.md) · [Resultado b2](../pcad/B2-STATUS.md)

O resgate iterativo adotou outro desenho. Partiu de código aceito e levou o último candidato e erro de uma unidade escalada ao próximo prompt. As estratégias foram 14B com feedback maior, 7B com feedback maior e 14B com exploração mais alta. Cada rodada fazia verificação integrada. A melhor chegou a 264 aceitas. A continuação partiu desse checkpoint e fez duas estratégias 14B com erro mais longo, cinco amostras e quatro tentativas. Após **640 chamadas adicionais**, o número de unidades aceitas permaneceu em 264. Essa estabilização delimita o ganho observado de insistir naquelas raízes com as configurações testadas. [Desenho do resgate](../pcad/README.md) · [Continuação](../pcad/continue_amazon.py) · [Resultados finais](../pcad/STATUS.md)

## Por que a apresentação passou para o MVP Lite

Em 21/11, a conversa passou de uma estimativa de entrega em 30 dias para uma necessidade em três dias. O usuário pediu reduzir o escopo até chegar a um projeto parcialmente funcional que rodasse e aprovou explicitamente o fluxo local de catálogo, busca, carrinho persistente e checkout demonstrativo. O registro operacional associa o cancelamento do job `839249`, ainda em `PENDING (Resources)` e com zero execução, a essa mudança de prioridade. A causa imediata foi a combinação de prazo e ausência de uma entrega integrada confiável, com uma fila de GPU sem previsão naquele momento. As rodadas seguintes reforçaram o diagnóstico técnico, mas aconteceram depois da decisão inicial. [Checkpoint de 21/11](../pcad/AMAZON-MVP-CHECKPOINT.md) · [Notas do Lite](../deliverables/amazon-mvp-lite/DELIVERY-NOTES.md)

O Lite empacotou oito produtos, busca e filtros, sacola com quantidades e subtotal, persistência em `localStorage` e confirmação local de checkout. A entrega funciona como site estático, com um servidor HTTP local, e dispensa Node, pnpm, banco e acesso ao PCAD. A confirmação é simulada, com dados ilustrativos e sem envio de pedido ou processamento de pagamento. As notas registram smoke test com catálogo, busca por “mixer”, atualização da sacola, checkout, limpeza da sacola e verificação de viewport móvel. A interface e a lógica foram montadas para a apresentação. O reaproveitamento explicitamente registrado de código gerado foi a unidade `formatBRL` do r1. [README do Lite](../deliverables/amazon-mvp-lite/README.md) · [Notas da entrega](../deliverables/amazon-mvp-lite/DELIVERY-NOTES.md)

No mesmo dia, o usuário voltou a pedir a versão completa no PCAD e enfatizou a paleta reconhecível para fins educacionais. Em 24/11, priorizou a semelhança visual e pediu menos complexidade no caminho da entrega. O loop visual definiu um recorte de 38 unidades da cadeia de dependências de elementos visíveis, como catálogo, trilhos, galeria e carrinho. O job visual parou no preflight de GPU. A prévia executável separada em `deliverables/amazon-mvp-pcad-preview/` derivou composição promocional, textos de campanha e navegação do melhor checkpoint, completando trechos ainda em stub com HTML estático já validado. A lógica de sacola e checkout é montagem de demo. A prévia ilustra como aproveitar material do checkpoint e conserva a mesma exigência de atribuir apenas o que foi efetivamente gerado. [Loop visual](../pcad/README.md) · [Registro do job visual](../pcad/STATUS.md) · [Notas da prévia](../deliverables/amazon-mvp-pcad-preview/DELIVERY-NOTES.md)

Em 03/12, a conversa registrou a procura pela versão executável local e no cluster e o pedido de remover da interface menções a prévia, PCAD e checkpoint. Os arquivos locais apresentam ajustes de marca e rótulos nessa direção. Os detalhes de proveniência continuam documentados nos READMEs e nas notas. Na apresentação, vale dizer em voz alta que o checkout é simulado, já que a cópia atual da interface usa rótulos como “Finalizar compra” e “Confirmar compra”. [Interface local](../deliverables/amazon-mvp-lite/index.html) · [Proveniência do Lite](../deliverables/amazon-mvp-lite/README.md)

## O que ficou demonstrado

O replay confirmou que o bundle conseguia reproduzir a referência dentro do pipeline e que os checks integrados eram alcançáveis. As execuções com inferência mostraram geração modular em escala, bem como a diferença entre passar na verificação de uma unidade e recompor um sistema. O caso de `varied` concretiza o elo entre cobertura de testes e qualidade do diagnóstico. O grafo protege os dependentes de unidades reconhecidamente incompletas, mas uma dependência incorreta já aceita pode deslocar a falha para outro ponto. [Relatório r1](../projects/amazon-mvp/runs/pcad-qwen25-7b-r1/relatorio-final.md) · [Diagnóstico](../pcad/amazon-mvp-next-experiments.md)

O resultado experimental final registrado é uma reconstrução parcial com trilha de evidências. A entrega de apresentação é um fluxo de compra simulado, executável e com origem documentada. Para qualquer afirmação sobre a capacidade geral de SLMs, a evidência aqui permanece restrita ao alvo, aos modelos, aos oráculos e às configurações observadas. Os registros remotos são apresentados conforme os checkpoints históricos, sem nova consulta ao estado do Slurm. O funcionamento do Lite descrito neste relatório corresponde às verificações anteriores registradas na entrega. [Estado experimental final](../pcad/STATUS.md) · [Verificação da entrega](../deliverables/amazon-mvp-lite/DELIVERY-NOTES.md)
