# Inventário operacional de fontes e calendário

**Data de referência:** 03/12/2026  
**Release vigente:** `v0.7.0`  
**Escopo:** fontes oficiais que alimentam ou podem alimentar os indicadores da plataforma estadual; atualização versionada das bases e pacotes publicados. A consulta de metadados de uma API é distinguida da coleta de seus dados.

## Estado verificado

A versão `v0.7.0` está publicada em `https://finbra-tic-tim-referencia.pages.dev`. O workflow de produção #46894954935 concluiu com sucesso e validou o site, as APIs TCESP, os pacotes territoriais e os agregados Transferegov. A seleção TCESP por município/nome e código, RA, RG, RM e AU foi incluída nessa release.

Há duas rotinas federais recorrentes na `main`: a sondagem diária de metadados Transferegov/ObrasGov, às 09h15 de São Paulo, e a agregação Transferegov semanal em staging, às quartas-feiras, às 12h de São Paulo. Os runs #46866211272 e #46874752622 concluíram com sucesso. A primeira rotina verifica três contratos OpenAPI; a segunda consulta a fonte e persiste agregados em staging com leitura de retorno por hash. Nenhuma delas promove dados automaticamente à produção.

## Matriz de fontes

| Nível e fonte | Consulta inicial e produto existente | Rotina ativa na `main` | Próximo gate de atualização |
|---|---|---|---|
| Municipal, FINBRA/Siconfi DCA | Série estadual 2013–2025 incorporada à base fiscal publicada; acervo e snapshots existentes | Aquisição integral por exercício é manual; sem calendário recorrente integrado | Conferir entregas/retificações, atualizar somente exercícios alterados e validar cobertura e hash antes do staging |
| Municipal, Siconfi RREO e RGF | Fontes oficiais já usadas em séries e análises fiscais; cobertura varia por demonstrativo e exercício | Coletores e workflows de aquisição/teste, sem dispatcher recorrente comum | Fixar o conjunto de anexos, períodos e cobertura municipal elegível; agendar sondagem de entrega antes de baixar |
| Estadual, TCESP — investimentos e programas/ações | Pacotes de 2023–2025 reconstruídos e aprovados para 644 municípios; seleção territorial foi validada na release | Sem rotina de refresh periódico | Verificar publicação de novos exercícios/retificações; só reconstruir exercícios alterados e manter o corte municipal validado |
| Federal, Transferegov | Snapshot agregado incorporado à release; grão município proponente × ano × etapa | Agregação semanal em staging, quarta-feira às 12h; QA e readback R2; publicação automática desligada | Manter a agenda; comparar snapshot e cobertura; promover apenas por release aprovada |
| Federal, ObrasGov | Primeira sondagem dos metadados oficiais e do contrato OpenAPI; 1/1 fonte aprovada no grupo de 3 endpoints federais | Sondagem diária às 09h15; sem coleta de registros ou integração de uma série de dados | Definir se há produto agregado da plataforma que justifique uma coleta inicial; até lá, monitorar disponibilidade e schema, sem consultas de detalhe de projetos/processos |
| Apoio territorial, IBGE/SEADE | Catálogos e dimensões territoriais versionados usados na seleção por nome, código, RA, RG, RM e AU | Sem checagem periódica integrada | Verificar atualização de códigos, limites e composições antes de alterar o catálogo; preservar a versão territorial usada em cada pacote |

**Interpretação do nível municipal:** as séries fiscais municipais da plataforma são declarações oficiais encaminhadas ao Siconfi. Não há, na release atual, um monitoramento abrangente de centenas de portais municipais independentes. O cadastro de cada fonte e sua rota de atualização devem refletir o produto efetivamente publicado.

## Lacuna no calendário geral

O catálogo geral versionado `data/catalogs/source_refresh_calendar.json`, o planejador `pipeline/refresh_calendar.py` e o ledger `pipeline/refresh_ledger.py` constam da branch de integração, mas não da `main`. Apesar disso, `.github/workflows/source-refresh-calendar-dry-run.yml` está na `main` e referencia esses caminhos ausentes; o gatilho `push` também aponta para a antiga branch de integração. Portanto, esse workflow não é hoje um calendário geral executável na linha de release. O dry-run documentado para 2027 comprova a branch de integração, não a operação corrente da `main`.

Esse calendário geral também não deve ser ativado como está: sua versão 0.2 contém 18 fontes desabilitadas, inclusive fontes auxiliares e trilhas não incorporadas à release. Primeiro é necessário selecionar as fontes efetivamente usadas no produto, reconciliar suas consultas iniciais e deixar clara a diferença entre sondagem, aquisição, staging e publicação.

## Sequência operacional

1. Consolidar este inventário como catálogo canônico na `main`, com URL oficial, responsável pelo dado, produto/indicador alimentado, exercício/período, última consulta comprovada, cobertura, método e hash do snapshot.
2. Reaproveitar os dados e artefatos já persistidos. Não baixar novamente uma série histórica íntegra só para iniciar o calendário.
3. Corrigir ou substituir o workflow geral de dry-run para que use apenas arquivos existentes na `main`; simular primeiro as fontes fiscais centrais e os dois fluxos federais já agendados.
4. Generalizar a persistência durável do estado das tarefas e dos resultados de staging, usando a infraestrutura existente e chaves idempotentes. Uma falha ou resposta vazia deve preservar o último snapshot válido.
5. Habilitar em staging, por fonte, as atualizações de DCA, RREO/RGF e TCESP depois de fixar cobertura e periodicidade oficial. Manter Transferegov no staging semanal existente e ObrasGov somente na sondagem até haver produto agregado definido.
6. Manter a publicação separada do calendário: aquisição e QA automáticos não alteram a versão pública; a promoção continua pelo workflow formal de release, com validação dos dados e da interface.

**Critério de conclusão:** a `main` contém um inventário executável e coerente com os dados da release; cada fonte tem consulta inicial e última versão rastreáveis; tarefas recorrentes não duplicam coletas; staging preserva snapshots e seus hashes; e nenhuma execução de atualização publica diretamente.