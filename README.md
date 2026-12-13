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
2. `pip install -r api\requirements-api.txt` e instale locust, faker, pandas, scipy e radon
3. `Copy-Item .env.example .env` e defina a senha em `MYSQL_ROOT_PASSWORD`
4. `docker compose up -d --wait` e rode o script de carga em `data-generation/seed.py`
5. `.\dev.ps1 start` e `.\dev.ps1 pilot` (teste rapido de sanidade)
6. `python load-tests\run_experiments.py --dry-run` (ver o plano) e depois `python load-tests\run_experiments.py` (experimento completo, retomavel com Ctrl+C)
7. `python load-tests\analysis.py` (gera `results/analysis`)

Ambiente do estudo: Windows 10, Docker Desktop/WSL2, 12 processadores logicos, 32 GB de RAM.
Containers: banco 4 CPUs/6 GB; API 4 CPUs/2 GB (4 workers uvicorn).

## Licenca
MIT (codigo). Os dados sao sinteticos (gerados com Faker).
## Ensaios complementares
Em `results/extra/` estao os 10 ensaios de 500 usuarios executados em uma mesma sessao (5 por banco, ordem alternada)
e a leitura dos contadores de travas do InnoDB (`Innodb_row_lock_waits` e `Innodb_row_lock_time`).
O script e `load-tests/extra_tests.ps1`; o resumo esta em `results/extra/resumo.csv`.

## Como citar
Veja `CITATION.cff`.