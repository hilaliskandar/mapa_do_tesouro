# Pipeline

O pipeline implementará os estágios lógicos definidos em `governance/METHODOLOGY.md` e produzirá a base SQLite canônica, artefatos estáticos e manifesto de build.


## Reconstrução ponta a ponta

A base analítica inicial pode ser reconstruída por:

```bash
python -m pipeline.build.build_analytical_database \
  FINBRA_TIC_TIM_30M_BASE_MULTIFONTES_2013_2025_v0_4.xlsx \
  --database data/financas_municipais_sp.sqlite \
  --overwrite
```

A sequência executada é:

```text
ingestão
→ documentação
→ agregações/indicadores anuais
→ estatísticas 2021–2025
→ tipologias transparentes
→ seis marcadores comparáveis
→ pares prioritários/recíprocos
```

A promoção para `approved` continua condicionada aos QA de paridade e à decisão metodológica sobre o agregado territorial.
# Atualização federal de transferências

O workflow `sp645-transferegov-financial.yml` executa uma coleta semanal dos arquivos oficiais abertos do Transferegov, às quartas-feiras ao meio-dia no horário de Brasília. A rotina associa os eventos às propostas e aos convênios da prefeitura proponente e agrega por código IBGE, ano e etapa (`desembolso` ou `pagamento`). Os valores são convertidos a centavos inteiros; as etapas permanecem separadas e não devem ser somadas entre si.

Os arquivos nacionais ZIP/CSV são processados temporariamente no runner. A saída arquivada no R2 contém somente `municipio_ano.csv` e `qa.json`; o primeiro traz município, ano, etapa, quantidade de eventos e valor agregado. IDs e linhas individuais não são persistidos. O município identifica o proponente do instrumento, não a localização física de eventual obra.

O resultado vai para uma chave de staging privada, com hash SHA-256 e leitura de retorno para conferência. Essa execução não altera catálogo canônico, base da plataforma ou publicação. A checagem diária de metadados OpenAPI de Transferegov e ObrasGov permanece separada, conforme `data/catalogs/transferegov_refresh_calendar.json`.
