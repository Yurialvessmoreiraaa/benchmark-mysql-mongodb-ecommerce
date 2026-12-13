# Resultados dos ensaios

## Latência p50 (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 4.00 [4.00–4.00] | 4.00 [4.00–4.00] | +0% | valores identicos | 1,0000 | +0.00 (desprezível) |
| 50 | 3.00 [3.00–3.00] | 3.00 [3.00–3.00] | +0% | valores identicos | 1,0000 | +0.00 (desprezível) |
| 100 | 4.00 [4.00–4.00] | 3.50 [3.00–4.00] | -12% | Mann-Whitney U | 0,0002 | +0.50 (grande) |
| 500 | 12.00 [11.00–15.00] | 7.00 [6.00–7.00] | -42% | Mann-Whitney U | <0,0001 | +1.00 (grande) |

## Latência p95 (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 21.00 [20.00–23.00] | 12.00 [12.00–13.00] | -43% | Mann-Whitney U | <0,0001 | +1.00 (grande) |
| 50 | 60.50 [54.25–70.25] | 12.00 [10.00–56.00] | -80% | Mann-Whitney U | 0,0008 | +0.65 (grande) |
| 100 | 205 [110–268] | 16.00 [14.00–40.00] | -92% | Mann-Whitney U | <0,0001 | +0.98 (grande) |
| 500 | 855 [658–1.100] | 140 [97.50–155] | -84% | t de Welch | <0,0001 | +3.06 (grande) |

## Latência p99 (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 67.00 [65.75–69.50] | 25.50 [23.00–135] | -62% | Mann-Whitney U | 0,0402 | +0.48 (grande) |
| 50 | 670 [330–1.200] | 64.00 [45.00–260] | -90% | Mann-Whitney U | <0,0001 | +0.77 (grande) |
| 100 | 1.450 [920–1.900] | 53.00 [49.00–180] | -96% | Mann-Whitney U | <0,0001 | +1.00 (grande) |
| 500 | 3.800 [3.225–4.450] | 680 [595–852] | -82% | t de Welch | <0,0001 | +4.25 (grande) |

## Vazão (req/s)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 31.59 [31.33–31.81] | 31.79 [31.53–32.02] | +1% | Mann-Whitney U | 0,1818 | -0.36 (médio) |
| 50 | 147 [141–152] | 160 [156–161] | +9% | Mann-Whitney U | <0,0001 | -0.86 (grande) |
| 100 | 273 [268–283] | 322 [314–323] | +18% | Mann-Whitney U | <0,0001 | -1.00 (grande) |
| 500 | 992 [933–1.060] | 1.471 [1.454–1.496] | +48% | t de Welch | <0,0001 | -6.07 (grande) |

## Taxa de falhas (%)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | +nan% | valores identicos | 1,0000 | +0.00 (desprezível) |
| 50 | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | +nan% | valores identicos | 1,0000 | +0.00 (desprezível) |
| 100 | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | +nan% | valores identicos | 1,0000 | +0.00 (desprezível) |
| 500 | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | +nan% | valores identicos | 1,0000 | +0.00 (desprezível) |

## CPU do banco (%)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 5.90 [5.88–6.03] | 11.80 [11.70–11.80] | +100% | Mann-Whitney U | <0,0001 | -1.00 (grande) |
| 50 | 13.20 [12.70–13.70] | 15.80 [15.70–16.20] | +20% | t de Welch | <0,0001 | -5.15 (grande) |
| 100 | 20.55 [20.00–21.12] | 22.20 [21.90–22.40] | +8% | t de Welch | <0,0001 | -2.21 (grande) |
| 500 | 71.15 [67.83–77.75] | 69.00 [67.30–70.20] | -3% | t de Welch | 0,0971 | +0.70 (médio) |

## CPU da API (%)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 10.75 [10.50–10.90] | 12.05 [12.00–12.20] | +12% | t de Welch | <0,0001 | -5.08 (grande) |
| 50 | 22.55 [22.08–23.12] | 24.55 [24.23–25.12] | +9% | t de Welch | <0,0001 | -2.63 (grande) |
| 100 | 37.00 [36.20–38.10] | 43.50 [42.40–44.30] | +18% | t de Welch | <0,0001 | -3.89 (grande) |
| 500 | 142 [136–154] | 205 [199–210] | +44% | t de Welch | <0,0001 | -4.83 (grande) |

## CPU do banco por requisição (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 1.89 [1.85–1.95] | 3.70 [3.66–3.75] | +96% | Mann-Whitney U | <0,0001 | -1.00 (grande) |
| 50 | 0.89 [0.87–0.91] | 1.00 [0.98–1.02] | +12% | t de Welch | <0,0001 | -3.78 (grande) |
| 100 | 0.75 [0.74–0.78] | 0.69 [0.69–0.71] | -7% | Mann-Whitney U | <0,0001 | +0.98 (grande) |
| 500 | 0.72 [0.70–0.73] | 0.47 [0.46–0.48] | -35% | Mann-Whitney U | <0,0001 | +1.00 (grande) |

## CPU da API por requisição (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 3.46 [3.37–3.55] | 3.83 [3.77–3.85] | +11% | t de Welch | <0,0001 | -3.21 (grande) |
| 50 | 1.55 [1.52–1.57] | 1.55 [1.53–1.58] | +0% | t de Welch | 1,0000 | -0.33 (pequeno) |
| 100 | 1.34 [1.33–1.36] | 1.35 [1.33–1.38] | +1% | t de Welch | 0,4588 | -0.50 (médio) |
| 500 | 1.44 [1.43–1.47] | 1.38 [1.37–1.40] | -5% | t de Welch | <0,0001 | +1.88 (grande) |

## Memória da API (MiB)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 200 [198–200] | 222 [221–222] | +11% | Mann-Whitney U | <0,0001 | -1.00 (grande) |
| 50 | 201 [201–202] | 224 [224–225] | +11% | t de Welch | <0,0001 | -27.69 (grande) |
| 100 | 203 [202–204] | 225 [224–226] | +11% | t de Welch | <0,0001 | -20.63 (grande) |
| 500 | 212 [211–213] | 243 [241–245] | +14% | t de Welch | <0,0001 | -12.50 (grande) |

## Memória do banco (MiB)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 1.365 [1.356–1.371] | 1.374 [1.371–1.379] | +1% | Mann-Whitney U | 0,0012 | -0.61 (grande) |
| 50 | 1.382 [1.379–1.384] | 1.390 [1.383–1.398] | +1% | t de Welch | <0,0001 | -1.45 (grande) |
| 100 | 1.393 [1.390–1.395] | 1.402 [1.396–1.417] | +1% | Mann-Whitney U | <0,0001 | -0.75 (grande) |
| 500 | 1.427 [1.425–1.430] | 1.514 [1.508–1.519] | +6% | t de Welch | <0,0001 | -13.59 (grande) |

## Persistência, leitura de pedido, p50 (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 1.79 [1.78–1.80] | 1.09 [1.08–1.10] | -39% | t de Welch | <0,0001 | +44.56 (grande) |
| 50 | 1.67 [1.65–1.67] | 0.94 [0.94–0.95] | -43% | t de Welch | <0,0001 | +56.37 (grande) |
| 100 | 1.79 [1.78–1.83] | 1.02 [1.00–1.03] | -43% | t de Welch | <0,0001 | +28.38 (grande) |
| 500 | 4.15 [3.90–4.50] | 1.89 [1.84–1.93] | -55% | Mann-Whitney U | <0,0001 | +1.00 (grande) |

## Persistência, leitura de pedido, p95 (ms)

| Usuários | MySQL: mediana [Q1–Q3] | MongoDB: mediana [Q1–Q3] | Δ MongoDB vs MySQL | Teste | p (Holm) | Efeito |
|---:|---|---|---:|---|---:|---|
| 10 | 6.65 [6.60–6.73] | 3.56 [3.54–3.60] | -46% | t de Welch | <0,0001 | +38.88 (grande) |
| 50 | 2.99 [2.91–3.13] | 2.18 [2.08–2.23] | -27% | t de Welch | <0,0001 | +5.60 (grande) |
| 100 | 5.45 [5.07–6.02] | 3.62 [3.44–3.77] | -33% | t de Welch | <0,0001 | +3.90 (grande) |
| 500 | 625 [463–784] | 28.88 [20.64–42.78] | -95% | Mann-Whitney U | <0,0001 | +1.00 (grande) |

## Esforço de implementação (H3)

| Banco | Arquivos | SLOC | LLOC | Comentários | Funções | CC total | CC média | CC máxima |
|---|---|---|---|---|---|---|---|---|
| MySQL | mysql_repository.py | 184 | 96 | 5 | 15 | 43 | 2.87 | 11 |
| MongoDB | mongo_repository.py + ids.py | 140 | 101 | 6 | 19 | 55 | 2.89 | 14 |
