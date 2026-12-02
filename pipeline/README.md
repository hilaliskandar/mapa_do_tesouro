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

## Transferegov em agregado municipal

`pipeline/acquire/sp645_transferegov_financial.py` consulta os arquivos públicos oficiais de propostas, convênios, desembolsos e pagamentos. A extração associa o município proponente ao código IBGE, converte valores para centavos inteiros e agrupa por `codigo_ibge × ano × etapa`.

As linhas e chaves de origem são usadas somente durante o processamento no runner. O pacote de staging contém `municipio_ano.csv` e `qa.json`; não contém SQLite de eventos nem identificadores de proposta, convênio ou pagamento. Desembolso e pagamento são etapas distintas e não aditivas. O código IBGE identifica o proponente e não comprova a localização física do projeto.

O workflow grava o pacote agregado no R2 e valida o retorno por hash e conteúdo. A primeira carga de staging passou em 02/12/2026: foram verificados 16.662 grupos município-ano-etapa no readback do R2. O objeto está registrado no catálogo de fontes com o SHA-256 e a execução de origem.

A recorrência semanal ainda está pendente de integração ao fluxo operacional. A carga permanece em staging: nenhuma execução promove dados ao site ou publica release automaticamente.
