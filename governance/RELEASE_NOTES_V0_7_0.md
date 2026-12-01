# Finanças Municipais SP — versão 0.7.0

release_universe: SP_645

**Escopo:** atualização da consulta estadual de investimentos do TCESP (exercícios 2023–2025), com seleção por nome ou código IBGE de município e por RA, RG, RM e AU; e publicação de agregados do Transferegov por município proponente, ano e etapa.

A base fiscal estadual aprovada na versão 0.6.0 foi preservada. Os dados do Transferegov permanecem agregados; a plataforma não publica transações individuais, identificadores de processos ou dados de favorecidos. A seleção RMRP permanece opcional e desativada por padrão.

## Verificação e publicação

- CI e prévia pós-merge aprovados (execuções 46443037641 e 46443037645).
- A prévia funcional validou 1.932 páginas municipais e 207 pacotes territoriais.
- A publicação em produção depende da execução manual do workflow estadual de Pages, seguida pela aprovação do QA remoto.
- O calendário de atualização das fontes oficiais ainda está em modo de simulação, sem fontes habilitadas ou coleta recorrente. Sua ativação permanece uma frente operacional separada desta release.
