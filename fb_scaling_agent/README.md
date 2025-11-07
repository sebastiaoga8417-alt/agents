# 🎯 FB Scaling Agent - Commander Dashboard

## Sistema Autônomo de Otimização de Anúncios do Facebook

Este é um sistema completo de otimização automatizada de campanhas do Facebook Ads, com um painel de controle interativo em tempo real.

### 🏗️ Arquitetura

O sistema funciona em três componentes coordenados:

1. **Agente Autônomo (`main.py`)**: Loop de otimização que monitora adsets, analisa performance e executa ações
2. **Backend API (`api/server.py`)**: Hub de comunicação FastAPI com WebSocket para streaming em tempo real
3. **Dashboard (`dashboard/app.py`)**: Interface Streamlit para monitoramento e controle manual

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│   Agent     │────────>│   Redis     │────────>│   WebSocket │
│  main.py    │ Pub/Sub │   Pub/Sub   │  Stream │   Clients   │
└─────────────┘         └─────────────┘         └─────────────┘
       │                       │                        │
       │                       │                        │
       v                       v                        v
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│  Facebook   │         │   Redis     │         │  Dashboard  │
│     API     │         │   Cache     │         │  app.py     │
└─────────────┘         └─────────────┘         └─────────────┘
```

### ✨ Funcionalidades

#### Agente Autônomo
- ✅ Monitoramento contínuo de todos os adsets ativos
- ✅ Análise automática de ROAS e métricas de performance
- ✅ Decisões inteligentes baseadas em regras:
  - **ROAS ≥ 2.3**: Aumenta orçamento automaticamente
  - **ROAS < 2.0**: Pausa o adset para evitar perdas
  - **2.0 ≤ ROAS < 2.3**: Mantém orçamento atual
- ✅ Streaming de logs em tempo real via Redis Pub/Sub

#### Dashboard Interativo
- 📊 **Visão Geral**: Métricas consolidadas e tabela de adsets
- 📡 **Log em Tempo Real**: Stream de decisões do agente via WebSocket
- 🎮 **Controle Manual**: Ações em massa em adsets selecionados
- 🎨 **Interface Profissional**: Design dark theme otimizado
- 🔄 **Auto-refresh**: Atualização automática configurável

### 🚀 Quick Start

#### 1. Pré-requisitos

```bash
# Python 3.10+
python --version

# Redis (para Pub/Sub e cache)
redis-server --version
```

#### 2. Instalação

```bash
# Clone o repositório
git clone <repo-url>
cd fb_scaling_agent

# Crie um ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# Instale as dependências
pip install -r requirements.txt
```

#### 3. Configuração

```bash
# Copie o arquivo de exemplo
cp .env.example .env

# Edite o .env com suas credenciais
nano .env
```

Preencha as seguintes variáveis:

```env
FACEBOOK_ACCESS_TOKEN=seu_token_aqui
FACEBOOK_APP_SECRET=seu_app_secret
FACEBOOK_AD_ACCOUNT_ID=act_1234567890

REDIS_HOST=localhost
REDIS_PORT=6379
```

#### 4. Iniciar o Sistema

**Opção A: Manualmente (3 terminais)**

```bash
# Terminal 1: Redis
redis-server

# Terminal 2: API Server
cd fb_scaling_agent
python -m api.server

# Terminal 3: Agent
cd fb_scaling_agent
python main.py

# Terminal 4: Dashboard
cd fb_scaling_agent
streamlit run dashboard/app.py --server.port 8501
```

**Opção B: Docker Compose** (recomendado)

```bash
docker-compose up -d
```

#### 5. Acessar o Dashboard

Abra seu navegador em: **http://localhost:8501**

### 📚 Estrutura do Projeto

```
fb_scaling_agent/
├── main.py                    # Loop principal do agente
├── requirements.txt           # Dependências Python
├── .env.example              # Exemplo de configuração
├── docker-compose.yml        # Orquestração Docker
│
├── core/                     # Módulos principais
│   ├── __init__.py
│   ├── config.py            # Configurações
│   ├── models.py            # Modelos Pydantic
│   ├── facebook_client.py   # Cliente Facebook API
│   ├── redis_client.py      # Cliente Redis
│   └── supervisor.py        # Lógica de decisão
│
├── api/                      # Backend FastAPI
│   ├── __init__.py
│   └── server.py            # Endpoints REST + WebSocket
│
└── dashboard/               # Frontend Streamlit
    ├── __init__.py
    ├── app.py              # Interface principal
    ├── api_client.py       # Cliente HTTP/WebSocket
    └── style.css           # Estilos customizados
```

### 🎮 Como Usar o Dashboard

#### Monitoramento

1. A tab **"Visão Geral"** mostra:
   - Métricas consolidadas (Investimento, Receita, ROAS Médio)
   - Tabela de todos os adsets com filtros
   - Seleção múltipla de adsets

2. A tab **"Log de Ações em Tempo Real"** exibe:
   - Decisões do agente em tempo real
   - Ações executadas (automáticas e manuais)
   - Erros e avisos do sistema

#### Controle Manual

1. Selecione um ou mais adsets na tabela (clique nas linhas)
2. Na sidebar, escolha uma ação:
   - **Pausar**: Pausa os adsets selecionados
   - **Reativar**: Reativa adsets pausados
   - **Aumentar Orçamento (%)**: Aumenta por percentual
   - **Definir Orçamento ($)**: Define valor fixo
3. Clique em "⚡ Executar Ação em Massa"

### 🔧 Configurações Avançadas

#### Ajustar Regras de Otimização

Edite `.env`:

```env
MIN_ROAS_THRESHOLD=2.0      # ROAS mínimo aceitável
TARGET_ROAS=2.3             # ROAS ideal para escalar
MAX_BUDGET_INCREASE_PERCENT=20  # Máximo aumento de orçamento
CHECK_INTERVAL_SECONDS=300  # Intervalo entre verificações
```

#### Customizar Lógica de Decisão

Edite `core/supervisor.py` - método `analyze_adset()`:

```python
def analyze_adset(self, metrics: AdSetMetrics) -> Recommendation:
    # Sua lógica customizada aqui
    pass
```

### 🐳 Deployment com Docker

```bash
# Build e start
docker-compose up -d

# Ver logs
docker-compose logs -f

# Stop
docker-compose down

# Rebuild após mudanças
docker-compose up -d --build
```

### 📊 API Endpoints

#### REST Endpoints

- `GET /` - Health check
- `GET /api/v1/dashboard/data` - Dados do dashboard
- `POST /api/v1/dashboard/action` - Executar ação

#### WebSocket

- `WS /ws/logs` - Stream de logs em tempo real

### 🔒 Segurança

- ✅ Credenciais via variáveis de ambiente
- ✅ Validação de dados com Pydantic
- ✅ Tratamento de erros robusto
- ⚠️ **Importante**: Não commite o arquivo `.env`!

### 🤝 Contribuindo

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

### 📝 Licença

Este projeto é licenciado sob a MIT License.

### 🆘 Troubleshooting

#### Erro de conexão com Redis
```bash
# Verifique se Redis está rodando
redis-cli ping
# Deve retornar: PONG
```

#### Dashboard não atualiza
- Verifique se o agente (`main.py`) está rodando
- Verifique se o servidor API está acessível em `http://localhost:8000`
- Teste a conexão: `curl http://localhost:8000/`

#### Erro na API do Facebook
- Verifique se o token de acesso é válido
- Confirme as permissões: `ads_read`, `ads_management`
- Teste no [Graph API Explorer](https://developers.facebook.com/tools/explorer/)

### 📞 Suporte

Para questões e suporte, abra uma issue no GitHub.

---

**Built with ❤️ for autonomous ad optimization**
