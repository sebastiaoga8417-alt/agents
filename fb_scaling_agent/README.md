# 🚀 FB Scaling Agent

Sistema inteligente de otimização automática de campanhas do Facebook Ads usando arquitetura multi-agente com IA.

## 📋 Visão Geral

O FB Scaling Agent é um sistema autônomo que analisa suas campanhas de Facebook Ads em tempo real e toma decisões inteligentes de otimização baseadas em:

- **Análise Estatística**: Valida significância dos dados antes de qualquer decisão
- **Predição de ROAS**: Prevê performance futura usando machine learning
- **Detecção de Riscos**: Identifica condições perigosas e age como circuit breaker
- **Otimização de Orçamento**: Escala ou reduz budget baseado em performance
- **Identificação de Winners**: Detecta criativos vencedores e sugere expansão

## 🏗️ Arquitetura

```
fb_scaling_agent/
├── core/                      # Componentes fundamentais
│   ├── data_models.py         # Modelos Pydantic (AdSetMetrics, Recommendation, etc.)
│   ├── facebook_client.py     # Cliente da Facebook Marketing API
│   └── redis_client.py        # Cliente Redis com locks distribuídos
├── agents/                    # Camada de inteligência
│   ├── base_agent.py          # Classe abstrata base
│   ├── statistical_agent.py   # Validação de significância estatística
│   ├── predictive_agent.py    # Predição de ROAS usando ML
│   ├── risk_agent.py          # Detecção e mitigação de riscos
│   ├── budget_agent.py        # Decisões de escalonamento de orçamento
│   ├── creative_agent.py      # Identificação de winners
│   └── supervisor_agent.py    # Orquestração de todos os agentes
├── api/                       # API e notificações
│   └── server.py              # FastAPI server (Telegram, webhooks)
├── main.py                    # Ponto de entrada principal
├── config.py                  # Configurações (Pydantic Settings)
└── pyproject.toml             # Dependências (Poetry)
```

## 🎯 Estratégia de Escalonamento

O sistema usa ROAS D1 (1-day click or view) como métrica principal:

| ROAS D1 | Ação | Mudança de Budget |
|---------|------|-------------------|
| ≥ 3.5x | 🚀 Escalar Agressivamente | +70% |
| 2.8x - 3.5x | 📈 Escalar Fortemente | +50% |
| 2.3x - 2.8x | ✅ Escalar Moderadamente | +30% |
| 2.0x - 2.3x | 📊 Manter | 0% |
| < 2.0x | ⚠️ Reduzir | -30% |

**Requisitos:**
- Mínimo de **20 conversões** para escalar
- Mínimo de **5 conversões** para qualquer decisão
- Mínimo de **5.000 impressões** para análise

## 🔒 Sistema de Segurança

O **RiskAgent** atua como circuit breaker, pausando ou mantendo adsets em condições de risco:

- ❌ Gasto > $50 sem conversões
- 🔄 Frequência > 5.0 (saturação de audiência)
- 📉 CTR < 0.5% (criativo fraco)
- 💸 CPA > 3x do target (anomalia de leilão)
- 💰 ROAS < 1.0x com gasto significativo

## 🚀 Instalação

### Pré-requisitos

- Python 3.10+
- Poetry (gerenciador de dependências)
- Redis server
- Conta no Facebook Ads com API configurada

### 1. Clone e instale dependências

```bash
cd fb_scaling_agent
poetry install
```

### 2. Configure as credenciais

```bash
cp .env.example .env
```

Edite o `.env` e preencha:

#### Facebook Ads API

1. Acesse: https://developers.facebook.com/apps/
2. Crie um app ou use um existente
3. Obtenha:
   - `FB_APP_ID`: ID do app
   - `FB_APP_SECRET`: Secret do app
   - `FB_ACCESS_TOKEN`: Token de longa duração (User Token)
   - `FB_AD_ACCOUNT_ID`: ID da conta (formato: `act_123456789`)

#### Telegram Bot (opcional, para notificações)

1. Abra o Telegram e fale com [@BotFather](https://t.me/botfather)
2. Crie um bot: `/newbot`
3. Copie o token
4. Para obter o `CHAT_ID`:
   ```bash
   # Envie uma mensagem para seu bot, depois:
   curl https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
   ```

#### Redis

Se não tiver Redis instalado:

```bash
# macOS
brew install redis
brew services start redis

# Ubuntu/Debian
sudo apt install redis-server
sudo systemctl start redis

# Docker
docker run -d -p 6379:6379 redis:alpine
```

### 3. Execute o sistema

```bash
# Loop principal (otimização)
poetry run python main.py

# API de notificações (em outro terminal)
poetry run python api/server.py
```

## 🎮 Uso

### Modo Dry Run (Simulação)

Por padrão, o sistema roda em **DRY_RUN=True**, apenas simulando ações:

```bash
poetry run python main.py
```

Você verá recomendações detalhadas no console, mas nenhuma mudança será aplicada.

### Modo Produção (Ações Reais)

⚠️ **ATENÇÃO**: Só ative após testar extensivamente!

1. No `.env`, mude: `DRY_RUN=False`
2. No `main.py`, descomente o bloco de aplicação de ações (linhas ~239-264)
3. Execute:

```bash
poetry run python main.py
```

### API de Notificações

A API roda em `http://localhost:8000`:

```bash
# Health check
curl http://localhost:8000/health

# Enviar notificação manualmente (exemplo)
curl -X POST http://localhost:8000/notify/telegram \
  -H "Content-Type: application/json" \
  -d @sample_recommendation.json
```

## 📊 Exemplo de Output

```
🚀 Inicializando FB Scaling Agent...

🤖 Agentes Ativos
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Agente               ┃ Função                                   ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ StatisticalAgent     │ Validação de dados                       │
│ PredictiveAgent      │ Predição de ROAS                         │
│ RiskAgent            │ Detecção de riscos                       │
│ BudgetAgent          │ Decisão de orçamento                     │
│ CreativeAgent        │ Identificação de winners                 │
└──────────────────────┴──────────────────────────────────────────┘

================================================================================
🔄 Iteração #1 - 2025-01-15 10:30:00
================================================================================

📊 Coletando adsets ativos...
✓ 12 adsets coletados

┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Campo                ┃ Valor                                    ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Adset ID             │ 23851234567890                           │
│ Ação                 │ INCREASE_BUDGET                          │
│ Confiança            │ 95%                                      │
│ Agente               │ BudgetAgent                              │
│ Orçamento            │ $200.00 → $340.00 (+70%)                 │
└──────────────────────┴──────────────────────────────────────────┘

╭─ 📝 Análise Detalhada ───────────────────────────────────────────╮
│ 🚀 Performance EXCELENTE!                                        │
│                                                                  │
│ ROAS D1 previsto: 3.68x com 25 conversões.                      │
│ Performance estável e acima do limiar de 3.5x.                  │
│                                                                  │
│ 💰 Recomendação: Aumentar orçamento em 70%                      │
│ Novo orçamento sugerido: $340.00/dia                            │
│                                                                  │
│ Rationale: ROAS forte indica eficiência. Mais budget = mais     │
│ conversões rentáveis.                                            │
╰──────────────────────────────────────────────────────────────────╯

🔒 [DRY RUN] Ação INCREASE_BUDGET não foi aplicada (modo simulação)
```

## 🧪 Testes

```bash
# Executar testes (quando implementados)
poetry run pytest

# Lint e formatação
poetry run black .
poetry run mypy .
```

## 📈 Roadmap

- [ ] Modelo LightGBM treinado para predição de ROAS
- [ ] Dashboard web para visualização de recomendações
- [ ] Integração com Slack além de Telegram
- [ ] A/B testing automático de criativos
- [ ] Análise de tendências e sazonalidade
- [ ] Suporte a múltiplas contas de anúncios
- [ ] Webhooks do Facebook para reação em tempo real
- [ ] Sistema de alertas por e-mail

## 🐛 Troubleshooting

### Erro: "Invalid OAuth access token"

- Verifique se o token não expirou
- Gere um token de longa duração (60 dias)
- Certifique-se de que o app tem as permissões necessárias: `ads_read`, `ads_management`

### Erro: "Cannot connect to Redis"

```bash
# Verifique se o Redis está rodando
redis-cli ping
# Deve retornar: PONG
```

### Nenhum adset encontrado

- Verifique se há adsets **ATIVOS** na conta
- Confirme que o `FB_AD_ACCOUNT_ID` está correto (formato: `act_123456789`)

## 📄 Licença

MIT License - Use livremente!

## 🤝 Contribuindo

Contribuições são bem-vindas! Por favor:

1. Fork o repositório
2. Crie uma branch: `git checkout -b feature/nova-funcionalidade`
3. Commit: `git commit -m "Adiciona nova funcionalidade"`
4. Push: `git push origin feature/nova-funcionalidade`
5. Abra um Pull Request

## ⚠️ Disclaimer

Este sistema toma decisões automatizadas que afetam seu budget de anúncios. Use com cautela:

- Sempre comece em modo **DRY_RUN**
- Teste extensivamente com budgets pequenos
- Monitore de perto nas primeiras semanas
- Ajuste os limiares (`config.py`) de acordo com seu negócio
- O sistema usa dados de atribuição de 1 dia - considere seu ciclo de vendas

**Não nos responsabilizamos por perdas financeiras. Use por sua conta e risco.**

## 📞 Suporte

Para dúvidas, problemas ou sugestões:
- Abra uma issue no GitHub
- Entre em contato: [seu-email@exemplo.com]

---

**Desenvolvido com ❤️ e IA**
