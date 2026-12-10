# Seletor de atualização do Siconfi por período

## Finalidade e limite

O seletor identifica municípios cuja declaração oficial do Siconfi mudou em um período fiscal explicitamente escolhido. Ele compara dois inventários do endpoint público `GET /extrato_entregas` e produz um plano legível por máquina. O coletor `pipeline.acquire.siconfi_delivery_inventory` captura os inventários por exercício e município.

A execução manual `.github/workflows/siconfi-delivery-inventory-sp645.yml` valida a cobertura e o readback, depois guarda o resultado em uma chave versionada no caminho `candidates` do R2. Nenhum demonstrativo fiscal, SQLite, API publicada ou aplicação produtiva é alterado.

O calendário registra uma verificação semanal de metadados para RREO e RGF, mas mantém as duas fontes desativadas. A implantação recorrente só deve ser conectada depois de existir um snapshot oficial durável por exercício e o fluxo de aquisição estar ligado ao período selecionado. O período não é inferido pelo seletor.

## Entrada

Cada inventário JSON declara `complete: true` e `pagination_complete: true` (cobertura integral e paginação concluída) e contém uma lista `municipalities`. Cada item tem `codigo_ibge`, `status`, hashes das respostas e `deliveries`:

- `responded`: consulta bem-sucedida com uma ou mais linhas;
- `empty_not_zero`: consulta bem-sucedida sem linha; ausência no extrato não representa valor fiscal zero nem, por si só, atraso;
- `unavailable`: a fonte não pôde ser consultada, portanto o município não pode ser comparado.

As linhas preservam os campos do extrato usados pelo seletor: `cod_ibge`, `exercicio`, `periodo`, `periodicidade`, `entregavel`, `instituicao`, `tipo_relatorio`, `status_relatorio`, `data_status` e `forma_envio`. Cada município também registra o hash SHA-256 das respostas originais, o hash por página, o número de páginas e o estado de paginação.

O extrato contém metadados de entrega; não substitui os endpoints dos demonstrativos.

O coletor usa o roster SP645 versionado em
`governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv`, consulta `id_ente` e
`an_referencia`, percorre páginas ORDS com `limit` e `offset` e impõe pelo menos um segundo
entre requisições. Uma falha gera registro `unavailable`, mantém o inventário global
incompleto e impede a persistência pelo workflow. `--limit-codes` serve apenas para diagnóstico
e nunca gera `complete: true`.

Para capturar e persistir manualmente o primeiro snapshot, executar o workflow
**SICONFI delivery metadata inventory SP645** na `main`, informando o exercício. O workflow
produz um artefato de diagnóstico e só grava o snapshot candidato versionado no R2 depois de
confirmar cobertura de 645/645 municípios, paginação completa e hash idêntico no readback. Não
há agendamento automático.

### Validação dos snapshots candidatos — 10/12/2026

Foram executadas três capturas integrais do exercício 2026. Todas cobriram o roster SP645, concluíram paginação, fizeram 645 consultas e passaram pela gravação e leitura de retorno no R2:

| Captura | Run | Consulta UTC | R2 candidate key | SHA-256 |
|---|---:|---|---|---|
| Inicial | [48550862615](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48550862615) | 13:13:49 | `sp_645/federal/siconfi/delivery_inventory/2026/candidates/EXTRATO_ENTREGAS_SP645_2026_48550862615.json` | `26704d6bd5d691379e5153db678a9bceb7039e3f3663ae52e8e7cf68f538783b` |
| Repetição | [48562782420](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48562782420) | 14:20:37 | `sp_645/federal/siconfi/delivery_inventory/2026/candidates/EXTRATO_ENTREGAS_SP645_2026_48562782420.json` | `9defc8d8e05dffd425209d95999d5bb9679d622e76829afbfdeb27655778d7a5` |
| Atualização | [48651955559](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48651955559) | 21:29:50 | `sp_645/federal/siconfi/delivery_inventory/2026/candidates/EXTRATO_ENTREGAS_SP645_2026_48651955559.json` | `5cdd9dcb569cdf58719918923a69fd7d4d36f808e46ac2351080d90c039aaa77` |

As duas primeiras capturas registraram 643 municípios com entregas e 2 respostas válidas sem linhas (`empty_not_zero`), totalizando 17.997 linhas; seus 645 hashes de resposta municipal e conteúdo das linhas foram idênticos. A terceira captura também concluiu com 645/645 respostas bem-sucedidas, paginação completa e zero indisponíveis. Seu hash SHA-256 foi conferido no readback do R2.

A comparação geral usou as duas primeiras capturas para as 11 combinações suportadas em 2026: RREO bimestral 1–6; RGF quadrimestral 1–3; RGF semestral 1–2. Cada combinação ficou inalterada em 645 municípios. Depois, a captura mais recente foi comparada com a inicial em RREO B6 no [run 48655461548](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48655461548), artefato `16457569769`, e RGF Q3 no [run 48655571179](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48655571179), artefato `16460531199`. Ambos encontraram 645 inalterados, zero selecionados/incertos/desaparecidos, `dispatch_count=0` e `publication_count=0`; os coletores e a gravação de candidatos foram ignorados.

As três cópias permanecem no prefixo `candidates`; nenhuma foi promovida para baseline canônico. Os runs de RREO B6 e RGF Q3 comprovaram o caminho sem mudanças, não uma aquisição real por delta. A fixture offline do [PR #267](https://github.com/hilaliskandar/mapa_do_tesouro/pull/267) comprovou a seleção de um código e o roundtrip com transporte simulado, mas não chamou Siconfi nem R2. O próximo gate é uma mudança oficial que selecione código(s), seguida de aquisição manual e readback real no R2. Calendário e publicação seguem desativados.

## Fluxo manual de aquisição seletiva em staging

O workflow `.github/workflows/siconfi-periodic-refresh-staging.yml` consome dois snapshots candidatos do R2 por run ID e SHA-256, valida exercício, universo e completude e chama o seletor sem inferir o período. Na versão atual, a aquisição está limitada aos produtos que o painel já suporta: RREO Anexo 03 B6 e RGF Anexos 01/05 Q3.

- Se o plano indicar 645 municípios inalterados, o workflow encerra sem chamar os coletores nem gravar novo candidato de aquisição.
- Se houver municípios selecionados, códigos indeterminados, desaparecidos ou sem baseline interrompem o fluxo para revisão. Caso contrário, o adaptador `pipeline.acquire.siconfi_periodic_refresh` passa somente os códigos selecionados ao coletor existente e limita o output a um diretório por dataset/período.
- A saída é um artefato candidato versionado no R2, com manifesto, plano, códigos e arquivos selecionados; o workflow exige SHA-256 idêntico no readback. Não sobrescreve o snapshot anterior, não compõe uma nova série integral e não publica.
- A execução é manual (`workflow_dispatch`); não há evento `schedule`, dispatcher geral ou promoção automática.

A referência canônica de baseline ainda não foi promovida: os snapshots verificados continuam no prefixo `candidates`. Em 10/12/2026 foram executados dois runs manuais de staging com esses snapshots: RREO B6 no [run 48570734702](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48570734702), artefato `16417407033`, e RGF Q3 no [run 48571017725](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48571017725), artefato `16418020038`. Ambos validaram snapshots e roster 645/645; cada plano registrou 645 inalterados, zero códigos selecionados, indeterminados ou desaparecidos, `dispatch_count=0` e `publication_count=0`. As etapas de baixar geometria, chamar coletores e persistir/readback de candidato foram corretamente ignoradas. Portanto, os runs comprovam somente o caminho sem mudanças; não promovem baseline nem validam a aquisição seletiva com códigos selecionados.



### Fixture controlada do caminho seletivo — 10/12/2026

O teste [PR #267](https://github.com/hilaliskandar/mapa_do_tesouro/pull/267) usa o roster SP645 completo e altera sinteticamente o metadado RREO B6 de um município. O plano seleciona exatamente esse código; o adaptador repassa somente ele ao coletor existente; o teste empacota plano, proveniência e saídas e valida upload/download e SHA-256 em transporte R2 simulado. Core CI, smoke tests Siconfi e Pages Preview passaram. A fixture não chama o Siconfi, não acessa o R2 real e não grava candidato. Assim, ela comprova a lógica seletiva e o roundtrip do cliente com transporte simulado, mas não substitui um staging com uma mudança oficial nem o readback real do candidato.

## Seleção e comparação

1. A execução exige `dataset`, `year`, `periodicity` e `period`. RREO aceita periodicidade `B` e períodos 1–6. RGF aceita `Q` (1–3) ou `S` (1–2); a periodicidade do RGF deve ser informada por execução, pois pode variar por ente e exercício.
2. Para cada código IBGE, filtra-se o entregável oficial: `Relatório Resumido de Execução Orçamentária` para RREO; `Relatório de Gestão Fiscal` para RGF. RGF é restrito a instituições com nome iniciado por “Prefeitura Municipal”, conforme o produto municipal do coletor existente.
3. O seletor compara a identidade de cada linha no snapshot atual e no anterior, limitada ao mesmo exercício, periodicidade e período. A assinatura usa status, data de status e forma de envio. Assim, uma nova homologação ou mudança de metadado de retificação pode selecionar apenas os municípios afetados.
4. `HO` e `RE` são aceitos como estados de entrega para detectar mudança. Seus valores originais são preservados. O seletor não conclui regularidade, atraso, conteúdo correto ou equivalência entre versões.
5. Uma entrega que aparece pela primeira vez seleciona o município. Uma linha que desapareceu vai para `disappeared_codes`, sem exclusão ou refresh automático. Consulta indisponível, status novo/desconhecido, periodicidade ambígua ou metadado insuficiente resultam em `indeterminate_codes` para revisão.
6. Se ativado `--require-sp645`, ambos inventários precisam corresponder à lista oficial SP645 consolidada no repositório. O seletor rejeita universos incompletos ou divergentes.

## Execução manual de planejamento

```bash
python -m pipeline.refresh_siconfi_delivery \
  --current /caminho/snapshot-atual.json \
  --baseline /caminho/snapshot-anterior.json \
  --dataset rreo --year 2026 --periodicity B --period 5 \
  --require-sp645 \
  --output /caminho/plano-rreo-b5-2026.json
```

Para RGF, deve-se informar `--dataset rgf` e a periodicidade municipal (`Q` ou `S`) junto ao período correspondente. O resultado informa `refresh_codes`, municípios sem mudança, casos indeterminados e desaparecimentos. `dispatch_count` e `publication_count` permanecem zero por contrato.

## Portões antes da atualização agendada

1. **Concluído em 10/12:** duas capturas manuais integrais; 645/645 municípios, paginação completa, hashes e readback verificados.
2. **Concluído em 10/12:** repetição idêntica no conteúdo para as 645 respostas; 11 comparações por período sem seleção, indeterminação ou desaparecimento. Os snapshots permanecem candidatos até definir a referência de baseline.
3. **Implementado no fluxo manual de staging:** conectar o plano ao coletor existente para os produtos atuais RREO B6 e RGF Q3; o workflow não tem agenda e mantém a publicação separada.
4. **Concluído em 10/12:** executar o workflow de staging para RREO B6 e RGF Q3 contra os snapshots verificados. Em ambos, 645 municípios inalterados; chamadas aos coletores e gravação de candidato foram ignoradas. Evidências e artefatos: runs [48570734702](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48570734702) e [48571017725](https://github.com/hilaliskandar/mapa_do_tesouro/actions/runs/48571017725), artefatos `16417407033` e `16418020038`.
5. **Concluído em 10/12 — fixture offline:** o teste [PR #267](https://github.com/hilaliskandar/mapa_do_tesouro/pull/267) alterou sinteticamente um metadado, selecionou exatamente um código do roster SP645, confirmou a passagem exclusiva desse código ao coletor e testou pacote e SHA-256 com transporte R2 simulado. Core CI, smoke Siconfi e prévia passaram. Nenhuma API de demonstrativo nem R2 real foi chamada.
6. **Próximo — staging com mudança oficial:** quando o inventário registrar uma alteração real em RREO B6 ou RGF Q3, executar manualmente o fluxo contra snapshots oficiais, validar que somente os códigos afetados são coletados e conferir manifesto, chave candidata e SHA-256 do readback no R2 real. Não fabricar mudança nos snapshots oficiais para forçar esse passo.
7. Depois do staging real, avaliar a referência canônica de baseline. Agenda recorrente só pode ser considerada com evidência de persistência durável e tratamento de vazio/falha; o calendário geral permanece desligado e publicação continua manual.

## Referências oficiais

- [Documentação da API Siconfi](https://apidatalake.tesouro.gov.br/docs/siconfi/) — contrato público, URL base atual, paginação padrão de até 5.000 itens e limite documentado de uma requisição por segundo.
- [Manual de procedimentos das declarações e da MSC](https://siconfi.tesouro.gov.br/siconfi/pages/public/arquivo/conteudo/Manual_de_Procedimentos_Declaracoes_e_MSC_20_12_2024.pdf) — estados de homologação e retificação.
- [Alterar periodicidade do RREO e do RGF](https://manualsiconfi.tesouro.gov.br/gestao/alterar-periodicidade-do-rreo-e-do-rgf) — periodicidade do RGF deve ser tratada por ente e exercício.
- [Coletor de probe já existente](../pipeline/acquire/probe_siconfi_extrato_entregas_2026.py) — nome exato do entregável RREO e filtro de instituição usados no piloto.
