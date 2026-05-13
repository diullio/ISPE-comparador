"""
# ==========================================
# REQUIREMENTS (requirements.txt)
# ==========================================
streamlit>=1.30.0
google-generativeai>=0.4.0
Pillow>=10.0.0
# ==========================================
"""

import streamlit as st
import google.generativeai as genai
import json
import os
import tempfile
from datetime import datetime

# ==========================================
# 1. CONFIGURAÇÃO DA PÁGINA E CSS (CLEAN & TECH)
# ==========================================
st.set_page_config(
    page_title="IA Document Compare",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilização minimalista e tecnológica
st.markdown("""
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
        }
        .stChatMessage {
            border-radius: 8px;
            padding: 10px;
            margin-bottom: 10px;
        }
        /* Ajuste do botão de download com aspecto corporativo */
        .stDownloadButton button {
            width: 100%;
            background-color: #0e1117;
            border: 1px solid #4a4a4a;
            color: #ffffff;
        }
        .stDownloadButton button:hover {
            border-color: #00ffcc;
            color: #00ffcc;
        }
    </style>
""", unsafe_allow_html=True)


# ==========================================
# 2. GERENCIAMENTO DE BANCO DE DADOS (JSON)
# ==========================================
DB_FILE = "chat_database.json"

def init_db():
    """Inicializa o banco de dados JSON se não existir."""
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump({"sessions": []}, f, indent=4)

def save_session_to_db(session_id, messages, files_info):
    """Atualiza ou insere a sessão atual no banco de dados JSON."""
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            db_data = json.load(f)
            
        # Busca sessão existente
        session_idx = next((i for i, s in enumerate(db_data["sessions"]) if s["session_id"] == session_id), None)
        
        session_data = {
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "documents_analyzed": files_info,
            "messages": messages
        }
        
        if session_idx is not None:
            db_data["sessions"][session_idx] = session_data
        else:
            db_data["sessions"].append(session_data)
            
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db_data, f, indent=4, ensure_ascii=False)
            
    except Exception as e:
        st.error(f"Erro ao registrar log no banco de dados: {e}")


# ==========================================
# 3. INICIALIZAÇÃO DE ESTADO (SESSION STATE)
# ==========================================
init_db()

if "session_id" not in st.session_state:
    st.session_state.session_id = datetime.now().strftime("%Y%m%d%H%M%S")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Cache para armazenar os IDs dos arquivos já upados no Gemini (evita re-upload a cada interação)
if "gemini_uploaded_files" not in st.session_state:
    st.session_state.gemini_uploaded_files = {}


# ==========================================
# 4. FUNÇÕES DE INTEGRAÇÃO IA (GEMINI API)
# ==========================================
def process_uploaded_files_to_gemini(uploaded_files, api_key):
    """
    Realiza o upload dos arquivos para a API do Gemini de forma assíncrona/cacheada.
    Retorna uma lista de objetos genai.File.
    """
    genai.configure(api_key=api_key)
    gemini_files = []
    
    for file in uploaded_files:
        file_hash = f"{file.name}_{file.size}" # Identificador simples
        
        # Se o arquivo já foi processado nesta sessão, recupera do cache
        if file_hash in st.session_state.gemini_uploaded_files:
            gemini_files.append(st.session_state.gemini_uploaded_files[file_hash])
            continue
            
        # Salva temporariamente para upload via File API
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{file.name.split('.')[-1]}") as temp_file:
            temp_file.write(file.getvalue())
            temp_path = temp_file.name
            
        try:
            with st.spinner(f"Processando {file.name} na infraestrutura IA..."):
                g_file = genai.upload_file(path=temp_path, display_name=file.name)
                st.session_state.gemini_uploaded_files[file_hash] = g_file
                gemini_files.append(g_file)
        except Exception as e:
            st.sidebar.error(f"Erro no processamento do arquivo {file.name}: {e}")
        finally:
            os.remove(temp_path) # Limpeza de segurança
            
    return gemini_files


# ==========================================
# 5. INTERFACE DO USUÁRIO (UI / UX)
# ==========================================

# --- SIDEBAR (Configurações e Uploads) ---
with st.sidebar:
    st.title("⚙️ Configuração IA")
    st.markdown("---")
    
    api_key = st.text_input("Token (Estilo Password)", type="password", help="Insira sua API Key do Google Gemini.")
    
    st.markdown("### Documentos Fonte")
    uploaded_files = st.file_uploader(
        "Upload de documentos (PDF e IMG)\nAté 3 documentos permitidos.", 
        type=["pdf", "png", "jpg", "jpeg"], 
        accept_multiple_files=True
    )
    
    # Validação de regras de negócio (Limite de arquivos)
    if len(uploaded_files) > 3:
        st.error("⚠️ Limite excedido. Por favor, remova arquivos para manter o máximo de 3 documentos.")
        st.stop()

    st.markdown("---")
    st.markdown("### Exportação de Dados")
    
    # Prepara o JSON da sessão atual para download
    current_session_data = {
        "session_id": st.session_state.session_id,
        "messages": st.session_state.messages
    }
    json_export = json.dumps(current_session_data, indent=4, ensure_ascii=False)
    
    st.download_button(
        label="📄 Exportar Relatório (JSON)",
        data=json_export,
        file_name=f"relatorio_ia_compare_{st.session_state.session_id}.json",
        mime="application/json"
    )

# --- ÁREA PRINCIPAL (Chat e Respostas) ---
st.title("Comparador de Documentos")
st.markdown("Workspace de análise técnica baseada nos documentos fornecidos.")

# Container para as mensagens (Sistema de MSG)
chat_container = st.container()

with chat_container:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

# Bloqueio de interação se não houver Token
if not api_key:
    st.info("Aguardando inserção do Token de API no painel lateral para habilitar o sistema.")
    st.stop()

# --- INPUT DO CHAT ---
prompt = st.chat_input("Insira sua instrução para comparar ou analisar os documentos...")

if prompt:
    # 1. Exibir e registrar mensagem do usuário
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
        
    # 2. Processar arquivos no backend IA
    gemini_files = []
    files_info = []
    if uploaded_files:
        gemini_files = process_uploaded_files_to_gemini(uploaded_files, api_key)
        files_info = [f.name for f in uploaded_files]

    # 3. Montar payload e instanciar modelo
    # Utilizando o modelo 1.5 Pro, ideal para raciocínio complexo sobre múltiplos documentos
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-2.5-flash')
    
    contents = gemini_files + [prompt]
    
    # 4. Geração de Resposta
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        message_placeholder.markdown("Processando análise...")
        
        try:
            response = model.generate_content(contents)
            response_text = response.text
            message_placeholder.markdown(response_text)
            
            # Registrar resposta da IA
            st.session_state.messages.append({"role": "assistant", "content": response_text})
            
            # Registrar evento e metadados no banco JSON para conformidade de auditoria
            save_session_to_db(
                session_id=st.session_state.session_id,
                messages=st.session_state.messages,
                files_info=files_info
            )
            
        except Exception as e:
            error_msg = f"**Erro na comunicação com a API:**\n{e}"
            message_placeholder.error(error_msg)
            # Log de erro interno no sistema
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
