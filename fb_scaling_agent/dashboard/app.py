"""
Commander Dashboard - The Control Panel

This is the interactive command center for the FB Scaling Agent.
It provides real-time monitoring and manual intervention capabilities.
"""
import streamlit as st
import pandas as pd
import asyncio
import time
from datetime import datetime
from pathlib import Path
import sys

# Add parent directory to path to import api_client
sys.path.append(str(Path(__file__).parent.parent))

from dashboard.api_client import (
    get_dashboard_data_sync,
    post_action_sync,
    get_logs_async
)


# Page configuration
st.set_page_config(
    page_title="FB Scaling Agent - Commander Dashboard",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)


def load_css():
    """Load custom CSS styles."""
    css_path = Path(__file__).parent / "style.css"
    if css_path.exists():
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


load_css()


# Initialize session state
if "selected_rows" not in st.session_state:
    st.session_state.selected_rows = []
if "logs" not in st.session_state:
    st.session_state.logs = []
if "last_update" not in st.session_state:
    st.session_state.last_update = datetime.now()
if "api_url" not in st.session_state:
    st.session_state.api_url = "http://localhost:8000"


def get_roas_color(roas: float) -> str:
    """Return color based on ROAS value."""
    if roas >= 2.3:
        return "background-color: rgba(0, 255, 136, 0.2)"  # Green
    elif roas >= 2.0:
        return "background-color: rgba(255, 170, 0, 0.2)"  # Yellow
    else:
        return "background-color: rgba(255, 68, 68, 0.2)"  # Red


def style_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply styling to the dataframe."""
    if "roas" in df.columns:
        return df.style.applymap(
            lambda x: get_roas_color(x) if isinstance(x, (int, float)) else "",
            subset=["roas"]
        )
    return df


def format_currency(value: float) -> str:
    """Format value as currency."""
    return f"${value:,.2f}"


def format_percentage(value: float) -> str:
    """Format value as percentage."""
    return f"{value:.2f}%"


# ============================================================================
# SIDEBAR - Action Controls
# ============================================================================

with st.sidebar:
    st.title("🎮 Painel de Ações")

    st.markdown("---")

    # API Configuration
    st.subheader("⚙️ Configuração")
    api_url = st.text_input(
        "URL da API",
        value=st.session_state.api_url,
        help="URL do servidor FastAPI"
    )
    st.session_state.api_url = api_url

    st.markdown("---")

    # Action Controls
    st.subheader("🚀 Ação em Massa")

    action_type = st.selectbox(
        "Tipo de Ação",
        options=[
            "Pausar",
            "Reativar",
            "Aumentar Orçamento (%)",
            "Definir Orçamento ($)"
        ],
        help="Selecione a ação a ser executada nos adsets selecionados"
    )

    action_value = None
    if "Orçamento" in action_type:
        if "%" in action_type:
            action_value = st.number_input(
                "Percentual de Aumento",
                min_value=1,
                max_value=100,
                value=20,
                help="Percentual para aumentar o orçamento"
            )
        else:
            action_value = st.number_input(
                "Novo Orçamento Diário ($)",
                min_value=1.0,
                max_value=10000.0,
                value=100.0,
                step=10.0,
                help="Novo orçamento diário em dólares"
            )

    execute_button = st.button(
        "⚡ Executar Ação em Massa",
        type="primary",
        use_container_width=True
    )

    st.markdown("---")

    # Auto-refresh control
    st.subheader("🔄 Auto-Refresh")
    auto_refresh = st.checkbox("Ativar", value=True)
    refresh_interval = st.slider(
        "Intervalo (segundos)",
        min_value=10,
        max_value=300,
        value=60,
        step=10
    )

    # Manual refresh button
    if st.button("🔃 Atualizar Agora", use_container_width=True):
        st.rerun()


# ============================================================================
# MAIN CONTENT
# ============================================================================

st.title("🎯 Painel de Comando - Agente de Escalonamento")

# Create tabs
tab1, tab2 = st.tabs(["📊 Visão Geral", "📡 Log de Ações em Tempo Real"])


# ============================================================================
# TAB 1: Overview
# ============================================================================

with tab1:
    # Fetch dashboard data
    with st.spinner("Carregando dados..."):
        data = get_dashboard_data_sync(st.session_state.api_url)

    if data is None:
        st.error("❌ Erro ao conectar com a API. Verifique se o servidor está rodando.")
    else:
        # Summary metrics
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.metric(
                "💰 Investimento Total",
                format_currency(data.get("total_spend", 0))
            )

        with col2:
            st.metric(
                "📈 Receita Total",
                format_currency(data.get("total_revenue", 0))
            )

        with col3:
            avg_roas = data.get("average_roas", 0)
            roas_delta = avg_roas - 2.0  # Delta from minimum threshold
            st.metric(
                "📊 ROAS Médio",
                f"{avg_roas:.2f}",
                delta=f"{roas_delta:+.2f}",
                delta_color="normal"
            )

        with col4:
            st.metric(
                "✅ AdSets Ativos",
                data.get("active_adsets", 0)
            )

        with col5:
            st.metric(
                "⏸️ AdSets Pausados",
                data.get("paused_adsets", 0)
            )

        st.markdown("---")

        # AdSets table
        adsets = data.get("adsets", [])

        if not adsets:
            st.warning("⚠️ Nenhum AdSet encontrado. O agente ainda não coletou dados.")
        else:
            # Convert to DataFrame
            df = pd.DataFrame(adsets)

            # Format columns
            if not df.empty:
                # Rename columns for better display
                column_mapping = {
                    "adset_name": "Nome do AdSet",
                    "campaign_name": "Campanha",
                    "status": "Status",
                    "daily_budget": "Orçamento Diário",
                    "spend": "Investimento",
                    "revenue": "Receita",
                    "roas": "ROAS",
                    "cpa": "CPA",
                    "conversions": "Conversões",
                    "impressions": "Impressões",
                    "clicks": "Cliques",
                    "ctr": "CTR"
                }

                df_display = df.rename(columns=column_mapping)

                # Format currency and percentage columns
                if "Orçamento Diário" in df_display.columns:
                    df_display["Orçamento Diário"] = df_display["Orçamento Diário"].apply(
                        lambda x: format_currency(x) if pd.notna(x) else "$0.00"
                    )
                if "Investimento" in df_display.columns:
                    df_display["Investimento"] = df_display["Investimento"].apply(
                        lambda x: format_currency(x) if pd.notna(x) else "$0.00"
                    )
                if "Receita" in df_display.columns:
                    df_display["Receita"] = df_display["Receita"].apply(
                        lambda x: format_currency(x) if pd.notna(x) else "$0.00"
                    )
                if "CPA" in df_display.columns:
                    df_display["CPA"] = df_display["CPA"].apply(
                        lambda x: format_currency(x) if pd.notna(x) else "$0.00"
                    )
                if "CTR" in df_display.columns:
                    df_display["CTR"] = df_display["CTR"].apply(
                        lambda x: format_percentage(x) if pd.notna(x) else "0.00%"
                    )

                # Filters
                st.subheader("🔍 Filtros")
                col_filter1, col_filter2 = st.columns(2)

                with col_filter1:
                    if "Campanha" in df_display.columns:
                        campaigns = ["Todas"] + sorted(df_display["Campanha"].unique().tolist())
                        selected_campaign = st.selectbox("Campanha", campaigns)
                    else:
                        selected_campaign = "Todas"

                with col_filter2:
                    if "Status" in df_display.columns:
                        statuses = ["Todos"] + sorted(df_display["Status"].unique().tolist())
                        selected_status = st.selectbox("Status", statuses)
                    else:
                        selected_status = "Todos"

                # Apply filters
                df_filtered = df_display.copy()
                if selected_campaign != "Todas":
                    df_filtered = df_filtered[df_filtered["Campanha"] == selected_campaign]
                if selected_status != "Todos":
                    df_filtered = df_filtered[df_filtered["Status"] == selected_status]

                st.markdown("---")

                # Display table with selection
                st.subheader(f"📋 AdSets ({len(df_filtered)} resultados)")

                # Display dataframe with selection
                event = st.dataframe(
                    df_filtered,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="multi-row",
                    key="adsets_table"
                )

                # Store selected rows
                if event and event.selection and "rows" in event.selection:
                    selected_indices = event.selection["rows"]
                    st.session_state.selected_rows = df.iloc[selected_indices]["adset_id"].tolist()
                else:
                    st.session_state.selected_rows = []

                # Show selection info
                if st.session_state.selected_rows:
                    st.info(f"✓ {len(st.session_state.selected_rows)} AdSet(s) selecionado(s)")

        # Last update time
        st.caption(f"Última atualização: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


# ============================================================================
# TAB 2: Real-Time Logs
# ============================================================================

with tab2:
    st.subheader("📡 Logs do Sistema de Agentes")

    st.info(
        "Este painel mostra as decisões e ações do agente em tempo real. "
        "Os logs são transmitidos via WebSocket."
    )

    # Log container
    log_container = st.container()

    with log_container:
        # Display recent logs from session state
        if st.session_state.logs:
            for log in reversed(st.session_state.logs[-50:]):  # Show last 50 logs
                log_type = log.get("type", "info")
                timestamp = log.get("timestamp", "")

                # Format log based on type
                if log_type == "recommendation":
                    icon = "🤖"
                    adset_name = log.get("adset_name", "Unknown")
                    rec_type = log.get("recommendation_type", "")
                    roas = log.get("current_roas", 0)
                    reason = log.get("reason", "")

                    st.markdown(
                        f"{icon} **{timestamp}** - "
                        f"AdSet: *{adset_name}* | "
                        f"ROAS: {roas:.2f} | "
                        f"Ação: **{rec_type}** | "
                        f"{reason}"
                    )

                elif log_type == "action_executed":
                    st.success(
                        f"✅ **{timestamp}** - "
                        f"Ação executada: {log.get('action', '')} "
                        f"(AdSet: {log.get('adset_id', '')})"
                    )

                elif log_type == "action_failed":
                    st.error(
                        f"❌ **{timestamp}** - "
                        f"Falha na ação: {log.get('action', '')} "
                        f"(AdSet: {log.get('adset_id', '')})"
                    )

                elif log_type == "manual_action":
                    st.info(
                        f"👤 **{timestamp}** - "
                        f"Ação manual: {log.get('action', '')} "
                        f"(AdSet: {log.get('adset_id', '')})"
                    )

                elif log_type == "error":
                    st.error(f"⚠️ **{timestamp}** - Erro: {log.get('message', '')}")

                else:
                    st.json(log)

        else:
            st.info("⏳ Aguardando logs do agente...")

    # Note about WebSocket
    st.caption(
        "💡 **Nota:** Para receber logs em tempo real, certifique-se de que "
        "o agente (main.py) e o servidor API estão rodando."
    )


# ============================================================================
# ACTION EXECUTION LOGIC
# ============================================================================

if execute_button:
    if not st.session_state.selected_rows:
        st.sidebar.warning("⚠️ Nenhum AdSet selecionado!")
    else:
        # Map action type to API action
        action_mapping = {
            "Pausar": "PAUSE",
            "Reativar": "ACTIVATE",
            "Aumentar Orçamento (%)": "INCREASE_BUDGET_PERCENT",
            "Definir Orçamento ($)": "SET_BUDGET"
        }

        payload = {
            "action": action_mapping[action_type],
            "adset_ids": st.session_state.selected_rows,
            "value": action_value
        }

        with st.sidebar:
            with st.spinner("Executando ação..."):
                result = post_action_sync(payload, st.session_state.api_url)

            if result:
                success_count = len(result.get("success", []))
                failed_count = len(result.get("failed", []))

                if success_count > 0:
                    st.success(f"✅ Ação executada com sucesso em {success_count} AdSet(s)!")

                if failed_count > 0:
                    st.error(f"❌ Falha em {failed_count} AdSet(s)")

                # Add to logs
                st.session_state.logs.append({
                    "type": "manual_action",
                    "action": action_type,
                    "adsets": st.session_state.selected_rows,
                    "timestamp": datetime.now().isoformat()
                })

                # Refresh data
                time.sleep(1)
                st.rerun()
            else:
                st.error("❌ Erro ao executar ação")


# ============================================================================
# AUTO-REFRESH LOGIC
# ============================================================================

if auto_refresh:
    time.sleep(refresh_interval)
    st.rerun()
