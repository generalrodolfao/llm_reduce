# LLM Calculate Price Briefing

Otimização de Custos com Roteamento Inteligente de Modelos.

## Conteúdo

- `llm-calculate-price-briefing.html` — Briefing unificado (benchmark + simulador de custos + estratégia)
- `llm-calculate-price-briefing.pdf` — Versão PDF do briefing
- `llm-benchmarks-custos.html` — Apresentação completa (23 slides)
- `llm-benchmarks-custos.pdf` — PDF da apresentação
- `cost-simulator.html` — Simulador de custos interativo
- `llm_bench/` — Ferramenta de benchmark (código + dados brutos + resultados)

## Dados

- 5 modelos testados via OpenRouter
- 8 tarefas em 4 categorias (math, coding, reasoning, safety)
- Dados brutos em `llm_bench/benchmark_results/`
- Atividade do OpenRouter em `llm_bench/openrouter_activity_2026-06-18.csv`

## Stack

- Python (llm_bench)
- HTML/CSS/JS + Chart.js (apresentação e briefing)
- Playwright (geração de PDF)
- LiteLLM + OpenRouter (execução dos benchmarks)

