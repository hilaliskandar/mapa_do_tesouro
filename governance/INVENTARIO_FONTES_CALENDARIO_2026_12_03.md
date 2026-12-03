# Inventário operacional de fontes e calendário

**Data de referência:** 03/12/2026  
**Release vigente:** `v0.7.0`  
**Escopo:** fontes oficiais que alimentam ou podem alimentar os indicadores da plataforma estadual; atualização versionada das bases e pacotes publicados. A consulta de metadados de uma API é distinguida da coleta de seus dados.

## Estado verificado

A versão `v0.7.0` está publicada em `https://finbra-tic-tim-referencia.pages.dev`. O workflow de produção #46894954935 concluiu com sucesso e validou o site, as APIs TCESP, os pacotes territoriais e os agregados Transferegov. A seleção TCESP por município/nome e código, RA, RG, RM e AU foi incluída nessa release.

Há duas rotinas federais recorrentes na `main`: a sondagem diária de metadados Transferegov/ObrasGov, às 09h15 de São Paulo, e a agregação Transferegov semanal em staging, às quartas-feiras, às 12h de São Paulo. Os runs #46866211272 e #46874752622 concluíram com sucesso. A primeira rotina verifica três contratos OpenAPI; a segunda consulta a fonte e persiste agregados em staging com leitura de retorno por hash. Nenhuma delas promove dados automaticamente à produção.

Também existe o `Gate B DCA Auto Orchestrator`, agendado de hora em hora, para processar uma fila seletiva de lacunas históricas DCA. O run #46933500346 concluiu com sucesso, com 0 ciclos e fila vazia. Esse mecanismo não atualiza automaticamente a série corrente inteira e não substitui o calendário geral de atualização.

## Matriz de fontes

| Nível e fonte | Consulta inicial e produto existente | Rotina ativa na `main` | Próximo gate de atualização |
|---|---|---|---|
| Municipal, FINBRA/Siconfi DCA | Série estadual 2013–2025 incorporada à base fiscal publicada; acervo e snapshots existentes | Calendário v0.3 contém sondagem proposta, ainda desabilitada; aquisição integral por exercício segue manual | Confirmar endpoint de entrega/retificação e cobertura; executar apenas períodos alterados em staging |
| Municipal, Siconfi RREO e RGF | Fontes oficiais já usadas em séries e análises fiscais; cobertura varia por demonstrativo e exercício | Calendário v0.3 planeja sondagens semanais, desabilitadas até validar cobertura por anexo/período | Fixar anexos, períodos e cobertura elegível; só então executar sondagem de entrega e aquisição incremental |
| Estadual, TCESP — investimentos e programas/ações | Pacotes de 2023–2025 reconstruídos e aprovados para 644 municípios; seleção territorial foi validada na release | Calendário v0.3 planeja sondagem mensal de metadados e verificação trimestral, ambas desabilitadas | Validar cadência e endpoint do conjunto estadual; testar atualização seletiva antes de habilitar staging recorrente |
| Federal, Transferegov | Snapshot agregado incorporado à release; grão município proponente × ano × etapa | Agregação semanal em staging, quarta-feira às 12h; QA e readback R2; publicação automática desligada | Manter a agenda; comparar snapshot e cobertura; promover apenas por release aprovada |
| Federal, ObrasGov | Primeira sondagem dos metadados oficiais e do contrato OpenAPI; 3/3 endpoints oficiais aprovados no run inicial | Sondagem diária às 09h15; sem coleta de registros ou integração de uma série de dados | Definir se há produto agregado da plataforma que justifique uma coleta inicial; até lá, monitorar disponibilidade e schema, sem consultas de detalhe de projetos/processos |
| Apoio territorial, IBGE/SEADE | Catálogos e dimensões territoriais versionados usados na seleção por nome, código, RA, RG, RM e AU | Sem checagem periódica integrada | Verificar atualização de códigos, limites e composições antes de alterar o catálogo; preservar a versão territorial usada em cada pacote |

**Interpretação do nível municipal:** as séries fiscais municipais da plataforma são declarações oficiais encaminhadas ao Siconfi. Não há, na release atual, um monitoramento abrangente de centenas de portais municipais independentes. O cadastro de cada fonte e sua rota de atualização devem refletir o produto efetivamente publicado.

## Calendário geral após correção

O PR #253 foi mesclado em 03/12/2026 no commit `9acf2ed65db306dfc57c9b853a0ef96b74a7a9ee`. A `main` agora contém o catálogo v0.3 focado em oito fontes da plataforma, o planejador determinístico e o workflow de dry-run ligado à própria `main`. O catálogo da antiga branch de integração, com 18 fontes, não foi copiado em bloco.

O run #47107455283 passou com 7 testes e gerou o artefato 15718473151. A simulação anual de 2027 planejou 886 dias-fonte e 946 ações, com `dispatch_count=0`. As oito fontes permanecem `enabled: false`; os fluxos federais dedicados de metadados e agregação Transferegov continuam sendo os únicos agendamentos ativos. A simulação não consulta fontes nem cria snapshots.

A persistência do ledger entre execuções ainda não foi restaurada à `main`, e DCA, RREO/RGF e TCESP ainda não executam aquisições recorrentes. Assim, o calendário geral está operacional como dry-run, mas ainda não como dispatcher de atualizações.

## Sequência operacional

1. **Concluído:** consolidar catálogo v0.3 na `main`, restrito às fontes que alimentam a plataforma; manter desabilitadas as ações sem coletor/QA.
2. Reaproveitar os dados e artefatos já persistidos. Não baixar novamente uma série histórica íntegra só para iniciar o calendário.
3. **Concluído:** restaurar o workflow de dry-run na `main` e validar a simulação anual de 2027; o plano gerado não executa consultas nem despachos.
4. Generalizar a persistência durável do estado das tarefas e dos resultados de staging, usando a infraestrutura existente e chaves idempotentes. Uma falha ou resposta vazia deve preservar o último snapshot válido.
5. Fazer pilotos manuais em staging para DCA, RREO/RGF e TCESP, após confirmar cobertura, endpoints e cadência. Reaproveitar o staging semanal Transferegov; manter ObrasGov somente na sondagem até haver produto agregado definido.
6. Habilitar a execução recorrente por fonte somente depois de persistência durável e QA do piloto. Manter aquisição e QA separados da publicação; a promoção continua pelo workflow formal de release.

**Critério de conclusão:** a `main` contém um inventário executável e coerente com os dados da release; cada fonte tem consulta inicial e última versão rastreáveis; tarefas recorrentes não duplicam coletas; staging preserva snapshots e seus hashes; e nenhuma execução de atualização publica diretamente.

## Pilotos de coleta em staging — 03/12/2026

Foram executadas consultas isoladas a fontes oficiais, com saída em diretório temporário local; nenhuma base publicada ou pacote de produção foi alterado.

| Fonte e recorte | Resultado observado | Hash/limite |
|---|---|---|
| Siconfi RREO, Campinas, Presidente Prudente, Ribeirão Preto, Santos e São Paulo (5 municípios), exercício 2025, RREO Anexo 03 | 5 requisições; 5 linhas normalizadas; RCL observada nos 5 municípios; zero falhas e zero ocorrências de QA | CSV normalizado SHA-256: `4072b4afc8fe52b92037e321e094b54cae89b0c781f82eeedb513725b949aa33`; árvore bruta: `4bd9ebf475e03930a9759658305aafcbc2f31fe24d87479b4199c46799c89c1f` |
| Siconfi RGF, Campinas, Presidente Prudente, Ribeirão Preto, Santos e São Paulo (5 municípios), exercício 2025, Anexos 01 e 05 | 10 requisições; 5 linhas normalizadas; zero falhas e zero ocorrências de QA. Cobertura por campo: despesa com pessoal, RCL, percentual DTP, caixa bruta, RP liquidados no exercício, caixa líquida antes/depois de RP não liquidados: 5/5; RP liquidados de exercícios anteriores: 4/5; RP não liquidados de exercícios anteriores: 3/5; demais obrigações não vinculadas: 1/5. | CSV normalizado SHA-256: `979761f2560f09f245ba1f3adfe22c9143304f32d0ffb476e892df633a4b921f`; árvore bruta: `ccee23fc6c827aa5f4f130f1f914fdaf04b16d1b87bd8a25228524d604623c69`. A variação de cobertura é dado de qualidade a acompanhar por campo; o normalizador não a classificou como erro. |
| TCESP, despesas municipais de Ribeirão Preto, exercício 2026 | ZIP oficial respondeu HTTP 200, atualizado em 02/12/2026 06h26 (São Paulo); 9.741.550 bytes; 113.817 linhas; os campos de programa e ação esperados estão presentes; meses 1–10; nenhuma linha com mês inválido | Fonte: `https://transparencia.tce.sp.gov.br/sites/default/files/csv/despesas-ribeirao-preto-2026.zip`; SHA-256: `92311cfffe7331598d334d769bc0d09fb80d6d7a868ca7abe21e248e6f7a01b1`. Esse arquivo não traz `codigo_municipio_ibge`; a identidade não foi confirmada neste piloto isolado e depende do manifesto anterior usado pelo coletor de atualização. |

**Alcance:** os ensaios Siconfi verificam conectividade, resposta e normalização em cinco municípios; o ensaio TCESP verifica disponibilidade, esquema e cobertura mensal de um arquivo municipal. Eles não equivalem à validação integral SP645, à persistência durável em R2 ou à conciliação do manifesto de identidade TCESP. Por isso, permanecem desabilitadas as tarefas recorrentes de DCA, RREO/RGF e TCESP no calendário geral. Os pilotos confirmam a viabilidade técnica para avançar ao workflow controlado de staging já previsto, sem reaquisição histórica integral.
