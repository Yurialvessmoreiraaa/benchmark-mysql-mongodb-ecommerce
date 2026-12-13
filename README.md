# Benchmark MySQL x MongoDB em uma aplicacao web de e-commerce

Codigo, scripts e dados do TCC "Analise Comparativa de Desempenho e Implementacao entre MySQL e MongoDB:
estudo empirico baseado em aplicacao web" (Sistemas de Informacao, UniRios, Paulo Afonso-BA).

Autor: Yuri Alves Moreira. Orientador: Prof. Romario Elias da Silva Santos.

## O que ha aqui
| Pasta/arquivo | Conteudo |
|---|---|
| `docker-compose.yml` | MySQL 8.4 e MongoDB 7.0 com limites de CPU/memoria |
| `sql/` | Modelo relacional (11 tabelas) e colecoes/indices do MongoDB |
| `data-generation/` | Carga sintetica com Faker (100.000 clientes, 500.000 pedidos) |
| `api/` | API FastAPI com padrao Repository (um repositorio por banco, driver direto, sem ORM/ODM) |
| `load-tests/locustfile.py` | Cenario de carga do Locust |
| `load-tests/run_experiments.py` | Orquestrador: 2 bancos x 4 niveis (10/50/100/500 usuarios) x 30 ensaios |
| `load-tests/analysis.py` | Estatistica (Shapiro-Wilk, Welch/Mann-Whitney, Holm, Cohen d / Cliff delta) e figuras |
| `results/raw/` | Dados brutos dos 240 ensaios (Locust CSV, metricas da API, docker stats) |
| `results/analysis/` | CSVs consolidados e figuras |
| `dev.ps1` | Atalhos (start, stop, status, pilot) |

## Como reproduzir (Windows 10/11, Docker Desktop com WSL2, PowerShell, Python 3)
1. `python -m venv .venv` e `.\.venv\Scripts\Activate.ps1`
2. `pip install -r requirements.txt` (todas as dependencias, com versoes fixas; a imagem da API usa `api/requirements-api.txt`)
3. `Copy-Item .env.example .env` e defina a senha em `MYSQL_ROOT_PASSWORD`
4. `docker compose up -d --wait` e rode o script de carga em `data-generation/seed.py`
5. `.\dev.ps1 start` e `.\dev.ps1 pilot` (teste rapido de sanidade)
6. `python load-tests\run_experiments.py --dry-run` (ver o plano) e depois `python load-tests\run_experiments.py` (experimento completo, retomavel com Ctrl+C)
7. `python load-tests\analysis.py` (gera `results/analysis`)

Ambiente do estudo: Windows 10, Docker Desktop/WSL2, 12 processadores logicos, 32 GB de RAM.
Containers: banco 4 CPUs/6 GB; API 4 CPUs/2 GB (4 workers uvicorn).

## Resultados em resumo (mediana de 30 ensaios por condicao)
| Usuarios | p95 MySQL (ms) | p95 MongoDB (ms) |
|---|---|---|
| 10 | 21 | 12 |
| 50 | 60,5 | 12 |
| 100 | 205 | 16 |
| 500 | 855 | 140 |

Com 500 usuarios, a vazao mediana foi de 992 req/s (MySQL) e 1.471 req/s (MongoDB). Nao houve falhas nos 240 ensaios.
Tabelas completas, testes estatisticos e figuras: `results/analysis/` (`summary.csv`, `tests.csv`, `dataset.csv`, `resultados.md`).

## Estrutura dos resultados
- `results/raw/<banco>_u<usuarios>_t<ensaio>/`: um diretorio por ensaio (CSV do Locust, `api_metrics.json`, `docker_stats.csv`, `done.json`). Somente ensaios com `done.json` entram na analise.
- `results/analysis/`: arquivos consolidados gerados por `load-tests/analysis.py`.
- `results/controle_*`: testes de controle (outra sessao, 500 usuarios, 190 s).
- `results/extra/`: ensaios complementares (ver secao acima).
- `results/environment.txt`: versoes do ambiente usado.

Observacao: alguns diretorios de `results/raw` contem `failed.txt`. Sao tentativas iniciais interrompidas por um erro de leitura do CSV do Locust
(valor `N/A`), corrigido no orquestrador; o ensaio foi repetido do zero e so a repeticao bem-sucedida (`done.json`) foi analisada.

## Tempo e requisitos
- O experimento completo (240 ensaios) leva cerca de 17 horas; o orquestrador pode ser interrompido (Ctrl+C) e retomado.
- Docker Desktop com ao menos 8 GB de RAM e 4 CPUs disponiveis para a VM; Python 3.12; PowerShell.
- Para reproduzir, evite executar outros programas pesados durante os ensaios; os resultados dependem do hardware.

## Dados e seguranca
- Todos os dados sao sinteticos (Faker, semente fixa 42). CPFs e hashes de senha sao ficticios; nao ha dados pessoais reais.
- A senha do MySQL fica apenas no arquivo local `.env` (ignorado pelo Git); nunca versione esse arquivo.
- Esta configuracao serve somente a benchmarks locais: o MongoDB roda sem autenticacao, as portas dos bancos (3306, 27017) e das APIs
  (8001, 8002) ficam publicadas no host, e os endpoints `/_metrics` nao tem autenticacao. Nao exponha esses servicos na internet.

## Licenca
MIT (codigo). Os dados sao sinteticos (gerados com Faker).
## Ensaios complementares
Em `results/extra/` estao os 10 ensaios de 500 usuarios executados em uma mesma sessao (5 por banco, ordem alternada)
e a leitura dos contadores de travas do InnoDB (`Innodb_row_lock_waits` e `Innodb_row_lock_time`).
O script e `load-tests/extra_tests.ps1`; o resumo esta em `results/extra/resumo.csv`.

## Como citar
Veja `CITATION.cff`.