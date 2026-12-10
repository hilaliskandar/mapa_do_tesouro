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

1. Executar o workflow manual e revisar o artefato: 645 municípios, erros, paginação,
   distribuição de status e hashes. Não aceitar snapshot incompleto.
2. Repetir a captura para construir o baseline durável por exercício e validar consistência do formato e endpoint oficial.
3. Conectar o plano à aquisição existente por município e período, incluindo Anexo 03 do RREO e Anexos 01/05 do RGF que o produto já suporta.
4. Validar no R2 a atualização somente das partições selecionadas, mantendo snapshots anteriores e manifesto de proveniência.
5. Rodar o primeiro ciclo de comparação e aquisição como dry run, revisar a cobertura e uma
   amostra e só depois habilitar o calendário. Publicação permanece separada da aquisição.

## Referências oficiais

- [Documentação da API Siconfi](https://apidatalake.tesouro.gov.br/docs/siconfi/) — contrato público, URL base atual, paginação padrão de até 5.000 itens e limite documentado de uma requisição por segundo.
- [Manual de procedimentos das declarações e da MSC](https://siconfi.tesouro.gov.br/siconfi/pages/public/arquivo/conteudo/Manual_de_Procedimentos_Declaracoes_e_MSC_20_12_2024.pdf) — estados de homologação e retificação.
- [Alterar periodicidade do RREO e do RGF](https://manualsiconfi.tesouro.gov.br/gestao/alterar-periodicidade-do-rreo-e-do-rgf) — periodicidade do RGF deve ser tratada por ente e exercício.
- [Coletor de probe já existente](../pipeline/acquire/probe_siconfi_extrato_entregas_2026.py) — nome exato do entregável RREO e filtro de instituição usados no piloto.
