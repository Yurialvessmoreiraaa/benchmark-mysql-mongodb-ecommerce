<div align="center">

# Benchmark MySQL × MongoDB em uma aplicação web de e-commerce

**Análise comparativa de desempenho e implementação: estudo empírico baseado em aplicação web**

![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![MySQL 8.4](https://img.shields.io/badge/MySQL-8.4-4479A1)
![MongoDB 7.0](https://img.shields.io/badge/MongoDB-7.0-47A248)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Locust](https://img.shields.io/badge/Locust-2.46-green)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED)

</div>

Código, scripts de carga e dados brutos do Trabalho de Graduação (TG-II) em Sistemas de Informação da UniRios (Paulo Afonso-BA).

- **Autor:** Yuri Alves Moreira
- **Orientador:** Prof. Romário Elias da Silva Santos
- **Versão do trabalho:** [v1.0](https://github.com/Yurialvessmoreiraaa/benchmark-mysql-mongodb-ecommerce/releases/tag/v1.0)

> **English summary.** This repository contains the code, load-test scripts and raw data of an undergraduate thesis that compares MySQL 8.4 and MongoDB 7.0 behind the *same* FastAPI e-commerce application (direct drivers, no ORM/ODM). A Locust scenario with 10, 50, 100 and 500 concurrent users was run in 240 independent trials (2 databases × 4 load levels × 30 repetitions, 0 failures), measuring client-perceived response time, throughput, CPU and memory per container, and code metrics (SLOC, cyclomatic complexity). Statistical tests: Shapiro-Wilk, Welch's t / Mann-Whitney U, Holm correction, Cohen's d / Cliff's delta. At 500 users, MongoDB reached a median 1,471 req/s versus 992 req/s for MySQL, with a p95 response time of 140 ms versus 855 ms. All data are synthetic. Everything needed to reproduce the study is in this repository.

---

## Sumário
1. [Visão geral](#visão-geral)
2. [Arquitetura](#arquitetura)
3. [Metodologia em resumo](#metodologia-em-resumo)
4. [Resultados em resumo](#resultados-em-resumo)
5. [Estrutura do repositório](#estrutura-do-repositório)
6. [Como reproduzir](#como-reproduzir)
7. [Estrutura dos resultados](#estrutura-dos-resultados)
8. [Limitações](#limitações)
9. [Dados e segurança](#dados-e-segurança)
10. [Como citar](#como-citar)
11. [Licença](#licença)

## Visão geral

O estudo compara o MySQL 8.4 (modelo relacional, 11 tabelas) e o MongoDB 7.0 (documentos com quatro níveis de aninhamento) atrás de **uma mesma API web** em FastAPI, com o padrão *Repository* (um repositório por banco, drivers diretos, sem ORM/ODM). A carga é gerada pelo Locust, de modo que o tempo medido inclui a aplicação, e não apenas o banco.

Perguntas que o estudo procura responder:
- Como o tempo de resposta e a vazão se comportam quando a concorrência cresce de 10 para 500 usuários?
- Quanta CPU e memória a API e o banco consomem em cada caso?
- O custo de tratar documentos (BSON) na API anula a vantagem observada no banco?
- Como o esforço de implementação difere entre os dois repositórios (linhas de código, funções e complexidade ciclomática)?

Terminologia usada no trabalho: **tempo de resposta** é o intervalo percebido pelo cliente (medido pelo Locust, da requisição HTTP à resposta); **latência** é o tempo interno ao servidor.

## Arquitetura

```mermaid
flowchart LR
    L[Locust<br/>10 a 500 usuários] -->|HTTP| A{{API FastAPI<br/>4 workers uvicorn<br/>padrão Repository}}
    A -->|driver direto| M[(MySQL 8.4<br/>porta 8001)]
    A -->|driver direto| G[(MongoDB 7.0<br/>porta 8002)]
```

Em cada ensaio sobem apenas **o banco ensaiado e a sua API**, em contêineres novos (porta 8001 = MySQL, 8002 = MongoDB). A API é a mesma imagem nos dois casos; só muda a variável `DB_BACKEND`.

| Componente | Configuração |
|---|---|
| Banco (cada um) | 4 CPUs, 6 GB; cache de 4 GB (`innodb-buffer-pool-size=4G` / `wiredTigerCacheSizeGB=4`) |
| API | 4 CPUs, 2 GB; 4 *workers* uvicorn; *pool* de 100 conexões |
| Ambiente | Windows 10, Docker Desktop (WSL2), 12 processadores lógicos, 32 GB de RAM (VM do Docker: 7,7 GiB) |

## Metodologia em resumo

- **Dados sintéticos** (Faker, semente fixa 42): 100.000 clientes, 500.000 pedidos, 1.000 produtos. No MySQL, a leitura de um pedido exige 3 consultas e 9 junções; no MongoDB, é uma leitura de documento.
- **Cenário de carga único**, idêntico nos dois bancos (mesmas sequências de requisições por usuário virtual): 50% leitura de pedido, 25% lista de pedidos do cliente, 12% criação, 8% alteração de status, 5% exclusão.
- **Quatro níveis de carga:** 10, 50, 100 e 500 usuários simultâneos; **30 ensaios por banco e nível** (240 no total), com a ordem dos bancos sorteada com semente fixa.
- **Cada ensaio é independente:** contêineres novos, limpeza dos pedidos criados, pré-aquecimento do cache, rampa de 10 s e janela medida de 180 s.
- **Medições:** Locust (tempo de resposta p50/p95/p99, vazão, falhas), `docker stats` (CPU e memória de API e banco) e métricas internas da API.
- **Estatística:** remoção de *outliers* por IQR (1,5×) nas métricas por ensaio, Shapiro-Wilk, teste t de Welch ou Mann-Whitney U, correção de Holm, d de Cohen / delta de Cliff. Uma análise de sensibilidade sem remoção de *outliers* confirmou a direção e a significância das diferenças de cauda (p95 e p99) e da vazão.
- **Esforço de implementação:** SLOC, funções e complexidade ciclomática (radon) dos dois repositórios.

## Resultados em resumo

Medianas de 30 ensaios por condição. Testes estatísticos completos (com correção de Holm) em `results/analysis/tests.csv`.

| Usuários | p95 MySQL (ms) | p95 MongoDB (ms) |
|---:|---:|---:|
| 10 | 21 | 12 |
| 50 | 60,5 | 12 |
| 100 | 205 | 16 |
| 500 | 855 | 140 |

- **Vazão com 500 usuários:** 992 req/s (MySQL) contra 1.471 req/s (MongoDB), cerca de +48%. Não houve falhas nos 240 ensaios.
- **CPU da API por requisição:** o MongoDB gastou mais com 10 usuários (3,81 contra 3,46 ms), praticamente o mesmo com 50 e 100 e **menos** com 500 (1,39 contra 1,45 ms). O custo de tratar documentos na API não anulou a vantagem observada.
- **Memória:** a API do MongoDB usou entre 11% e 14% mais memória, e o banco entre 0,7% (10 usuários) e 6,1% (500 usuários).
- **Código:** 184 SLOC e complexidade ciclomática total 43 no repositório do MySQL, contra 140 SLOC e 55 no do MongoDB (24% menos linhas, mas maior complexidade total).
- **Ensaios complementares** (500 usuários, uma só sessão, ordem alternada): mediana de 983 req/s (MySQL) e 1.426 req/s (MongoDB). A leitura dos contadores de travas do InnoDB registrou entre 0 e 8 esperas por ensaio, o que indica que a disputa por travas não explica a lentidão do MySQL nas leituras.

<table>
<tr>
<td><img src="results/analysis/fig_latencia.png" alt="Tempo de resposta por nível de carga" width="400"></td>
<td><img src="results/analysis/fig_vazao.png" alt="Vazão por nível de carga" width="400"></td>
</tr>
<tr>
<td><img src="results/analysis/fig_cpu.png" alt="CPU por nível de carga" width="400"></td>
<td><img src="results/analysis/fig_memoria.png" alt="Memória por nível de carga" width="400"></td>
</tr>
</table>

Tabelas completas, testes estatísticos e figuras: [`results/analysis/`](results/analysis) (`summary.csv`, `tests.csv`, `dataset.csv`, `resultados.md`).

## Estrutura do repositório

```
.
├── api/                    API FastAPI (app/, Dockerfile, requirements-api.txt, smoke_test.ps1)
│   └── app/repositories/   mysql_repository.py e mongo_repository.py (padrão Repository)
├── data-generation/        seed.py (carga sintética determinística), seed_reference.py
├── sql/                    schema.sql (MySQL, 3FN) e mongo-init.js (coleção com validação $jsonSchema)
├── load-tests/             locustfile.py, run_experiments.py, warmup.py, cleanup.py, analysis.py,
│                           extra_tests.ps1, saturation.ps1
├── results/                raw/ (240 ensaios), analysis/ (consolidados), extra/, controle_*, environment.txt
├── docker-compose.yml      bancos e APIs com limites de CPU/memória
├── dev.ps1                 atalhos: start | stop | status | pilot
├── requirements.txt        dependências (versões fixas)
├── .env.example            modelo do arquivo .env
├── CITATION.cff            metadados para citação
└── LICENSE                 MIT
```

## Como reproduzir

**Requisitos:** Windows 10/11, Docker Desktop com WSL2 (VM com pelo menos 8 GB de RAM e 4 CPUs), Python 3.12 e PowerShell. O experimento completo leva cerca de **17 horas** (o orquestrador pode ser interrompido com Ctrl+C e retomado).

```powershell
# 1. Ambiente Python
git clone https://github.com/Yurialvessmoreiraaa/benchmark-mysql-mongodb-ecommerce.git
cd benchmark-mysql-mongodb-ecommerce
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Senha do MySQL (o arquivo .env não é versionado)
Copy-Item .env.example .env
notepad .env                      # troque TROQUE_ESTA_SENHA por uma senha sua

# 3. Subir os bancos
docker compose up -d --wait mysql mongodb

# 4. Criar o esquema e as coleções
$pw = ((Get-Content .env | Where-Object { $_ -match '^MYSQL_ROOT_PASSWORD=' }) -split '=', 2)[1]
docker cp sql\schema.sql bench-mysql:/tmp/schema.sql
docker exec -e MYSQL_PWD=$pw bench-mysql sh -c "mysql -uroot ecommerce < /tmp/schema.sql"
docker cp sql\mongo-init.js bench-mongo:/tmp/mongo-init.js
docker exec bench-mongo mongosh --quiet --file /tmp/mongo-init.js

# 5. Carga sintética nos dois bancos (use --users 1000 --orders 5000 para um teste rápido)
python data-generation/seed.py

# 6. Subir as APIs e fazer um teste de sanidade (10 usuários, 30 s por banco)
.\dev.ps1 start
.\dev.ps1 pilot

# 7. Experimento completo (240 ensaios) e análise
python load-tests\run_experiments.py --dry-run     # mostra o plano e o tempo estimado
python load-tests\run_experiments.py
python load-tests\analysis.py                      # gera results/analysis
```

Para um teste rápido do orquestrador: `python load-tests\run_experiments.py --levels 10 --trials 1 --duration 20`.

Os resultados dependem do hardware e do estado da máquina. Evite executar outros programas pesados durante os ensaios.

## Estrutura dos resultados

- `results/raw/<banco>_u<usuários>_t<ensaio>/`: um diretório por ensaio (CSV do Locust, `api_metrics.json`, `docker_stats.csv`, `done.json`). Somente ensaios com `done.json` entram na análise.
- `results/analysis/`: arquivos consolidados gerados por `load-tests/analysis.py`.
- `results/controle_*`: testes de controle (outra sessão, 500 usuários, 190 s, cache frio e aquecido).
- `results/extra/`: ensaios complementares (10 ensaios de 500 usuários em uma mesma sessão, 5 por banco, ordem alternada, com a leitura dos contadores `Innodb_row_lock_waits` e `Innodb_row_lock_time`). O script é `load-tests/extra_tests.ps1` e o resumo está em `results/extra/resumo.csv`.
- `results/environment.txt`: versões do ambiente usado.

Alguns diretórios de `results/raw` contêm `failed.txt`: são tentativas iniciais interrompidas por um erro de leitura do CSV do Locust (valor `N/A`), corrigido no orquestrador. O ensaio foi repetido do zero, e só a repetição bem-sucedida (`done.json`) foi analisada.

## Limitações

- **Uma única máquina**, com Windows 10 e Docker Desktop sobre WSL2; os valores absolutos não se transferem para outros ambientes, e a diferença entre sessões foi observada (principalmente no MySQL).
- **Um único cenário de carga** (mistura de leitura e escrita de pedidos) e **dados sintéticos**; outros padrões de acesso podem produzir resultados diferentes.
- **Esforço de implementação** medido apenas por métricas de código; o tempo e o esforço de modelagem e a agilidade de codificação não foram medidos diretamente.
- **Integridade referencial:** no MongoDB, parte dessa responsabilidade ficou a cargo da aplicação.
- **Configurações:** além dos limites de recursos e do tamanho do cache, os bancos usam configurações padrão; ajustes finos poderiam alterar a magnitude das diferenças.
- Os ensaios complementares têm apenas 5 repetições por banco e servem de evidência adicional, não de análise principal.

## Dados e segurança

- Todos os dados são **sintéticos** (Faker, semente fixa 42). CPFs e *hashes* de senha são fictícios; não há dados pessoais reais.
- A senha do MySQL fica somente no arquivo local `.env`, que o Git ignora. Nunca versione esse arquivo.
- Esta configuração serve **apenas a benchmarks locais**: o MongoDB roda sem autenticação, as portas dos bancos (3306 e 27017) e das APIs (8001 e 8002) ficam publicadas no host, e os *endpoints* `/_metrics` não têm autenticação. Não exponha esses serviços na internet.

## Como citar

Veja [`CITATION.cff`](CITATION.cff) (o GitHub oferece o botão *Cite this repository*). Em BibTeX:

```bibtex
@misc{moreira2026benchmark,
  author       = {Moreira, Yuri Alves},
  title        = {Benchmark MySQL x MongoDB em uma aplica{\c{c}}{\~a}o web de e-commerce},
  year         = {2026},
  note         = {Trabalho de Gradua{\c{c}}{\~a}o, Sistemas de Informa{\c{c}}{\~a}o, UniRios},
  howpublished = {\url{https://github.com/Yurialvessmoreiraaa/benchmark-mysql-mongodb-ecommerce}}
}
```

## Licença

Código sob licença [MIT](LICENSE). Os dados são sintéticos.
