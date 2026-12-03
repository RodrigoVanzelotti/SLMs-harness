# Amazon MVP — checkpoint de execução no PCAD

**Atualizado em:** 2026-11-23, 16:12 BRT  
**Run exploratório Qwen 14B:** job `840120` terminou após 00:46:23. O harness registrou todas as 378 unidades de modelo: 221 `done`, 17 `escalated`, 140 `blocked`, 0 pendentes; 7/44 milestones passaram. As verificações integradas de TypeScript e build falharam, então a reconstrução integral **não foi obtida**. O job aparece `FAILED`/saída 1 porque o harness encerrou com resultados de unidades escaladas; geração e avaliação terminaram, não foi timeout nem falha de infraestrutura. O workspace fica em `projects/amazon-mvp/runs/pcad-qwen25-14b-full-exploratory-r1/workspace/`; métricas e logs estão no mesmo diretório. Não reutiliza o r1 nem os dados do painel.

Métricas: 404 chamadas ao modelo, 670.113 tokens de entrada e 166.882 de saída; Qwen 14B Q4_K_M, contexto efetivo 32768 e 15,3 GB em VRAM. O build Next.js compilou, mas falhou na etapa de tipos; entre os erros, há um stub de unidade ainda não implementada (`Metadata` em `src/app/about/page.tsx`). O typecheck também falhou. Não houve correção manual do workspace.

**Painel b2 anterior:** job `839451` terminou `FAILED` com código 75 após 7:45:36; era a alocação 3/3. O recovery `839455` encerrou sem reenviar por atingir o limite configurado. Os resultados parciais foram preservados: 148 casos — E0: 23 `done`/46 `escalated`; E1: 20 `done`/49 `escalated`; E2: 2 `done`/2 `escalated`; E3: 1 `done`/5 `escalated`. Não há `comparison.json` nem coorte completa a partir do b2.

O Qwen 14B carregou com contexto efetivo de 32768 tokens e 100% de residência em VRAM (15,3 GB), confirmando a correção de timeout. Isso só confirma a infraestrutura do modelo; não significa que o braço 14B ou a reconstrução integral passaram.

**Identidade visual:** o target `projects/amazon-mvp` usa o scaffold de estilos da referência fixada, não a paleta do demo lite. A folha `spec/scaffold/apps/storefront/src/app/globals.css` contém, entre outros, `#131921` (cabeçalho), `#232f3e` (navegação), `#febd69` (busca) e `#ff9900` (acento da marca). O SVG da marca especifica o mesmo laranja. O demo lite permanece separado.

**Registro histórico de 12:30 BRT:**  
**Job diagnóstico:** `839249`  
**Estado:** `CANCELLED` antes de iniciar (zero tempo de execução).  
**Conclusão do produto:** a reconstrução SLM completa continua incompleta; a entrega mudou para um demo reduzido executável em `deliverables/amazon-mvp-lite/`.

Este documento registra o estado operacional e experimental observado no Slurm, não uma estimativa de quando a fila será atendida.

## Resumo observado às 12:30 BRT

A reconstrução SLM **não avançou porque os jobs anteriores falharam ou ficaram na fila sem GPU**. A submissão `839249` permaneceu em `PENDING (Resources)` sem previsão de início e foi cancelada após a decisão de reduzir o produto a um demo local que não precisa de GPU.

Não há evidência de bloqueio de permissão ou de código que impeça a execução: a conta pertence aos grupos `tupi`, `grace` e `poti`; o Slurm aceitou o job; e os 24 testes locais/remotos do controlador passaram. Os nós observados estavam ocupados: seis RTX 4090 em `tupi`, dois L40S em `grace` e quatro de cinco RTX 4070 disponíveis em `poti`; `poti2` estava `DOWN`. A causa registrada para a fila é, portanto, **disponibilidade de GPU**, sem ETA conhecido.

O objetivo imediato agora é o demo local de catálogo, busca, sacola e checkout simulado. Ele é uma entrega separada e não altera nem substitui os resultados do benchmark original. A reconstrução SLM completa e o painel b2 ficam pausados. O demo foi servido localmente com HTTP 200 e verificado no navegador: 8 produtos renderizados, busca, atualização da sacola e checkout simulado funcionais; viewport mobile sem overflow horizontal.

## O que já foi concluído

- O bundle e o replay do código original foram validados em ambiente real: **378/378 unidades e 44/44 milestones**, incluindo PostgreSQL, TypeScript e build do Next.js.
- A execução inicial `pcad-qwen25-7b-r1` terminou com **233 aceitas, 23 escaladas, 122 bloqueadas e 5/44 milestones**. Typecheck e build falharam; isso **não** é uma reconstrução completa.
- O diagnóstico das falhas r1 e o plano b2 estão em `pcad/amazon-mvp-next-experiments.md` e `pcad/B2-STATUS.md`.
- A preparação do b2 passou em `838869`. Os testes atuais de controlador/retomada passaram **24/24** no PCAD.
- Os Qwen2.5-Coder 7B e 14B Q4_K_M tiveram calibração de contexto 32768 e uso integral de GPU verificados anteriormente. O 14B cabe na RTX 4090; isso não significa que o painel 14B ou a reconstrução completa tenham terminado.

## O que aconteceu com o painel b2

1. O job `838879` testou o sentinela `varied` com Qwen 7B. O modelo falhou os 9 checks. Essa falha foi mantida como resultado, sem corrigir manualmente o código.
2. O job `838978` iniciou o painel E0 (controle, Qwen 7B) e deixou **8 casos registrados: 3 `done` e 5 `escalated`**, todos da primeira repetição. Terminou por deadline operacional; o watcher `838979` submeteu `838980` para retomar.
3. O job `838980` falhou ao carregar o Qwen 14B: o log do Ollama mostra timeout padrão de cinco minutos ao aguardar `llama-server`, seguido de HTTP 500. O watcher `838990` parou sem reenvio automático, comportamento intencional para não repetir falhas indefinidamente.
4. Foi aumentado o limite de espera de carregamento para `OLLAMA_LOAD_TIMEOUT=30m`, e o timeout HTTP do controlador para 2400 segundos. Isso não altera modelo, contexto, temperatura, amostragem ou critérios científicos.
5. O job `839249` foi submetido como a terceira alocação prevista do painel, mas foi cancelado enquanto ainda pendente depois que a prioridade passou a ser o demo reduzido. Nenhuma GPU foi consumida e os oito casos/estados anteriores permanecem preservados.

## Blockers

| Tipo | Estado | Efeito |
|---|---|---|
| Recursos Slurm | **Painel b2 pausado** | `839249` foi cancelado ainda pendente. Sem GPU não há novas inferências SLM; o demo local não depende desse recurso. |
| Carregamento do 14B | **Correção não retestada** | A tentativa anterior falhou no limite de 5 min. A configuração de 30 min permanece preparada no script b2. |
| Qualidade do modelo 7B | **Falha experimental conhecida** | O sentinela `varied` falhou 9/9. É uma limitação observada do SLM, não bloqueio de infraestrutura. |
| Amostra do painel | **Incompleta** | Só 8 casos do braço E0 foram registrados. Não há comparação `comparison.json`, decisão de promoção ou resultados dos braços E1/E2/E3. |
| Reconstrução integral | **Ainda não iniciada** | Não existe coorte b2 completa nem relatório integrado que satisfaça os critérios abaixo. |
| Permissões e testes do controlador | **Sem blocker conhecido** | Slurm aceitou a submissão; grupos necessários observados; testes 24/24. |

## O que falta executar

1. **Demo reduzido pronto e smoke-tested.** Para executar, siga `deliverables/amazon-mvp-lite/README.md`.
2. Se o benchmark SLM for retomado depois, preparar nova submissão após confirmar recursos, sem reusar o cancelamento como se fosse falha do modelo. A configuração do experimento e os checkpoints anteriores continuam em `pcad/results/b2/`.
3. A reconstrução integral continua exigindo **378/378 unidades de modelo, 44/44 milestones, zero pendentes/escaladas/bloqueadas, typecheck e build Next.js aprovados**. Código manual do demo não pode ser contabilizado como sucesso SLM.

## Como retomar sem duplicar trabalho

Raiz remota: `/home/users/rpvanzelotti/dev/SLMs-harness`.

```bash
squeue -u "$USER" -o '%.12i %.10P %.12T %.12M %.12l %R'
scontrol show job 839249
squeue -j 839249 --start
sacct -j 839249 --format=JobID,JobName,Partition,State,ExitCode,Elapsed,Timelimit,NodeList -P
cat pcad/results/b2/progress.json
```

O arquivo `progress.json` no PCAD mantinha alocação 2, 8 casos E0 (3 `done`, 5 `escalated`) e fase `panel` quando o job diagnóstico foi cancelado.

O cancelamento de `839249` foi intencional por mudança de escopo, não foi falha do modelo. Se houver retomada da experiência, conferir fila, configuração e estado antes de submeter novo job.

## Evidências locais

- Handover operacional detalhado: `pcad/B2-STATUS.md`.
- Logs, métricas de GPU, manifests e checkpoints de `838978`/`838980`: `pcad/results/b2/evidence-838978-838980/` e `pcad/results/b2/b2-evidence-20261121.tar.gz`.
- Código candidato r1 (parcial): `projects/amazon-mvp/runs/pcad-qwen25-7b-r1/workspace/`.
- Demo reduzido executável: `deliverables/amazon-mvp-lite/`; interface e lógica são montagem manual e não contam como geração SLM.
- A cópia do demo também está em `/home/users/rpvanzelotti/dev/SLMs-harness/deliverables/amazon-mvp-lite/` no PCAD.

Sem commit ou push. Não há credenciais SSH neste checkpoint.
