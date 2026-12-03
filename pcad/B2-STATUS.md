# Amazon MVP — status b2 (PCAD)

Atualizado em 2026-11-21. O estado atual e a decisão de escopo estão em `pcad/AMAZON-MVP-CHECKPOINT.md`. O job diagnóstico `839249` foi cancelado enquanto pendente; a entrega imediata é o demo local separado em `deliverables/amazon-mvp-lite/`. A reconstrução SLM completa ainda não foi alcançada.

## Continuação autorizada — 2026-11-23

- O usuário autorizou retomar o painel diagnóstico, sem paralelizar jobs que compartilham o mesmo checkpoint e GPU.
- O checkpoint tinha 148 casos: E0 e E1 completos (69 cada), E3 completo (6), E2 com 4/69; o critério de promoção de E1 não foi atingido, então E4 não será lançado automaticamente.
- Job `840212` concluiu a alocação 4/5 (`slm-b2-panel-a4`) em 3h36, sem erro de infraestrutura. O painel terminou os 213 casos: E0=69, E1=69, E2=69, E3=6.
- Nenhum braço foi promovido: E1 ganhou 2 alvos e perdeu 2; E2 (14B) ganhou 12 e perdeu 3 contra E0, ultrapassando o limite de regressões; E3 não obteve aprovação robusta. E4 e a coorte independente completa não foram iniciados.
- O painel foi fechado sem nova recuperação. O arquivo `pcad/results/b2/comparison.json` contém a comparação completa, e `full-decision.json` registra que nenhum braço atingiu promoção.
- O sistema iterativo de resgate foi sincronizado para o PCAD. Job `840263` está `RUNNING` em `tupi4` (consulta de 2026-11-23 23:38 BRT). Os preflights das três estratégias passaram; a primeira rodada `pcad-amazon-iterate-r1-qwen14b-error2800` está gerando. No log, 7 milestones passaram; uma unidade de apresentação de produto acumulava 6 amostras falhas em 2 tentativas. Resultado ainda parcial; as verificações integradas da rodada não terminaram. Tempo de alocação usado: 6m43s/8h.
- O controlador parte dos 221 aceites do run 14B e tenta até três estratégias, propagando erros/candidatos anteriores. Cada ciclo valida testes, typecheck e build; não altera código da aplicação fora do SLM.
- A GPU é RTX 4090; a última amostra registrou ~15 GiB ocupados e 97% de uso. Recuperação operacional é limitada a três alocações de 8h. O relatório cumulativo e progresso ficam em `pcad/results/iteration/`; workspace em `projects/amazon-mvp/runs/<run_name>/workspace/`.

## Run completo exploratório Qwen 14B — resultado em 2026-11-23, 16:12 BRT

- Por decisão do usuário, foi submetido o run completo exploratório direto, sem aguardar a comparação/promoção do painel b2.
- Job `840120`: terminou após 00:46:23, Slurm `FAILED`, saída 1. O código 1 veio do resultado do harness com unidades escaladas; não foi timeout nem falha de infraestrutura.
- Run persistente: `pcad-qwen25-14b-full-exploratory-r1`; configuração: `projects/amazon-mvp/harness.pcad-qwen14b.yaml`.
- Modelo: `qwen2.5-coder:14b` Q4_K_M, digest `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`, contexto 32768, temperatura 0.2, exploração 0.7, 3 samples, 3 tentativas, regressão `related` e 6 reparos de milestone.
- Resultado: 221/378 unidades `done` (58,5%), 17 `escalated`, 140 `blocked`, 0 pendentes; 7/44 milestones. Foram 404 chamadas, 670.113 tokens de entrada e 166.882 de saída.
- Typecheck e build Next.js falharam. O build compila o app e para na validação de tipos; um erro visível vem do stub restante `src/app/about/page.tsx` (`Metadata` indefinido). Os logs integrados estão no diretório do run.
- A validação do bundle/config no PCAD passou: 888 unidades, 44 milestones, zero erros/avisos; `bash -n` do script Slurm passou. Qwen ocupou a GPU com o contexto exigido.
- O workspace parcial está em `projects/amazon-mvp/runs/pcad-qwen25-14b-full-exploratory-r1/workspace/`. O estágio `complete` gerou relatórios e executou as verificações integradas. Nenhuma implementação foi preenchida manualmente.
- A paleta Amazon já vem do scaffold original (`#131921`, `#232f3e`, `#febd69`, `#ff9900`); o run não substitui esses estilos por tema genérico.

## Estado atualizado em 2026-11-23, 10:53 BRT

- Job `839451` terminou `FAILED`, saída 75, após 7:45:36 da alocação 3/3. O código 75 indica o encerramento planejado pelo controlador antes do limite Slurm; o watcher `839455` completou e registrou `retry: false` por atingir o máximo de alocações. Não há jobs ativos.
- O progresso foi preservado em `pcad/results/b2/progress.json`: 148 casos — E0: 23 `done`/46 `escalated`; E1: 20 `done`/49 `escalated`; E2: 2 `done`/2 `escalated`; E3: 1 `done`/5 `escalated`. O caso E2 `sf.features.corporate.corporate-body.CorporateBody` ficou ativo quando o controlador encerrou.
- Qwen 14B Q4_K_M carregou com contexto 32768 e 15,3 GB na VRAM, validando `OLLAMA_LOAD_TIMEOUT=30m`. A execução de casos E2/E3/E4 ficou incompleta; não há `comparison.json`, decisão de promoção ou `full-progress.json`.
- Naquele estado, ainda não havia reconstrução integral submetida. O run exploratório separado que veio depois está descrito acima. Nenhuma implementação foi completada manualmente.
- A cor da referência não será substituída por tema genérico: o scaffold preserva os estilos da referência (`#131921`, `#232f3e`, `#febd69`, `#ff9900`). Esses arquivos são fornecidos ao harness; não dependem de geração manual pelo agente.

Os detalhes operacionais abaixo registram a preparação e os resultados históricos do b2. O painel foi retomado pelo job `839451` e terminou sem completar os critérios de comparação.

## Resultado de referência e r1

- Bundle: 888 unidades (378 geradas pelo modelo, 510 fornecidas), 44 milestones.
- Referência original, replay real: **378/378 unidades e 44/44 milestones**, incluindo testes PostgreSQL, typecheck e build Next.js.
- Execução `pcad-qwen25-7b-r1`: 233 aceitas, 23 escaladas, 122 bloqueadas, 5/44 milestones; typecheck e build falharam. Não conta como reconstrução completa.
- Código desta execução está em `projects/amazon-mvp/runs/pcad-qwen25-7b-r1/workspace/`; respostas/estado em `state/accepted/` e `state/attempts/`.
- A análise das 23 falhas e protocolo inicial estão em `pcad/amazon-mvp-next-experiments.md` e `pcad/amazon-mvp-r1-failures.json`.

## Experimento b2 validado

- Preparação CPU **838869** passou: validação do bundle, equivalência, replay original real, 378/378 + 44/44 e auditoria de dependências.
- Qwen2.5-Coder 7B e 14B Q4_K_M foram testados em RTX 4090 com contexto efetivo 32768 e residência integral na GPU. Digests e metadados: `pcad/results/b2-download-models.json`.
- O teste sentinela 7B `varied` falhou 9/9 checks em job **838879**. É falha do modelo, não foi reiniciado nem contado como sucesso.
- O job **838978** iniciou o painel e registrou oito casos do controle E0 (Qwen 7B). O job terminou por deadline planejado, e o watcher **838979** reencaminhou para **838980**.
- **838980 falhou por infraestrutura de carregamento**, antes da continuação do painel: log do Ollama mostra `timed out waiting for llama-server to start` após 5 minutos e a API devolveu HTTP 500 ao carregar o Qwen 14B. A GPU comporta o modelo; o default de stall do Ollama foi curto para leitura dos pesos no filesystem compartilhado.
- O watcher **838990** encerrou corretamente sem retry cego. O job **839249** foi submetido em `tupi`, permaneceu `PENDING (Resources)` e foi cancelado sem iniciar depois da mudança para o demo reduzido.
- Correção operacional preparada localmente: definir `OLLAMA_LOAD_TIMEOUT=30m` no job e timeout HTTP de carregamento 2400s no controlador. Não altera contexto, modelo, amostragem ou critérios. O Ollama documenta esta variável como configurável; default é 5m ([configuração oficial](https://github.com/ollama/ollama/blob/main/envconfig/config.go)).

## Plano de continuação registrado antes do job 839451

1. Codigo e testes atualizados foram sincronizados; SHA256 remoto coincide com o checkout local. Testes remotos: **24 passaram**.
2. O painel estava pausado após o cancelamento de `839249`; foi retomado por `839451`. O estado final e os limites restantes estão no registro atualizado acima.
3. Na retomada, foram conferidos `squeue`, `sacct`, logs, `OLLAMA_LOAD_TIMEOUT=30m` e carregamento do 14B dentro da alocação.
4. Se o carregamento voltar a falhar, **não** reenviar automaticamente: conferir `pcad/results/b2-ollama-<job>.log`, filesystem, GPU e traceback; preservar caso e progresso e registrar a decisão em `pcad/results/b2/full-decision.json` (ou arquivo equivalente) antes de encerrar.
5. Se o painel terminar e promover E1/E2 pelos critérios registrados em `pcad/b2-matrix.py`, o watcher CPU lança a coorte completa. Ela executa três réplicas independentes por braço selecionado e controle E0, sempre 32768 tokens, com checkpoint/recovery finita. O runner `pcad/b2-full.py` mede os checks integrados na mesma instância PostgreSQL. Se nenhum braço promover, não há coorte completa automática; examinar `comparison.json` e registrar o próximo experimento sem alterar os critérios a posteriori.
6. A reconstrução completa só é sucesso se uma réplica atingir 378 unidades, 44 milestones, zero escaladas/bloqueadas/pendentes e passar typecheck e build Next.js. Artefatos completos ficam em `pcad/results/b2/project-full/runs/b2-full-<arm>-rN/workspace/`. Não complementar código do modelo manualmente nem contabilizar dependências copiadas como geração.

## Jobs e arquivos b2

- Painel: `pcad/b2-gpu.sbatch` (argumentos `<alocação 1..5> panel`). Watcher: `pcad/b2-watch.sbatch`.
- Progresso e comparação: `pcad/results/b2/progress.json`, `comparison.json`.
- Modelo/calibração: `pcad/results/b2/model-<job>-14b.json`, `model-<job>-7b.json`; logs `pcad/results/b2-ollama-<job>.log`.
- Coorte completa: `pcad/results/b2/full-progress.json`, `full-comparison.json`.
- Não submeter duplicata enquanto houver job ativo ou submissão de estado ambíguo. Conferir `squeue -u "$USER"` e `sacct` primeiro.

## Ambiente, isolamento e metodologia

- Raiz PCAD: `/home/users/rpvanzelotti/dev/SLMs-harness`; raiz local: `C:/Users/Vanzelotti/Desktop/dev/SLMs-harness`.
- Conta autorizada: `rpvanzelotti@pcad.inf.ufrgs.br`; autenticar pela chave SSH existente e passphrase fornecida na conversa. Nunca registrar passphrase/chaves no repo, scripts ou logs.
- Python 3.12, Node 20, pnpm 9, Ollama 0.40.16 e PostgreSQL 16 estão em user space. Sem sudo/Docker.
- `projects/amazon-mvp` é a especificação. O experimento b2 cria variantes sob `pcad/results/b2/`; harness/Slurm operam a infraestrutura. O SLM é o único autor de código candidato. Original Amazon é apenas fonte de replay/validação e não é visível ao sandbox do modelo.
- Contexto de inferência deve permanecer 32768; não reduzir silenciosamente. Modelo 14B deve corresponder ao digest registrado e ficar 100% GPU.

## Verificações locais/remotas recentes

- `tests/test_pcad_b2.py tests/test_pcad_resume.py`: **24 passaram** no PCAD depois da sincronizacao da correcao de timeout e do teste atualizado.
- Limite de tokens exato da conta/agente não está disponível por SSH ou nos artefatos. Este documento é o checkpoint para retomar; ao chegar próximo ao limite disponível, parar após gravar jobs, SHAs, resultados e próxima ação aqui.
- Nunca fazer commit ou push.
