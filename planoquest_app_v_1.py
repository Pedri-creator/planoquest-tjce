import streamlit as st
import pandas as pd
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    import gspread
except ImportError:
    gspread = None

st.set_page_config(
    page_title="PlanoQuest",
    page_icon="📚",
    layout="wide"
)

# =========================
# BANCO DE DADOS SQLITE
# =========================

DB_PATH = Path("planoquest.db")

# =========================
# GOOGLE SHEETS ONLINE
# =========================
# Para usar no celular, publique o app no Streamlit Cloud e configure os secrets:
# [gcp_service_account]
# type = "service_account"
# project_id = "..."
# private_key_id = "..."
# private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
# client_email = "..."
# client_id = "..."
# auth_uri = "https://accounts.google.com/o/oauth2/auth"
# token_uri = "https://oauth2.googleapis.com/token"
# auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
# client_x509_cert_url = "..."
#
# spreadsheet_id = "ID_DA_SUA_PLANILHA"

SHEETS_ABAS = {
    "questoes": ["Data", "Objetivo", "Matéria", "Assunto", "Questões", "Acertos", "Erros", "Aproveitamento"],
    "erros": ["Data", "Objetivo", "Matéria", "Assunto", "Motivo", "Observação"],
    "rotina": ["chave", "valor"],
    "metas_semanais": ["Semana início", "Semana fim", "Meta questões", "Meta redações", "Meta revisões", "Meta simulados"],
    "simulados": ["Data", "Tipo", "Questões", "Acertos", "Erros", "Tempo minutos", "Aproveitamento", "Tempo por questão", "Dificuldade", "Observação"],
    "redacoes": ["Data", "Objetivo", "Tema", "Tipo de texto", "Nota total", "Competência 1", "Competência 2", "Competência 3", "Competência 4", "Competência 5", "Gramática", "Conteúdo", "Estrutura", "Argumentação", "Tempo minutos", "Pontos fortes", "Pontos a melhorar", "Observação"],
}


def usando_google_sheets():
    try:
        return gspread is not None and "gcp_service_account" in st.secrets and "spreadsheet_id" in st.secrets
    except Exception:
        return False


@st.cache_resource
def conectar_google_sheets():
    if not usando_google_sheets():
        return None

    credenciais = dict(st.secrets["gcp_service_account"])
    cliente = gspread.service_account_from_dict(credenciais)
    return cliente.open_by_key(st.secrets["spreadsheet_id"])


def obter_aba(nome_aba):
    planilha = conectar_google_sheets()
    if planilha is None:
        return None

    try:
        aba = planilha.worksheet(nome_aba)
    except gspread.WorksheetNotFound:
        aba = planilha.add_worksheet(title=nome_aba, rows=1000, cols=30)
        aba.append_row(SHEETS_ABAS[nome_aba])

    valores = aba.get_all_values()
    if not valores:
        aba.append_row(SHEETS_ABAS[nome_aba])

    return aba


def carregar_google_sheets(nome_aba):
    aba = obter_aba(nome_aba)
    if aba is None:
        return pd.DataFrame(columns=SHEETS_ABAS[nome_aba])

    registros = aba.get_all_records()
    if not registros:
        return pd.DataFrame(columns=SHEETS_ABAS[nome_aba])

    return pd.DataFrame(registros)


def adicionar_linha_google_sheets(nome_aba, registro):
    aba = obter_aba(nome_aba)
    if aba is None:
        return False

    cabecalho = SHEETS_ABAS[nome_aba]
    linha = [registro.get(campo, "") for campo in cabecalho]
    aba.append_row(linha)
    return True


def salvar_rotina_google_sheets(rotina):
    aba = obter_aba("rotina")
    if aba is None:
        return False

    aba.clear()
    aba.append_row(SHEETS_ABAS["rotina"])
    for chave, valor in rotina.items():
        aba.append_row([chave, valor])
    return True


def conectar_banco():
    return sqlite3.connect(DB_PATH)


def criar_tabelas():
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS questoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                objetivo TEXT NOT NULL,
                materia TEXT NOT NULL,
                assunto TEXT,
                questoes INTEGER NOT NULL,
                acertos INTEGER NOT NULL,
                erros INTEGER NOT NULL,
                aproveitamento REAL NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS erros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                objetivo TEXT NOT NULL,
                materia TEXT NOT NULL,
                assunto TEXT NOT NULL,
                motivo TEXT NOT NULL,
                observacao TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rotina (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metas_semanais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semana_inicio TEXT NOT NULL,
                semana_fim TEXT NOT NULL,
                meta_questoes INTEGER NOT NULL,
                meta_redacoes INTEGER NOT NULL,
                meta_revisoes INTEGER NOT NULL,
                meta_simulados INTEGER NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulados (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                tipo TEXT NOT NULL,
                questoes INTEGER NOT NULL,
                acertos INTEGER NOT NULL,
                erros INTEGER NOT NULL,
                tempo_minutos INTEGER NOT NULL,
                aproveitamento REAL NOT NULL,
                tempo_por_questao REAL NOT NULL,
                dificuldade TEXT,
                observacao TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS redacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                objetivo TEXT NOT NULL,
                tema TEXT NOT NULL,
                tipo_texto TEXT,
                nota_total REAL NOT NULL,
                c1 REAL DEFAULT 0,
                c2 REAL DEFAULT 0,
                c3 REAL DEFAULT 0,
                c4 REAL DEFAULT 0,
                c5 REAL DEFAULT 0,
                gramatica REAL DEFAULT 0,
                conteudo REAL DEFAULT 0,
                estrutura REAL DEFAULT 0,
                argumentacao REAL DEFAULT 0,
                tempo_minutos INTEGER DEFAULT 0,
                pontos_fortes TEXT,
                pontos_melhorar TEXT,
                observacao TEXT
            )
        """)

        conn.commit()


def salvar_questao_db(registro):
    if usando_google_sheets():
        adicionar_linha_google_sheets("questoes", registro)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO questoes
            (data, objetivo, materia, assunto, questoes, acertos, erros, aproveitamento)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            registro["Data"],
            registro["Objetivo"],
            registro["Matéria"],
            registro["Assunto"],
            registro["Questões"],
            registro["Acertos"],
            registro["Erros"],
            registro["Aproveitamento"]
        ))
        conn.commit()


def salvar_erro_db(registro):
    if usando_google_sheets():
        adicionar_linha_google_sheets("erros", registro)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO erros
            (data, objetivo, materia, assunto, motivo, observacao)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            registro["Data"],
            registro["Objetivo"],
            registro["Matéria"],
            registro["Assunto"],
            registro["Motivo"],
            registro["Observação"]
        ))
        conn.commit()


def salvar_rotina_db(rotina):
    if usando_google_sheets():
        salvar_rotina_google_sheets(rotina)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        for chave, valor in rotina.items():
            cursor.execute("""
                INSERT INTO rotina (chave, valor)
                VALUES (?, ?)
                ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor
            """, (chave, valor))
        conn.commit()


def carregar_questoes_db():
    if usando_google_sheets():
        df = carregar_google_sheets("questoes")
        if df.empty:
            return []
        return [
            {
                "Data": str(row.get("Data", "")),
                "Objetivo": row.get("Objetivo", ""),
                "Matéria": row.get("Matéria", ""),
                "Assunto": row.get("Assunto", ""),
                "Questões": int(float(row.get("Questões", 0) or 0)),
                "Acertos": int(float(row.get("Acertos", 0) or 0)),
                "Erros": int(float(row.get("Erros", 0) or 0)),
                "Aproveitamento": float(row.get("Aproveitamento", 0) or 0)
            }
            for _, row in df.iterrows()
        ]

    with conectar_banco() as conn:
        df = pd.read_sql_query("SELECT * FROM questoes ORDER BY id DESC", conn)

    if df.empty:
        return []

    return [
        {
            "Data": row["data"],
            "Objetivo": row["objetivo"],
            "Matéria": row["materia"],
            "Assunto": row["assunto"],
            "Questões": int(row["questoes"]),
            "Acertos": int(row["acertos"]),
            "Erros": int(row["erros"]),
            "Aproveitamento": float(row["aproveitamento"])
        }
        for _, row in df.iterrows()
    ]


def carregar_erros_db():
    if usando_google_sheets():
        df = carregar_google_sheets("erros")
        if df.empty:
            return []
        return [
            {
                "Data": str(row.get("Data", "")),
                "Objetivo": row.get("Objetivo", ""),
                "Matéria": row.get("Matéria", ""),
                "Assunto": row.get("Assunto", ""),
                "Motivo": row.get("Motivo", ""),
                "Observação": row.get("Observação", "")
            }
            for _, row in df.iterrows()
        ]

    with conectar_banco() as conn:
        df = pd.read_sql_query("SELECT * FROM erros ORDER BY id DESC", conn)

    if df.empty:
        return []

    return [
        {
            "Data": row["data"],
            "Objetivo": row["objetivo"],
            "Matéria": row["materia"],
            "Assunto": row["assunto"],
            "Motivo": row["motivo"],
            "Observação": row["observacao"]
        }
        for _, row in df.iterrows()
    ]


def carregar_rotina_db(rotina_padrao):
    if usando_google_sheets():
        df = carregar_google_sheets("rotina")
        if df.empty:
            return rotina_padrao
        rotina = rotina_padrao.copy()
        for _, row in df.iterrows():
            chave = row.get("chave", "")
            valor = row.get("valor", "")
            if chave:
                rotina[chave] = valor
        return rotina

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT chave, valor FROM rotina")
        linhas = cursor.fetchall()

    if not linhas:
        return rotina_padrao

    rotina = rotina_padrao.copy()
    for chave, valor in linhas:
        rotina[chave] = valor

    return rotina


def inicio_fim_semana(data_base=None):
    if data_base is None:
        data_base = date.today()
    inicio = data_base - timedelta(days=data_base.weekday())
    fim = inicio + timedelta(days=6)
    return inicio, fim


def salvar_meta_semanal_db(meta):
    if usando_google_sheets():
        adicionar_linha_google_sheets("metas_semanais", meta)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO metas_semanais
            (semana_inicio, semana_fim, meta_questoes, meta_redacoes, meta_revisoes, meta_simulados)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            meta["Semana início"],
            meta["Semana fim"],
            meta["Meta questões"],
            meta["Meta redações"],
            meta["Meta revisões"],
            meta["Meta simulados"]
        ))
        conn.commit()


def carregar_meta_atual_db():
    inicio, fim = inicio_fim_semana()

    meta_padrao = {
        "Semana início": str(inicio),
        "Semana fim": str(fim),
        "Meta questões": 300,
        "Meta redações": 1,
        "Meta revisões": 6,
        "Meta simulados": 1
    }

    if usando_google_sheets():
        df = carregar_google_sheets("metas_semanais")
        if df.empty:
            return meta_padrao

        df_semana = df[(df["Semana início"].astype(str) == str(inicio)) & (df["Semana fim"].astype(str) == str(fim))]
        if df_semana.empty:
            return meta_padrao

        row = df_semana.iloc[-1]
        return {
            "Semana início": str(row.get("Semana início", str(inicio))),
            "Semana fim": str(row.get("Semana fim", str(fim))),
            "Meta questões": int(float(row.get("Meta questões", 300) or 300)),
            "Meta redações": int(float(row.get("Meta redações", 1) or 1)),
            "Meta revisões": int(float(row.get("Meta revisões", 6) or 6)),
            "Meta simulados": int(float(row.get("Meta simulados", 1) or 1))
        }

    with conectar_banco() as conn:
        df = pd.read_sql_query(
            """
            SELECT * FROM metas_semanais
            WHERE semana_inicio = ? AND semana_fim = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            conn,
            params=(str(inicio), str(fim))
        )

    if df.empty:
        return meta_padrao

    row = df.iloc[0]
    return {
        "Semana início": row["semana_inicio"],
        "Semana fim": row["semana_fim"],
        "Meta questões": int(row["meta_questoes"]),
        "Meta redações": int(row["meta_redacoes"]),
        "Meta revisões": int(row["meta_revisoes"]),
        "Meta simulados": int(row["meta_simulados"])
    }


def salvar_simulado_db(registro):
    if usando_google_sheets():
        adicionar_linha_google_sheets("simulados", registro)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO simulados
            (data, tipo, questoes, acertos, erros, tempo_minutos, aproveitamento, tempo_por_questao, dificuldade, observacao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            registro["Data"],
            registro["Tipo"],
            registro["Questões"],
            registro["Acertos"],
            registro["Erros"],
            registro["Tempo minutos"],
            registro["Aproveitamento"],
            registro["Tempo por questão"],
            registro["Dificuldade"],
            registro["Observação"]
        ))
        conn.commit()


def carregar_simulados_db():
    if usando_google_sheets():
        df = carregar_google_sheets("simulados")
        if df.empty:
            return []
        return [
            {
                "Data": str(row.get("Data", "")),
                "Tipo": row.get("Tipo", ""),
                "Questões": int(float(row.get("Questões", 0) or 0)),
                "Acertos": int(float(row.get("Acertos", 0) or 0)),
                "Erros": int(float(row.get("Erros", 0) or 0)),
                "Tempo minutos": int(float(row.get("Tempo minutos", 0) or 0)),
                "Aproveitamento": float(row.get("Aproveitamento", 0) or 0),
                "Tempo por questão": float(row.get("Tempo por questão", 0) or 0),
                "Dificuldade": row.get("Dificuldade", ""),
                "Observação": row.get("Observação", "")
            }
            for _, row in df.iterrows()
        ]

    with conectar_banco() as conn:
        df = pd.read_sql_query("SELECT * FROM simulados ORDER BY id DESC", conn)

    if df.empty:
        return []

    return [
        {
            "Data": row["data"],
            "Tipo": row["tipo"],
            "Questões": int(row["questoes"]),
            "Acertos": int(row["acertos"]),
            "Erros": int(row["erros"]),
            "Tempo minutos": int(row["tempo_minutos"]),
            "Aproveitamento": float(row["aproveitamento"]),
            "Tempo por questão": float(row["tempo_por_questao"]),
            "Dificuldade": row["dificuldade"],
            "Observação": row["observacao"]
        }
        for _, row in df.iterrows()
    ]


def salvar_redacao_db(registro):
    if usando_google_sheets():
        adicionar_linha_google_sheets("redacoes", registro)
        return

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO redacoes
            (data, objetivo, tema, tipo_texto, nota_total, c1, c2, c3, c4, c5,
             gramatica, conteudo, estrutura, argumentacao, tempo_minutos,
             pontos_fortes, pontos_melhorar, observacao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            registro["Data"], registro["Objetivo"], registro["Tema"], registro["Tipo de texto"],
            registro["Nota total"], registro["Competência 1"], registro["Competência 2"],
            registro["Competência 3"], registro["Competência 4"], registro["Competência 5"],
            registro["Gramática"], registro["Conteúdo"], registro["Estrutura"], registro["Argumentação"],
            registro["Tempo minutos"], registro["Pontos fortes"], registro["Pontos a melhorar"], registro["Observação"]
        ))
        conn.commit()


def carregar_redacoes_db():
    if usando_google_sheets():
        df = carregar_google_sheets("redacoes")
        if df.empty:
            return []
        return [
            {
                "Data": str(row.get("Data", "")),
                "Objetivo": row.get("Objetivo", ""),
                "Tema": row.get("Tema", ""),
                "Tipo de texto": row.get("Tipo de texto", ""),
                "Nota total": float(row.get("Nota total", 0) or 0),
                "Competência 1": float(row.get("Competência 1", 0) or 0),
                "Competência 2": float(row.get("Competência 2", 0) or 0),
                "Competência 3": float(row.get("Competência 3", 0) or 0),
                "Competência 4": float(row.get("Competência 4", 0) or 0),
                "Competência 5": float(row.get("Competência 5", 0) or 0),
                "Gramática": float(row.get("Gramática", 0) or 0),
                "Conteúdo": float(row.get("Conteúdo", 0) or 0),
                "Estrutura": float(row.get("Estrutura", 0) or 0),
                "Argumentação": float(row.get("Argumentação", 0) or 0),
                "Tempo minutos": int(float(row.get("Tempo minutos", 0) or 0)),
                "Pontos fortes": row.get("Pontos fortes", ""),
                "Pontos a melhorar": row.get("Pontos a melhorar", ""),
                "Observação": row.get("Observação", "")
            }
            for _, row in df.iterrows()
        ]

    with conectar_banco() as conn:
        df = pd.read_sql_query("SELECT * FROM redacoes ORDER BY id DESC", conn)

    if df.empty:
        return []

    return [
        {
            "Data": row["data"],
            "Objetivo": row["objetivo"],
            "Tema": row["tema"],
            "Tipo de texto": row["tipo_texto"],
            "Nota total": float(row["nota_total"]),
            "Competência 1": float(row["c1"]),
            "Competência 2": float(row["c2"]),
            "Competência 3": float(row["c3"]),
            "Competência 4": float(row["c4"]),
            "Competência 5": float(row["c5"]),
            "Gramática": float(row["gramatica"]),
            "Conteúdo": float(row["conteudo"]),
            "Estrutura": float(row["estrutura"]),
            "Argumentação": float(row["argumentacao"]),
            "Tempo minutos": int(row["tempo_minutos"]),
            "Pontos fortes": row["pontos_fortes"],
            "Pontos a melhorar": row["pontos_melhorar"],
            "Observação": row["observacao"]
        }
        for _, row in df.iterrows()
    ]


criar_tabelas()

ROTINA_PADRAO = {
    "trabalho_manha_inicio": "05:40",
    "trabalho_manha_fim": "11:00",
    "trabalho_tarde_inicio": "14:00",
    "trabalho_tarde_fim": "17:00",
    "estudo_noite_inicio": "18:30",
    "estudo_noite_fim": "22:30"
}

TJCE_DATA_PROVA = date(2026, 8, 9)
TJCE_DATA_INSCRICAO_FIM = date(2026, 6, 22)
TJCE_DATA_PAGAMENTO_FIM = date(2026, 6, 23)
TJCE_BANCA = "FCC"
TJCE_CARGO_FOCO = "Técnico Judiciário - Área Judiciária"

EDITAL_TJCE_TOPICOS = [
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Língua Portuguesa TJCE", "Tópico": "Interpretação de textos", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Língua Portuguesa TJCE", "Tópico": "Tipologia textual, coesão e coerência", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Língua Portuguesa TJCE", "Tópico": "Ortografia, acentuação e pontuação", "Prioridade": "Média"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Língua Portuguesa TJCE", "Tópico": "Concordância, regência e crase", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Tópico": "Porcentagem, proporção e regra de três", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Tópico": "Sequências, estruturas lógicas e dedução", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Tópico": "Estatística, gráficos e tabelas", "Prioridade": "Média"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Direitos das Pessoas com Deficiência TJCE", "Tópico": "Lei Brasileira de Inclusão - Lei 13.146/2015", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Direitos das Pessoas com Deficiência TJCE", "Tópico": "Acessibilidade e prioridade de atendimento", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Legislação TJCE", "Tópico": "Estatuto dos Funcionários Públicos Civis do Ceará", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Gerais", "Matéria": "Legislação TJCE", "Tópico": "Lei de Organização Judiciária do Ceará", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Constitucional TJCE", "Tópico": "Direitos e garantias fundamentais", "Prioridade": "Muito alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Constitucional TJCE", "Tópico": "Organização dos Poderes e Poder Judiciário", "Prioridade": "Muito alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Constitucional TJCE", "Tópico": "Administração Pública na Constituição", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Atos administrativos", "Prioridade": "Muito alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Licitações e contratos - Lei 14.133/2021", "Prioridade": "Muito alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Improbidade administrativa", "Prioridade": "Alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Controle da Administração Pública", "Prioridade": "Alta"},
    {"Bloco": "Discursiva", "Matéria": "Redação FCC TJCE", "Tópico": "Texto dissertativo-argumentativo", "Prioridade": "Muito alta"},
]

# =========================
# CONFIGURAÇÃO INICIAL
# =========================

if "questoes" not in st.session_state:
    st.session_state.questoes = carregar_questoes_db()

if "erros" not in st.session_state:
    st.session_state.erros = carregar_erros_db()

if "rotina" not in st.session_state:
    st.session_state.rotina = carregar_rotina_db(ROTINA_PADRAO)

if "meta_semanal" not in st.session_state:
    st.session_state.meta_semanal = carregar_meta_atual_db()

if "simulados" not in st.session_state:
    st.session_state.simulados = carregar_simulados_db()

if "redacoes" not in st.session_state:
    st.session_state.redacoes = carregar_redacoes_db()

# Modo atual do PlanoQuest: foco total no concurso TJCE 2026.
DIAS_CONCURSO = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"]
DIAS_ENEM = []

MATERIAS_ENEM = [
    "Matemática ENEM",
    "Português / Linguagens ENEM",
    "Redação ENEM",
    "Natureza ENEM",
    "Humanas ENEM",
    "Inglês ENEM"
]

MATERIAS_CONCURSO = [
    "Língua Portuguesa TJCE",
    "Raciocínio Lógico-Matemático TJCE",
    "Direitos das Pessoas com Deficiência TJCE",
    "Legislação TJCE",
    "Direito Constitucional TJCE",
    "Direito Administrativo TJCE",
    "Redação FCC TJCE"
]

MOTIVOS_ERRO = [
    "Não sabia o conteúdo",
    "Falta de atenção",
    "Erro de interpretação",
    "Esqueci fórmula ou regra",
    "Chutei",
    "Outro"
]

# =========================
# BANCO DE ESTUDOS INICIAL
# =========================
# Baseado em áreas recorrentes do ENEM e em conteúdos comuns de concursos.
# Você pode editar, adicionar ou remover assuntos conforme seu edital.

BANCO_ESTUDOS = [
    # ENEM - MATEMÁTICA
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Porcentagem", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Questões de cálculo rápido e problemas contextualizados", "Meta": 20},
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Razão e proporção", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Regra de três, escalas e comparações", "Meta": 20},
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Funções", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Gráficos, função afim, função quadrática e interpretação", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Geometria plana", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Área, perímetro, semelhança e triângulos", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Estatística", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Média, mediana, moda, gráficos e tabelas", "Meta": 20},
    {"Objetivo": "ENEM", "Matéria": "Matemática ENEM", "Assunto": "Probabilidade", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Eventos simples, combinatória básica e interpretação", "Meta": 12},

    # ENEM - LINGUAGENS
    {"Objetivo": "ENEM", "Matéria": "Português / Linguagens ENEM", "Assunto": "Interpretação de texto", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Questões com textos longos, charges, poemas e anúncios", "Meta": 20},
    {"Objetivo": "ENEM", "Matéria": "Português / Linguagens ENEM", "Assunto": "Funções da linguagem", "Prioridade": "Média", "Nível": "Básico", "Treino": "Identificar intenção comunicativa e contexto", "Meta": 12},
    {"Objetivo": "ENEM", "Matéria": "Português / Linguagens ENEM", "Assunto": "Gêneros textuais", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Notícia, artigo, crônica, propaganda e texto digital", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Português / Linguagens ENEM", "Assunto": "Literatura e movimentos literários", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Contexto histórico, estilo e interpretação de trechos", "Meta": 10},

    # ENEM - REDAÇÃO
    {"Objetivo": "ENEM", "Matéria": "Redação ENEM", "Assunto": "Estrutura dissertativo-argumentativa", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Introdução, desenvolvimento, conclusão e tese", "Meta": 1},
    {"Objetivo": "ENEM", "Matéria": "Redação ENEM", "Assunto": "Repertório sociocultural", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Criar banco de citações, dados, exemplos e referências", "Meta": 3},
    {"Objetivo": "ENEM", "Matéria": "Redação ENEM", "Assunto": "Proposta de intervenção", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Agente, ação, meio, efeito e detalhamento", "Meta": 1},

    # ENEM - NATUREZA
    {"Objetivo": "ENEM", "Matéria": "Natureza ENEM", "Assunto": "Ecologia", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Cadeias alimentares, ciclos biogeoquímicos e impactos ambientais", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Natureza ENEM", "Assunto": "Energia e eletricidade", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Consumo de energia, potência, circuitos e fenômenos do cotidiano", "Meta": 12},
    {"Objetivo": "ENEM", "Matéria": "Natureza ENEM", "Assunto": "Química ambiental", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Poluição, tratamento de água, combustíveis e reações", "Meta": 12},

    # ENEM - HUMANAS
    {"Objetivo": "ENEM", "Matéria": "Humanas ENEM", "Assunto": "Brasil Colônia e Império", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Questões contextualizadas com documentos e imagens", "Meta": 12},
    {"Objetivo": "ENEM", "Matéria": "Humanas ENEM", "Assunto": "Era Vargas e Ditadura Militar", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Política, sociedade, cultura e cidadania", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Humanas ENEM", "Assunto": "Globalização e geopolítica", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Mapas, gráficos, conflitos e economia mundial", "Meta": 15},
    {"Objetivo": "ENEM", "Matéria": "Humanas ENEM", "Assunto": "Filosofia e sociologia", "Prioridade": "Média", "Nível": "Básico", "Treino": "Cidadania, ética, trabalho, cultura e poder", "Meta": 12},

    # CONCURSO - PORTUGUÊS
    {"Objetivo": "Concurso", "Matéria": "Português Concurso", "Assunto": "Interpretação de texto", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Questões de compreensão, inferência e reescrita", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Português Concurso", "Assunto": "Ortografia e acentuação", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Regras e questões objetivas", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Português Concurso", "Assunto": "Concordância verbal e nominal", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Questões de frases e reescrita", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Português Concurso", "Assunto": "Regência e crase", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Questões de lacuna e análise sintática", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Português Concurso", "Assunto": "Pontuação", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Vírgula, período composto e sentido", "Meta": 12},

    # CONCURSO - MATEMÁTICA / RACIOCÍNIO LÓGICO
    {"Objetivo": "Concurso", "Matéria": "Matemática / Raciocínio Lógico Concurso", "Assunto": "Porcentagem", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Aumentos, descontos, juros simples e problemas", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Matemática / Raciocínio Lógico Concurso", "Assunto": "Regra de três", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Grandezas direta e inversamente proporcionais", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Matemática / Raciocínio Lógico Concurso", "Assunto": "Sequências lógicas", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Padrões numéricos, letras e figuras", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Matemática / Raciocínio Lógico Concurso", "Assunto": "Proposições lógicas", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Negação, conectivos, equivalências e tabelas-verdade", "Meta": 12},

    # CONCURSO - INFORMÁTICA
    {"Objetivo": "Concurso", "Matéria": "Informática Concurso", "Assunto": "Windows e arquivos", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Atalhos, pastas, extensões e operações comuns", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Informática Concurso", "Assunto": "Pacote Office / LibreOffice", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Word, Excel, fórmulas, menus e atalhos", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Informática Concurso", "Assunto": "Internet e segurança da informação", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Navegadores, e-mail, vírus, backup, phishing e autenticação", "Meta": 15},

    # CONCURSO - CONHECIMENTOS GERAIS / DIREITO
    {"Objetivo": "Concurso", "Matéria": "Conhecimentos Gerais Concurso", "Assunto": "Atualidades", "Prioridade": "Média", "Nível": "Básico", "Treino": "Ler resumo semanal e responder questões", "Meta": 10},
    {"Objetivo": "Concurso", "Matéria": "Direito / Legislação Concurso", "Assunto": "Constituição Federal: princípios fundamentais", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Artigos iniciais, direitos e deveres", "Meta": 12},
    {"Objetivo": "Concurso", "Matéria": "Direito / Legislação Concurso", "Assunto": "Administração pública", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Princípios, atos administrativos e organização", "Meta": 12},
]

FONTES_ESTUDO = [
    {"Fonte": "INEP - Matriz de Referência do ENEM", "Uso": "Base para competências e habilidades do ENEM", "Link": "https://download.inep.gov.br/download/enem/matriz_referencia.pdf"},
    {"Fonte": "INEP - Provas e Gabaritos do ENEM", "Uso": "Treino com provas oficiais anteriores", "Link": "https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos"},
    {"Fonte": "Gov.br - Concurso Público Nacional Unificado", "Uso": "Consulta de editais e orientações oficiais de concurso", "Link": "https://www.gov.br/gestao/pt-br/concursonacional"},
]

# Complemento específico do TJCE 2026 - Técnico Judiciário Área Judiciária.
# Baseado no Edital nº 01/2026 do TJCE, banca FCC.
BANCO_ESTUDOS.extend([
    {"Objetivo": "Concurso", "Matéria": "Língua Portuguesa TJCE", "Assunto": "Interpretação de textos", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Resolver questões FCC de compreensão, inferência, reescrita e sentido do texto", "Meta": 25},
    {"Objetivo": "Concurso", "Matéria": "Língua Portuguesa TJCE", "Assunto": "Crase, regência e concordância", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Questões FCC de frases corretas/incorretas e transformação de estruturas", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Língua Portuguesa TJCE", "Assunto": "Pontuação e conectivos", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Questões de vírgula, oração subordinada, coordenação e coesão textual", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Assunto": "Proporcionalidade, regra de três e porcentagem", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Questões de cálculo rápido, acréscimos, descontos e proporção", "Meta": 25},
    {"Objetivo": "Concurso", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Assunto": "Estruturas lógicas e raciocínio sequencial", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Sequências, relações arbitrárias e dedução de informações", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Raciocínio Lógico-Matemático TJCE", "Assunto": "Estatística e gráficos", "Prioridade": "Média", "Nível": "Intermediário", "Treino": "Média, moda, mediana, dispersão, gráficos e tabelas", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Direitos das Pessoas com Deficiência TJCE", "Assunto": "Lei Brasileira de Inclusão - Lei 13.146/2015", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Leitura da lei seca + questões sobre direitos, garantias e acessibilidade", "Meta": 15},
    {"Objetivo": "Concurso", "Matéria": "Direitos das Pessoas com Deficiência TJCE", "Assunto": "Acessibilidade e prioridade de atendimento", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Lei 10.098/2000, Decreto 5.296/2004, Lei 10.048/2000 e questões objetivas", "Meta": 12},
    {"Objetivo": "Concurso", "Matéria": "Legislação TJCE", "Assunto": "Estatuto dos Funcionários Públicos Civis do Estado do Ceará - Lei 9.826/1974", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Lei seca + questões sobre provimento, direitos, deveres e regime disciplinar", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Legislação TJCE", "Assunto": "Lei de Organização Judiciária do Estado do Ceará - Lei 16.397/2017", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Organização do Judiciário cearense, competências e estrutura", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Direito Constitucional TJCE", "Assunto": "Direitos e garantias fundamentais", "Prioridade": "Alta", "Nível": "Básico", "Treino": "CF/88 art. 5º e questões FCC", "Meta": 25},
    {"Objetivo": "Concurso", "Matéria": "Direito Constitucional TJCE", "Assunto": "Organização dos Poderes e Poder Judiciário", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "CF/88, Poder Judiciário, CNJ, tribunais e funções essenciais à justiça", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Direito Administrativo TJCE", "Assunto": "Atos administrativos", "Prioridade": "Alta", "Nível": "Básico", "Treino": "Conceito, atributos, elementos, classificação, anulação e revogação", "Meta": 25},
    {"Objetivo": "Concurso", "Matéria": "Direito Administrativo TJCE", "Assunto": "Licitações e contratos - Lei 14.133/2021", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Princípios, fases, modalidades, dispensa, inexigibilidade e contratos", "Meta": 25},
    {"Objetivo": "Concurso", "Matéria": "Direito Administrativo TJCE", "Assunto": "Improbidade administrativa e controle da Administração", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Lei 8.429/1992 com Lei 14.230/2021 + controle interno/externo", "Meta": 20},
    {"Objetivo": "Concurso", "Matéria": "Redação FCC TJCE", "Assunto": "Texto dissertativo-argumentativo FCC", "Prioridade": "Alta", "Nível": "Intermediário", "Treino": "Produzir redação autoral, coesa, coerente e com defesa clara de ponto de vista", "Meta": 1},
])

# =========================
# FUNÇÕES
# =========================

def nome_dia_semana(data_atual):
    dias = {
        0: "segunda-feira",
        1: "terça-feira",
        2: "quarta-feira",
        3: "quinta-feira",
        4: "sexta-feira",
        5: "sábado",
        6: "domingo"
    }
    return dias[data_atual.weekday()]


def definir_foco_do_dia(data_atual):
    dia = nome_dia_semana(data_atual)

    if dia in DIAS_CONCURSO:
        return "Concurso"
    else:
        return "Revisão geral e simulado TJCE"


def calcular_desempenho_por_materia():
    if not st.session_state.questoes:
        return pd.DataFrame(columns=["Matéria", "Questões", "Acertos", "Erros", "Aproveitamento"])

    df = pd.DataFrame(st.session_state.questoes)
    resumo = df.groupby("Matéria").agg({
        "Questões": "sum",
        "Acertos": "sum",
        "Erros": "sum"
    }).reset_index()

    resumo["Aproveitamento"] = ((resumo["Acertos"] / resumo["Questões"]) * 100).round(1)
    return resumo.sort_values(by="Aproveitamento")


def materias_mais_fracas(foco):
    desempenho = calcular_desempenho_por_materia()

    if desempenho.empty:
        if foco == "ENEM":
            return ["Matemática ENEM", "Português / Linguagens ENEM", "Redação ENEM"]
        elif foco == "Concurso":
            return ["Português Concurso", "Matemática / Raciocínio Lógico Concurso", "Informática Concurso"]
        else:
            return ["Revisão de erros", "Simulado curto", "Planejamento semanal"]

    if foco == "ENEM":
        filtro = desempenho[desempenho["Matéria"].isin(MATERIAS_ENEM)]
    elif foco == "Concurso":
        filtro = desempenho[desempenho["Matéria"].isin(MATERIAS_CONCURSO)]
    else:
        return ["Revisão de erros", "Simulado curto", "Planejamento semanal"]

    if filtro.empty:
        return MATERIAS_ENEM[:3] if foco == "ENEM" else MATERIAS_CONCURSO[:3]

    return filtro.head(3)["Matéria"].tolist()


def prioridade_valor(prioridade):
    valores = {
        "Alta": 1,
        "Média": 2,
        "Baixa": 3
    }
    return valores.get(prioridade, 4)


def nivel_valor(nivel):
    valores = {
        "Básico": 1,
        "Intermediário": 2,
        "Avançado": 3
    }
    return valores.get(nivel, 4)


def calcular_assuntos_mais_errados():
    if not st.session_state.erros:
        return pd.DataFrame(columns=["Matéria", "Assunto", "Quantidade de erros"])

    df_erros = pd.DataFrame(st.session_state.erros)
    resumo = df_erros.groupby(["Matéria", "Assunto"]).size().reset_index(name="Quantidade de erros")
    return resumo.sort_values(by="Quantidade de erros", ascending=False)


def selecionar_assuntos_para_plano(foco, limite=3):
    """Seleciona assuntos do banco de estudos para o plano diário.

    A ordem de decisão é:
    1. Objetivo do dia: ENEM, Concurso ou revisão geral.
    2. Matérias com pior desempenho.
    3. Assuntos em que o usuário mais errou.
    4. Prioridade do banco de estudos.
    5. Nível mais básico primeiro.
    """

    df_banco = pd.DataFrame(BANCO_ESTUDOS)
    df_banco["PesoPrioridade"] = df_banco["Prioridade"].apply(prioridade_valor)
    df_banco["PesoNivel"] = df_banco["Nível"].apply(nivel_valor)
    df_banco["PesoErro"] = 0
    df_banco["PesoDesempenho"] = 3

    if foco in ["ENEM", "Concurso"]:
        df_banco = df_banco[df_banco["Objetivo"] == foco].copy()
    else:
        df_banco = df_banco.copy()

    materias_fracas = materias_mais_fracas(foco)
    for posicao, materia in enumerate(materias_fracas):
        df_banco.loc[df_banco["Matéria"] == materia, "PesoDesempenho"] = posicao

    assuntos_errados = calcular_assuntos_mais_errados()
    if not assuntos_errados.empty:
        for _, erro in assuntos_errados.iterrows():
            materia = erro["Matéria"]
            assunto = erro["Assunto"]
            quantidade = erro["Quantidade de erros"]
            condicao = (df_banco["Matéria"] == materia) & (df_banco["Assunto"].str.lower() == str(assunto).lower())
            df_banco.loc[condicao, "PesoErro"] = -quantidade

    if df_banco.empty:
        return []

    df_banco = df_banco.sort_values(
        by=["PesoErro", "PesoDesempenho", "PesoPrioridade", "PesoNivel", "Matéria", "Assunto"],
        ascending=[True, True, True, True, True, True]
    )

    return df_banco.head(limite).to_dict("records")


def gerar_plano_do_dia():
    hoje = date.today()
    dia = nome_dia_semana(hoje)
    foco = definir_foco_do_dia(hoje)
    assuntos = selecionar_assuntos_para_plano(foco, limite=3)

    inicio = st.session_state.rotina["estudo_noite_inicio"]

    if foco in ["ENEM", "Concurso"] and assuntos:
        primeiro = assuntos[0]
        segundo = assuntos[1] if len(assuntos) > 1 else assuntos[0]
        terceiro = assuntos[2] if len(assuntos) > 2 else assuntos[0]

        plano = [
            {
                "Horário": f"{inicio} - 19:10",
                "Atividade": primeiro["Matéria"],
                "Assunto": primeiro["Assunto"],
                "Meta": f"{primeiro['Meta']} questões/atividades",
                "Como treinar": primeiro["Treino"]
            },
            {
                "Horário": "19:10 - 19:30",
                "Atividade": "Correção ativa",
                "Assunto": primeiro["Assunto"],
                "Meta": "Anotar motivo dos erros",
                "Como treinar": "Corrija sem pressa e registre os erros principais"
            },
            {
                "Horário": "19:30 - 20:10",
                "Atividade": segundo["Matéria"],
                "Assunto": segundo["Assunto"],
                "Meta": f"{segundo['Meta']} questões/atividades",
                "Como treinar": segundo["Treino"]
            },
            {
                "Horário": "20:10 - 20:25",
                "Atividade": "Pausa",
                "Assunto": "Descanso",
                "Meta": "15 minutos",
                "Como treinar": "Evite estudar durante a pausa. Descanse de verdade."
            },
            {
                "Horário": "20:25 - 21:05",
                "Atividade": terceiro["Matéria"],
                "Assunto": terceiro["Assunto"],
                "Meta": f"{terceiro['Meta']} questões/atividades",
                "Como treinar": terceiro["Treino"]
            },
            {
                "Horário": "21:05 - 21:30",
                "Atividade": "Revisão dos erros",
                "Assunto": "Caderno de erros",
                "Meta": "Revisar erros pendentes",
                "Como treinar": "Revise os erros de 1, 3, 7, 15 e 30 dias"
            }
        ]
    elif foco in ["ENEM", "Concurso"]:
        plano = [
            {
                "Horário": f"{inicio} - 19:10",
                "Atividade": "Questões prioritárias",
                "Assunto": "Assunto do banco de estudos",
                "Meta": "15 questões",
                "Como treinar": "Escolha um assunto de prioridade alta no banco de estudos"
            }
        ]
    else:
        plano = [
            {
                "Horário": "18:30 - 19:20",
                "Atividade": "Simulado curto",
                "Assunto": "Questões mistas",
                "Meta": "30 questões misturadas",
                "Como treinar": "Misture ENEM e concurso para testar resistência"
            },
            {
                "Horário": "19:20 - 20:00",
                "Atividade": "Correção do simulado",
                "Assunto": "Erros do simulado",
                "Meta": "Anotar erros principais",
                "Como treinar": "Classifique cada erro pelo motivo"
            },
            {
                "Horário": "20:00 - 20:30",
                "Atividade": "Revisão semanal",
                "Assunto": "Pontos fracos",
                "Meta": "Revisar pontos fracos",
                "Como treinar": "Volte nos assuntos com menor aproveitamento"
            }
        ]

    return dia, foco, pd.DataFrame(plano)


def calcular_revisoes_pendentes():
    hoje = date.today()
    revisoes = []

    for erro in st.session_state.erros:
        data_erro = datetime.strptime(erro["Data"], "%Y-%m-%d").date()
        dias_passados = (hoje - data_erro).days

        if dias_passados in [1, 3, 7, 15, 30]:
            revisoes.append(erro)

    return revisoes


def calcular_progresso_semanal():
    inicio, fim = inicio_fim_semana()

    questoes_semana = 0
    redacoes_semana = 0
    revisoes_semana = 0
    simulados_semana = 0

    if st.session_state.questoes:
        df_questoes = pd.DataFrame(st.session_state.questoes)
        df_questoes["Data"] = pd.to_datetime(df_questoes["Data"]).dt.date
        df_questoes = df_questoes[(df_questoes["Data"] >= inicio) & (df_questoes["Data"] <= fim)]
        questoes_semana = int(df_questoes["Questões"].sum()) if not df_questoes.empty else 0

    if st.session_state.erros:
        revisoes_semana = len(calcular_revisoes_pendentes())

    if st.session_state.simulados:
        df_simulados = pd.DataFrame(st.session_state.simulados)
        df_simulados["Data"] = pd.to_datetime(df_simulados["Data"]).dt.date
        df_simulados = df_simulados[(df_simulados["Data"] >= inicio) & (df_simulados["Data"] <= fim)]
        simulados_semana = len(df_simulados)

    if st.session_state.redacoes:
        df_redacoes = pd.DataFrame(st.session_state.redacoes)
        df_redacoes["Data"] = pd.to_datetime(df_redacoes["Data"]).dt.date
        df_redacoes = df_redacoes[(df_redacoes["Data"] >= inicio) & (df_redacoes["Data"] <= fim)]
        redacoes_semana = len(df_redacoes)

    return {
        "questoes": questoes_semana,
        "redacoes": redacoes_semana,
        "revisoes": revisoes_semana,
        "simulados": simulados_semana
    }


def calcular_percentual_meta(valor, meta):
    if meta <= 0:
        return 0
    return min(round((valor / meta) * 100, 1), 100)


def gerar_estudo_agora():
    foco = "Concurso"
    sugestoes = selecionar_assuntos_para_plano(foco, limite=1)

    if sugestoes:
        assunto = sugestoes[0]
        return {
            "Matéria": assunto["Matéria"],
            "Assunto": assunto["Assunto"],
            "Meta": f"{assunto['Meta']} questões/atividades",
            "Tempo": "40 minutos",
            "Método": assunto["Treino"],
            "Correção": "15 minutos para corrigir e registrar erros"
        }

    return {
        "Matéria": "Direito Administrativo TJCE",
        "Assunto": "Atos administrativos",
        "Meta": "25 questões",
        "Tempo": "40 minutos",
        "Método": "Questões FCC + lei seca rápida",
        "Correção": "15 minutos para corrigir e registrar erros"
    }


def gerar_relatorio_semanal():
    inicio, fim = inicio_fim_semana()
    progresso = calcular_progresso_semanal()

    relatorio = {
        "Semana": f"{inicio.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}",
        "Questões": progresso["questoes"],
        "Redações": progresso["redacoes"],
        "Revisões pendentes": progresso["revisoes"],
        "Simulados": progresso["simulados"],
        "Aproveitamento médio": 0,
        "Melhor matéria": "Ainda sem dados",
        "Matéria de atenção": "Ainda sem dados",
        "Recomendação": "Registre questões para gerar uma recomendação mais precisa."
    }

    if st.session_state.questoes:
        df = pd.DataFrame(st.session_state.questoes)
        df["Data"] = pd.to_datetime(df["Data"]).dt.date
        df = df[(df["Data"] >= inicio) & (df["Data"] <= fim)]

        if not df.empty:
            total_questoes = df["Questões"].sum()
            total_acertos = df["Acertos"].sum()
            relatorio["Aproveitamento médio"] = round((total_acertos / total_questoes) * 100, 1) if total_questoes > 0 else 0

            por_materia = df.groupby("Matéria").agg({
                "Questões": "sum",
                "Acertos": "sum",
                "Erros": "sum"
            }).reset_index()
            por_materia["Aproveitamento"] = ((por_materia["Acertos"] / por_materia["Questões"]) * 100).round(1)
            por_materia = por_materia.sort_values(by="Aproveitamento")

            relatorio["Matéria de atenção"] = por_materia.iloc[0]["Matéria"]
            relatorio["Melhor matéria"] = por_materia.iloc[-1]["Matéria"]
            relatorio["Recomendação"] = f"Reforce {relatorio['Matéria de atenção']} com questões FCC e correção ativa."

    return relatorio


def exportar_backup_texto():
    partes = []
    partes.append("PLANOQUEST TJCE 2026 - BACKUP
")
    partes.append(f"Gerado em: {date.today().strftime('%d/%m/%Y')}
")

    partes.append("
=== QUESTÕES ===
")
    partes.append(pd.DataFrame(st.session_state.questoes).to_csv(index=False) if st.session_state.questoes else "Sem registros de questões.
")

    partes.append("
=== ERROS ===
")
    partes.append(pd.DataFrame(st.session_state.erros).to_csv(index=False) if st.session_state.erros else "Sem registros de erros.
")

    partes.append("
=== SIMULADOS ===
")
    partes.append(pd.DataFrame(st.session_state.simulados).to_csv(index=False) if st.session_state.simulados else "Sem simulados registrados.
")

    partes.append("
=== REDAÇÕES ===
")
    partes.append(pd.DataFrame(st.session_state.redacoes).to_csv(index=False) if st.session_state.redacoes else "Sem redações registradas.
")

    partes.append("
=== ROTINA ===
")
    partes.append(pd.DataFrame([st.session_state.rotina]).to_csv(index=False))

    return "".join(partes).encode("utf-8")


def verificar_integridade_app():
    """Verifica se as tabelas principais existem e se os dados carregaram sem erro."""
    tabelas_esperadas = ["questoes", "erros", "rotina", "metas_semanais", "simulados", "redacoes"]
    resultado = []

    with conectar_banco() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tabelas_existentes = {linha[0] for linha in cursor.fetchall()}

        for tabela in tabelas_esperadas:
            existe = tabela in tabelas_existentes
            quantidade = 0
            if existe:
                cursor.execute(f"SELECT COUNT(*) FROM {tabela}")
                quantidade = cursor.fetchone()[0]

            resultado.append({
                "Tabela": tabela,
                "Status": "OK" if existe else "Faltando",
                "Registros": quantidade
            })

    return pd.DataFrame(resultado)


def validar_estado_memoria():
    return pd.DataFrame([
        {"Item": "Questões carregadas", "Quantidade": len(st.session_state.questoes)},
        {"Item": "Erros carregados", "Quantidade": len(st.session_state.erros)},
        {"Item": "Simulados carregados", "Quantidade": len(st.session_state.simulados)},
        {"Item": "Redações carregadas", "Quantidade": len(st.session_state.redacoes)},
        {"Item": "Campos de rotina", "Quantidade": len(st.session_state.rotina)},
    ])


def dias_ate_prova_tjce():
    return max((TJCE_DATA_PROVA - date.today()).days, 0)


def fase_preparacao_tjce():
    dias = dias_ate_prova_tjce()
    if dias > 60:
        return "Base forte + muitas questões"
    elif dias > 30:
        return "Intensivo por questões FCC"
    elif dias > 15:
        return "Reta final + simulados"
    else:
        return "Revisão final e controle de erros"


def plano_ate_prova_tjce():
    dias = dias_ate_prova_tjce()
    semanas = max(round(dias / 7, 1), 0)
    return {
        "Dias restantes": dias,
        "Semanas restantes": semanas,
        "Fase": fase_preparacao_tjce(),
        "Meta semanal sugerida": "300 questões + 1 redação + 1 simulado + revisão de erros",
        "Meta diária sugerida": "40 a 50 questões nos dias úteis"
    }

# =========================
# INTERFACE
# =========================

st.title("📚 PlanoQuest TJCE 2026")
st.caption("Foco total: Tribunal de Justiça do Ceará - Técnico Judiciário Área Judiciária")

menu = st.sidebar.radio(
    "Menu",
    [
        "🏠 Início",
        "📅 Plano de hoje",
        "🚀 Estudar agora",
        "⚖️ TJCE 2026",
        "📌 Meu Edital",
        "🎯 Metas semanais",
        "📝 Modo simulado",
        "✍️ Redações",
        "✅ Registrar questões",
        "❌ Registrar erro",
        "🔁 Revisões pendentes",
        "🧠 Banco de estudos",
        "📊 Desempenho",
        "📜 Histórico",
        "📈 Relatório semanal",
        "💾 Backup",
        "☁️ Google Sheets",
        "🛠️ Diagnóstico",
        "⚙️ Configurar rotina"
    ]
)

# =========================
# INÍCIO
# =========================

if menu == "🏠 Início":
    dia, foco, plano = gerar_plano_do_dia()

    st.subheader(f"Hoje é {dia}")
    st.markdown(f"### Foco do dia: **{foco}**")

    col1, col2, col3 = st.columns(3)

    total_questoes = sum(item["Questões"] for item in st.session_state.questoes)
    total_acertos = sum(item["Acertos"] for item in st.session_state.questoes)
    total_erros = sum(item["Erros"] for item in st.session_state.questoes)

    aproveitamento = 0
    if total_questoes > 0:
        aproveitamento = round((total_acertos / total_questoes) * 100, 1)

    col1.metric("Questões feitas", total_questoes)
    col2.metric("Acertos", total_acertos)
    col3.metric("Aproveitamento", f"{aproveitamento}%")

    st.divider()
    st.subheader("Plano rápido de hoje")
    st.dataframe(plano, use_container_width=True)

    st.info("Dica do dia: resolva questões primeiro, depois corrija com calma. Seu erro é o mapa do que você precisa melhorar.")

# =========================
# PLANO DE HOJE
# =========================

elif menu == "📅 Plano de hoje":
    dia, foco, plano = gerar_plano_do_dia()

    st.subheader("📅 Plano de estudo de hoje")
    st.write(f"Dia: **{dia}**")
    st.write(f"Foco: **{foco}**")

    st.dataframe(plano, use_container_width=True)

    st.markdown("### Meta recomendada")
    if foco == "ENEM":
        st.success("Meta: 40 questões + 1 bloco de redação ou interpretação.")
    elif foco == "Concurso":
        st.success("Meta: 40 questões focadas em português, raciocínio lógico e informática.")
    else:
        st.success("Meta: simulado curto + revisão dos erros da semana.")

# =========================
# ESTUDAR AGORA
# =========================

elif menu == "🚀 Estudar agora":
    st.subheader("🚀 Estudar agora")
    st.write("Clique e siga o bloco sugerido. O PlanoQuest escolhe com base no foco TJCE, prioridade, desempenho e erros registrados.")

    estudo = gerar_estudo_agora()

    col1, col2 = st.columns(2)
    col1.metric("Tempo de estudo", estudo["Tempo"])
    col2.metric("Correção", estudo["Correção"])

    st.markdown(f"### Matéria: **{estudo['Matéria']}**")
    st.markdown(f"### Assunto: **{estudo['Assunto']}**")
    st.success(f"Meta: **{estudo['Meta']}**")
    st.info(f"Método: {estudo['Método']}")

    st.markdown("### Passo a passo")
    st.write("1. Resolva as questões sem olhar resposta.")
    st.write("2. Corrija uma por uma.")
    st.write("3. Registre seus erros na tela ❌ Registrar erro.")
    st.write("4. Registre o total na tela ✅ Registrar questões.")

    st.warning("Regra de ouro: não vale apenas fazer questão. O crescimento vem da correção dos erros.")

# =========================
# TJCE 2026
# =========================

elif menu == "⚖️ TJCE 2026":
    st.subheader("⚖️ Concurso TJCE 2026")
    st.write("Resumo estratégico baseado no Edital nº 01/2026 do Tribunal de Justiça do Estado do Ceará.")

    plano_tjce = plano_ate_prova_tjce()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Cargo foco", "Técnico Judiciário")
    col2.metric("Prova", TJCE_DATA_PROVA.strftime("%d/%m/%Y"))
    col3.metric("Dias restantes", plano_tjce["Dias restantes"])
    col4.metric("Banca", TJCE_BANCA)

    st.markdown("### Fase atual da preparação")
    st.success(f"Fase: **{plano_tjce['Fase']}**")
    st.write(f"Semanas restantes: **{plano_tjce['Semanas restantes']}**")
    st.write(f"Meta semanal sugerida: **{plano_tjce['Meta semanal sugerida']}**")
    st.write(f"Meta diária sugerida: **{plano_tjce['Meta diária sugerida']}**")

    st.markdown("### Datas importantes")
    datas = pd.DataFrame([
        {"Evento": "Fim das inscrições", "Data": TJCE_DATA_INSCRICAO_FIM.strftime("%d/%m/%Y")},
        {"Evento": "Último dia para pagamento", "Data": TJCE_DATA_PAGAMENTO_FIM.strftime("%d/%m/%Y")},
        {"Evento": "Prova objetiva + redação", "Data": TJCE_DATA_PROVA.strftime("%d/%m/%Y")},
    ])
    st.dataframe(datas, use_container_width=True)

    st.markdown("### Estrutura da prova")
    estrutura = pd.DataFrame([
        {"Parte": "Conhecimentos Gerais", "Questões": 20, "Peso": 1, "Estratégia": "Não negligenciar, mas estudar com objetividade"},
        {"Parte": "Conhecimentos Específicos", "Questões": 40, "Peso": 3, "Estratégia": "Prioridade máxima"},
        {"Parte": "Redação", "Questões": 1, "Peso": 1, "Estratégia": "Treinar toda semana"},
    ])
    st.dataframe(estrutura, use_container_width=True)

    st.warning("Prioridade máxima: Conhecimentos Específicos, porque têm peso 3. A redação também é decisiva e precisa ser treinada semanalmente.")

    st.markdown("### Prioridade de matérias")
    materias_tjce = pd.DataFrame([
        {"Ordem": 1, "Bloco": "Específicos", "Matéria": "Direito Administrativo", "Prioridade": "Máxima", "Método": "Lei + questões FCC"},
        {"Ordem": 2, "Bloco": "Específicos", "Matéria": "Direito Constitucional", "Prioridade": "Máxima", "Método": "CF/88 + questões FCC"},
        {"Ordem": 3, "Bloco": "Gerais", "Matéria": "Língua Portuguesa", "Prioridade": "Muito alta", "Método": "Interpretação + gramática FCC"},
        {"Ordem": 4, "Bloco": "Gerais", "Matéria": "Legislação TJCE", "Prioridade": "Muito alta", "Método": "Lei seca + revisão"},
        {"Ordem": 5, "Bloco": "Gerais", "Matéria": "Raciocínio Lógico", "Prioridade": "Alta", "Método": "Cálculo + lógica por questões"},
        {"Ordem": 6, "Bloco": "Gerais", "Matéria": "PCD", "Prioridade": "Média/Alta", "Método": "Lei seca + questões"},
        {"Ordem": 7, "Bloco": "Discursiva", "Matéria": "Redação FCC", "Prioridade": "Muito alta", "Método": "1 texto por semana"},
    ])
    st.dataframe(materias_tjce, use_container_width=True)

    st.markdown("### Estratégia de estudo recomendada")
    st.success("70% do tempo em questões, 20% em correção/caderno de erros e 10% em teoria rápida ou lei seca.")

    st.markdown("### Ciclo semanal sugerido")
    ciclo = pd.DataFrame([
        {"Dia": "Segunda", "Foco": "Português + Direito Constitucional", "Meta": "40 a 50 questões"},
        {"Dia": "Terça", "Foco": "Direito Administrativo + Raciocínio Lógico", "Meta": "40 a 50 questões"},
        {"Dia": "Quarta", "Foco": "Legislação TJCE + Português", "Meta": "40 questões + lei seca"},
        {"Dia": "Quinta", "Foco": "Direito Constitucional + PCD", "Meta": "40 questões"},
        {"Dia": "Sexta", "Foco": "Direito Administrativo + Redação", "Meta": "30 questões + 1 redação"},
        {"Dia": "Sábado", "Foco": "Simulado FCC", "Meta": "60 questões + redação alternada"},
        {"Dia": "Domingo", "Foco": "Correção e revisão", "Meta": "Revisar erros e lei seca"},
    ])
    st.dataframe(ciclo, use_container_width=True)

    st.markdown("### Checklist imediato")
    st.checkbox("Li o edital do TJCE 2026")
    st.checkbox("Fiz ou vou fazer a inscrição até 22/06/2026")
    st.checkbox("Separei material de questões FCC")
    st.checkbox("Configurei minhas metas semanais no PlanoQuest")
    st.checkbox("Vou registrar erros todos os dias")

# =========================
# MEU EDITAL
# =========================

elif menu == "📌 Meu Edital":
    st.subheader("📌 Meu Edital TJCE")
    st.write("Use esta tela como mapa do edital. Marque mentalmente o que já estudou e acompanhe o que ainda precisa atacar.")

    df_edital = pd.DataFrame(EDITAL_TJCE_TOPICOS)

    col1, col2 = st.columns(2)
    materia_filtro = col1.selectbox("Filtrar por matéria", ["Todas"] + sorted(df_edital["Matéria"].unique().tolist()))
    prioridade_filtro = col2.selectbox("Filtrar por prioridade", ["Todas", "Muito alta", "Alta", "Média"])

    df_filtrado = df_edital.copy()
    if materia_filtro != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Matéria"] == materia_filtro]
    if prioridade_filtro != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Prioridade"] == prioridade_filtro]

    st.dataframe(df_filtrado, use_container_width=True)

    st.markdown("### Checklist manual de tópicos")
    st.caption("Nesta primeira versão, o checklist é visual. Na próxima etapa podemos salvar cada tópico marcado no SQLite.")

    for _, item in df_filtrado.iterrows():
        st.checkbox(f"{item['Matéria']} — {item['Tópico']} ({item['Prioridade']})")

    st.divider()
    st.markdown("### Distribuição do edital")
    distribuicao = df_edital.groupby(["Bloco", "Matéria"]).size().reset_index(name="Quantidade de tópicos")
    st.dataframe(distribuicao, use_container_width=True)

# =========================
# METAS SEMANAIS
# =========================

elif menu == "🎯 Metas semanais":
    st.subheader("🎯 Metas semanais")

    inicio, fim = inicio_fim_semana()
    st.write(f"Semana atual: **{inicio.strftime('%d/%m/%Y')} até {fim.strftime('%d/%m/%Y')}**")

    meta_atual = st.session_state.meta_semanal
    progresso = calcular_progresso_semanal()

    st.markdown("### Progresso da semana")

    col1, col2, col3, col4 = st.columns(4)

    p_questoes = calcular_percentual_meta(progresso["questoes"], meta_atual["Meta questões"])
    p_redacoes = calcular_percentual_meta(progresso["redacoes"], meta_atual["Meta redações"])
    p_revisoes = calcular_percentual_meta(progresso["revisoes"], meta_atual["Meta revisões"])
    p_simulados = calcular_percentual_meta(progresso["simulados"], meta_atual["Meta simulados"])

    col1.metric("Questões", f"{progresso['questoes']}/{meta_atual['Meta questões']}", f"{p_questoes}%")
    col2.metric("Redações", f"{progresso['redacoes']}/{meta_atual['Meta redações']}", f"{p_redacoes}%")
    col3.metric("Revisões", f"{progresso['revisoes']}/{meta_atual['Meta revisões']}", f"{p_revisoes}%")
    col4.metric("Simulados", f"{progresso['simulados']}/{meta_atual['Meta simulados']}", f"{p_simulados}%")

    st.progress(int(p_questoes))
    st.caption("Barra principal: progresso de questões da semana.")

    st.divider()
    st.markdown("### Configurar metas")

    meta_questoes = st.number_input("Meta de questões na semana", min_value=0, step=10, value=meta_atual["Meta questões"])
    meta_redacoes = st.number_input("Meta de redações na semana", min_value=0, step=1, value=meta_atual["Meta redações"])
    meta_revisoes = st.number_input("Meta de revisões na semana", min_value=0, step=1, value=meta_atual["Meta revisões"])
    meta_simulados = st.number_input("Meta de simulados na semana", min_value=0, step=1, value=meta_atual["Meta simulados"])

    if st.button("Salvar metas da semana"):
        nova_meta = {
            "Semana início": str(inicio),
            "Semana fim": str(fim),
            "Meta questões": int(meta_questoes),
            "Meta redações": int(meta_redacoes),
            "Meta revisões": int(meta_revisoes),
            "Meta simulados": int(meta_simulados)
        }
        st.session_state.meta_semanal = nova_meta
        salvar_meta_semanal_db(nova_meta)
        st.success("Metas semanais salvas com sucesso!")

    st.divider()
    st.markdown("### Recomendação")
    if p_questoes < 40:
        st.warning("Você ainda está no começo da meta semanal. Priorize blocos curtos de questões hoje.")
    elif p_questoes < 80:
        st.info("Você está caminhando bem. Continue registrando as questões e corrigindo seus erros.")
    else:
        st.success("Você está perto de bater a meta semanal. Finalize com revisão dos erros.")

# =========================
# MODO SIMULADO
# =========================

elif menu == "📝 Modo simulado":
    st.subheader("📝 Modo simulado")
    st.write("Use essa tela para registrar simulados do ENEM, concurso ou mistos.")

    tipo = st.selectbox("Tipo de simulado", ["ENEM", "Concurso", "Misto"])
    questoes = st.number_input("Quantidade de questões", min_value=0, step=1)
    acertos = st.number_input("Quantidade de acertos", min_value=0, step=1)
    tempo_minutos = st.number_input("Tempo gasto em minutos", min_value=0, step=5)
    dificuldade = st.selectbox("Como você sentiu o simulado?", ["Fácil", "Médio", "Difícil", "Muito difícil"])
    observacao = st.text_area("Observações", placeholder="Exemplo: fui bem em português, mas travei em matemática...")

    if questoes > 0:
        erros = questoes - acertos
        aproveitamento = round((acertos / questoes) * 100, 1)
        tempo_por_questao = round(tempo_minutos / questoes, 2) if tempo_minutos > 0 else 0

        col1, col2, col3 = st.columns(3)
        col1.metric("Erros", erros)
        col2.metric("Aproveitamento", f"{aproveitamento}%")
        col3.metric("Tempo por questão", f"{tempo_por_questao} min")
    else:
        erros = 0
        aproveitamento = 0
        tempo_por_questao = 0

    if st.button("Salvar simulado"):
        if questoes <= 0:
            st.warning("Digite uma quantidade de questões maior que zero.")
        elif acertos > questoes:
            st.warning("Os acertos não podem ser maiores que o total de questões.")
        elif tempo_minutos <= 0:
            st.warning("Digite o tempo gasto no simulado.")
        else:
            registro = {
                "Data": str(date.today()),
                "Tipo": tipo,
                "Questões": int(questoes),
                "Acertos": int(acertos),
                "Erros": int(erros),
                "Tempo minutos": int(tempo_minutos),
                "Aproveitamento": aproveitamento,
                "Tempo por questão": tempo_por_questao,
                "Dificuldade": dificuldade,
                "Observação": observacao
            }
            st.session_state.simulados.append(registro)
            salvar_simulado_db(registro)
            st.success("Simulado salvo com sucesso!")

    st.divider()
    st.markdown("### Histórico de simulados")

    if not st.session_state.simulados:
        st.info("Você ainda não registrou simulados.")
    else:
        df_simulados = pd.DataFrame(st.session_state.simulados)
        st.dataframe(df_simulados, use_container_width=True)

        total_simulados = len(df_simulados)
        media_aproveitamento = round(df_simulados["Aproveitamento"].mean(), 1)
        media_tempo = round(df_simulados["Tempo por questão"].mean(), 2)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total de simulados", total_simulados)
        col2.metric("Média de aproveitamento", f"{media_aproveitamento}%")
        col3.metric("Média de tempo/questão", f"{media_tempo} min")

        df_simulados["Data"] = pd.to_datetime(df_simulados["Data"])
        st.line_chart(df_simulados.set_index("Data")[["Aproveitamento"]])

# =========================
# REDAÇÕES
# =========================

elif menu == "✍️ Redações":
    st.subheader("✍️ Redações")
    st.write("Registre redações do ENEM e de concurso. O app salva sua nota, pontos fortes e o que precisa melhorar.")

    objetivo = st.selectbox("Objetivo da redação", ["ENEM", "Concurso"])
    tema = st.text_input("Tema da redação", placeholder="Exemplo: Desafios da educação digital no Brasil")
    tempo_minutos = st.number_input("Tempo gasto em minutos", min_value=0, step=5)

    pontos_fortes = st.text_area("Pontos fortes", placeholder="Exemplo: boa tese, repertório adequado, conclusão clara...")
    pontos_melhorar = st.text_area("Pontos a melhorar", placeholder="Exemplo: melhorar conectivos, evitar repetição, aprofundar argumentos...")
    observacao = st.text_area("Observação geral", placeholder="Anote qualquer detalhe importante sobre essa redação.")

    if objetivo == "ENEM":
        st.markdown("### Avaliação ENEM")
        st.caption("Cada competência vai de 0 a 200. A soma forma uma nota de 0 a 1000.")

        c1 = st.number_input("Competência 1 - Norma-padrão da língua", min_value=0, max_value=200, step=20, value=0)
        c2 = st.number_input("Competência 2 - Compreensão do tema e repertório", min_value=0, max_value=200, step=20, value=0)
        c3 = st.number_input("Competência 3 - Seleção e organização dos argumentos", min_value=0, max_value=200, step=20, value=0)
        c4 = st.number_input("Competência 4 - Coesão e conectivos", min_value=0, max_value=200, step=20, value=0)
        c5 = st.number_input("Competência 5 - Proposta de intervenção", min_value=0, max_value=200, step=20, value=0)

        nota_total = c1 + c2 + c3 + c4 + c5
        tipo_texto = "Dissertativo-argumentativo"
        gramatica = conteudo = estrutura = argumentacao = 0
        st.metric("Nota total estimada", f"{nota_total}/1000")

        if nota_total < 600:
            st.warning("Prioridade: fortaleça estrutura, repertório e proposta de intervenção.")
        elif nota_total < 800:
            st.info("Você está no caminho. Agora precisa refinar argumentos, coesão e repertório.")
        else:
            st.success("Excelente nível. Foque em consistência e pequenos ajustes.")

    else:
        st.markdown("### Avaliação Concurso")
        st.caption("Modelo flexível para dissertação, texto discursivo, estudo de caso ou questão aberta.")

        tipo_texto = st.selectbox("Tipo de texto", ["Dissertação", "Texto discursivo", "Estudo de caso", "Questão discursiva", "Outro"])
        gramatica = st.number_input("Gramática / norma-padrão", min_value=0, max_value=25, step=1, value=0)
        conteudo = st.number_input("Conteúdo / conhecimento do tema", min_value=0, max_value=25, step=1, value=0)
        estrutura = st.number_input("Estrutura / organização textual", min_value=0, max_value=25, step=1, value=0)
        argumentacao = st.number_input("Argumentação / fundamentação", min_value=0, max_value=25, step=1, value=0)

        nota_total = gramatica + conteudo + estrutura + argumentacao
        c1 = c2 = c3 = c4 = c5 = 0
        st.metric("Nota total estimada", f"{nota_total}/100")

        if nota_total < 60:
            st.warning("Prioridade: revisar estrutura básica, gramática e domínio do tema.")
        elif nota_total < 80:
            st.info("Bom caminho. Foque em fundamentação, clareza e precisão.")
        else:
            st.success("Ótimo desempenho. Mantenha regularidade e treine temas variados.")

    if st.button("Salvar redação"):
        if not tema:
            st.warning("Digite o tema da redação.")
        elif nota_total <= 0:
            st.warning("Preencha a nota da redação antes de salvar.")
        else:
            registro = {
                "Data": str(date.today()),
                "Objetivo": objetivo,
                "Tema": tema,
                "Tipo de texto": tipo_texto,
                "Nota total": float(nota_total),
                "Competência 1": float(c1),
                "Competência 2": float(c2),
                "Competência 3": float(c3),
                "Competência 4": float(c4),
                "Competência 5": float(c5),
                "Gramática": float(gramatica),
                "Conteúdo": float(conteudo),
                "Estrutura": float(estrutura),
                "Argumentação": float(argumentacao),
                "Tempo minutos": int(tempo_minutos),
                "Pontos fortes": pontos_fortes,
                "Pontos a melhorar": pontos_melhorar,
                "Observação": observacao
            }
            st.session_state.redacoes.append(registro)
            salvar_redacao_db(registro)
            st.success("Redação salva com sucesso!")

    st.divider()
    st.markdown("### Histórico de redações")

    if not st.session_state.redacoes:
        st.info("Você ainda não registrou redações.")
    else:
        df_redacoes = pd.DataFrame(st.session_state.redacoes)
        st.dataframe(df_redacoes, use_container_width=True)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total de redações", len(df_redacoes))

        enem = df_redacoes[df_redacoes["Objetivo"] == "ENEM"]
        concurso = df_redacoes[df_redacoes["Objetivo"] == "Concurso"]

        col2.metric("Média ENEM", f"{round(enem['Nota total'].mean(), 1)}/1000" if not enem.empty else "0/1000")
        col3.metric("Média Concurso", f"{round(concurso['Nota total'].mean(), 1)}/100" if not concurso.empty else "0/100")

        st.markdown("### Evolução das notas")
        df_redacoes["Data"] = pd.to_datetime(df_redacoes["Data"])
        st.line_chart(df_redacoes.set_index("Data")[["Nota total"]])

# =========================
# REGISTRAR QUESTÕES
# =========================

elif menu == "✅ Registrar questões":
    st.subheader("✅ Registrar questões feitas")

    objetivo = st.selectbox("Objetivo", ["ENEM", "Concurso"])
    materias = MATERIAS_ENEM if objetivo == "ENEM" else MATERIAS_CONCURSO
    materia = st.selectbox("Matéria", materias)
    assunto = st.text_input("Assunto estudado", placeholder="Exemplo: porcentagem, interpretação, crase...")

    questoes = st.number_input("Quantidade de questões feitas", min_value=0, step=1)
    acertos = st.number_input("Quantidade de acertos", min_value=0, step=1)

    if questoes > 0:
        erros = questoes - acertos
        aproveitamento = round((acertos / questoes) * 100, 1)
        st.write(f"Erros: **{erros}**")
        st.write(f"Aproveitamento: **{aproveitamento}%**")
    else:
        erros = 0
        aproveitamento = 0

    if st.button("Salvar registro"):
        if questoes <= 0:
            st.warning("Digite uma quantidade de questões maior que zero.")
        elif acertos > questoes:
            st.warning("Os acertos não podem ser maiores que o total de questões.")
        else:
            registro = {
                "Data": str(date.today()),
                "Objetivo": objetivo,
                "Matéria": materia,
                "Assunto": assunto,
                "Questões": int(questoes),
                "Acertos": int(acertos),
                "Erros": int(erros),
                "Aproveitamento": aproveitamento
            }
            st.session_state.questoes.append(registro)
            salvar_questao_db(registro)
            st.success("Registro salvo com sucesso no banco de dados!")

# =========================
# REGISTRAR ERRO
# =========================

elif menu == "❌ Registrar erro":
    st.subheader("❌ Registrar erro")

    objetivo = st.selectbox("Objetivo", ["ENEM", "Concurso"], key="erro_objetivo")
    materias = MATERIAS_ENEM if objetivo == "ENEM" else MATERIAS_CONCURSO
    materia = st.selectbox("Matéria", materias, key="erro_materia")
    assunto = st.text_input("Assunto do erro", placeholder="Exemplo: porcentagem, concordância verbal...")
    motivo = st.selectbox("Motivo do erro", MOTIVOS_ERRO)
    observacao = st.text_area("Observação", placeholder="Explique rapidamente o que aconteceu.")

    if st.button("Salvar erro"):
        if not assunto:
            st.warning("Digite o assunto do erro.")
        else:
            registro = {
                "Data": str(date.today()),
                "Objetivo": objetivo,
                "Matéria": materia,
                "Assunto": assunto,
                "Motivo": motivo,
                "Observação": observacao
            }
            st.session_state.erros.append(registro)
            salvar_erro_db(registro)
            st.success("Erro salvo no seu caderno de erros e no banco de dados.")

# =========================
# REVISÕES PENDENTES
# =========================

elif menu == "🔁 Revisões pendentes":
    st.subheader("🔁 Revisões pendentes")

    revisoes = calcular_revisoes_pendentes()

    if not revisoes:
        st.info("Você ainda não tem revisões pendentes para hoje.")
    else:
        st.write("Hoje você precisa revisar:")
        df_revisoes = pd.DataFrame(revisoes)
        st.dataframe(df_revisoes, use_container_width=True)

    st.markdown("### Regra usada")
    st.write("O PlanoQuest recomenda revisar erros depois de 1, 3, 7, 15 e 30 dias.")

# =========================
# BANCO DE ESTUDOS
# =========================

elif menu == "🧠 Banco de estudos":
    st.subheader("🧠 Banco de estudos")
    st.write("Aqui ficam os assuntos principais para ENEM e concurso. Use este banco para escolher o que treinar por questões.")

    df_banco = pd.DataFrame(BANCO_ESTUDOS)

    col1, col2, col3 = st.columns(3)
    objetivo_filtro = col1.selectbox("Filtrar por objetivo", ["Todos", "ENEM", "Concurso"])

    if objetivo_filtro == "ENEM":
        materias_disponiveis = ["Todas"] + MATERIAS_ENEM
    elif objetivo_filtro == "Concurso":
        materias_disponiveis = ["Todas"] + MATERIAS_CONCURSO
    else:
        materias_disponiveis = ["Todas"] + sorted(df_banco["Matéria"].unique().tolist())

    materia_filtro = col2.selectbox("Filtrar por matéria", materias_disponiveis)
    prioridade_filtro = col3.selectbox("Filtrar por prioridade", ["Todas", "Alta", "Média", "Baixa"])

    banco_filtrado = df_banco.copy()

    if objetivo_filtro != "Todos":
        banco_filtrado = banco_filtrado[banco_filtrado["Objetivo"] == objetivo_filtro]

    if materia_filtro != "Todas":
        banco_filtrado = banco_filtrado[banco_filtrado["Matéria"] == materia_filtro]

    if prioridade_filtro != "Todas":
        banco_filtrado = banco_filtrado[banco_filtrado["Prioridade"] == prioridade_filtro]

    st.dataframe(banco_filtrado, use_container_width=True)

    st.markdown("### Sugestão objetiva de treino")
    if not banco_filtrado.empty:
        banco_ordenado = banco_filtrado.copy()
        banco_ordenado["PesoPrioridade"] = banco_ordenado["Prioridade"].apply(prioridade_valor)
        banco_ordenado["PesoNivel"] = banco_ordenado["Nível"].apply(nivel_valor)
        sugestao = banco_ordenado.sort_values(by=["PesoPrioridade", "PesoNivel"]).iloc[0]
        st.success(
            f"Treine agora: **{sugestao['Assunto']}** em **{sugestao['Matéria']}**. "
            f"Meta: **{sugestao['Meta']}** questões/atividades."
        )
    else:
        st.info("Nenhum assunto encontrado com esses filtros.")

    st.divider()
    st.markdown("### Assuntos que o PlanoQuest escolheria hoje")
    hoje = date.today()
    foco_hoje = definir_foco_do_dia(hoje)
    sugestoes_hoje = selecionar_assuntos_para_plano(foco_hoje, limite=5)

    if sugestoes_hoje:
        st.write(f"Foco de hoje: **{foco_hoje}**")
        st.dataframe(pd.DataFrame(sugestoes_hoje), use_container_width=True)
    else:
        st.info("Ainda não há sugestões automáticas para hoje.")

    st.divider()
    st.markdown("### Fontes oficiais e úteis")
    st.write("Use essas fontes para baixar provas, gabaritos e conferir conteúdos oficiais.")
    st.dataframe(pd.DataFrame(FONTES_ESTUDO), use_container_width=True)

# =========================
# DESEMPENHO
# =========================

elif menu == "📊 Desempenho":
    st.subheader("📊 Seu desempenho")

    desempenho = calcular_desempenho_por_materia()

    if desempenho.empty:
        st.info("Você ainda não registrou questões suficientes para gerar desempenho.")
    else:
        st.dataframe(desempenho, use_container_width=True)

        pior = desempenho.iloc[0]
        st.warning(
            f"Ponto de atenção: sua matéria mais fraca no momento é **{pior['Matéria']}**, com aproveitamento de **{pior['Aproveitamento']}%**."
        )

        st.bar_chart(desempenho.set_index("Matéria")["Aproveitamento"])

# =========================
# HISTÓRICO
# =========================

elif menu == "📜 Histórico":
    st.subheader("📜 Histórico de estudos")
    st.write("Acompanhe tudo que você já registrou no PlanoQuest.")

    if not st.session_state.questoes:
        st.info("Você ainda não registrou questões.")
    else:
        df = pd.DataFrame(st.session_state.questoes)
        df["Data"] = pd.to_datetime(df["Data"])

        periodo = st.selectbox(
            "Escolha o período",
            ["Todos", "Hoje", "Últimos 7 dias", "Últimos 30 dias"]
        )

        hoje = pd.to_datetime(date.today())

        if periodo == "Hoje":
            df_filtrado = df[df["Data"] == hoje]
        elif periodo == "Últimos 7 dias":
            df_filtrado = df[df["Data"] >= hoje - pd.Timedelta(days=7)]
        elif periodo == "Últimos 30 dias":
            df_filtrado = df[df["Data"] >= hoje - pd.Timedelta(days=30)]
        else:
            df_filtrado = df.copy()

        if df_filtrado.empty:
            st.warning("Nenhum registro encontrado para esse período.")
        else:
            total_questoes = int(df_filtrado["Questões"].sum())
            total_acertos = int(df_filtrado["Acertos"].sum())
            total_erros = int(df_filtrado["Erros"].sum())
            aproveitamento = round((total_acertos / total_questoes) * 100, 1) if total_questoes > 0 else 0

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Questões", total_questoes)
            col2.metric("Acertos", total_acertos)
            col3.metric("Erros", total_erros)
            col4.metric("Aproveitamento", f"{aproveitamento}%")

            st.divider()
            st.markdown("### Registros detalhados")
            st.dataframe(df_filtrado.sort_values(by="Data", ascending=False), use_container_width=True)

            st.markdown("### Evolução por dia")
            diario = df_filtrado.groupby("Data").agg({
                "Questões": "sum",
                "Acertos": "sum",
                "Erros": "sum"
            }).reset_index()
            diario["Aproveitamento"] = ((diario["Acertos"] / diario["Questões"]) * 100).round(1)
            st.dataframe(diario.sort_values(by="Data", ascending=False), use_container_width=True)
            st.line_chart(diario.set_index("Data")[["Questões", "Acertos", "Erros"]])

            st.markdown("### Resumo por matéria")
            por_materia = df_filtrado.groupby("Matéria").agg({
                "Questões": "sum",
                "Acertos": "sum",
                "Erros": "sum"
            }).reset_index()
            por_materia["Aproveitamento"] = ((por_materia["Acertos"] / por_materia["Questões"]) * 100).round(1)
            st.dataframe(por_materia.sort_values(by="Aproveitamento"), use_container_width=True)

            csv = df_filtrado.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Baixar histórico em CSV",
                data=csv,
                file_name="historico_planoquest.csv",
                mime="text/csv"
            )

    st.divider()
    st.subheader("Histórico de erros")

    if not st.session_state.erros:
        st.info("Você ainda não registrou erros.")
    else:
        df_erros = pd.DataFrame(st.session_state.erros)
        df_erros["Data"] = pd.to_datetime(df_erros["Data"])
        st.dataframe(df_erros.sort_values(by="Data", ascending=False), use_container_width=True)

        erros_por_assunto = df_erros.groupby(["Matéria", "Assunto", "Motivo"]).size().reset_index(name="Quantidade")
        st.markdown("### Erros mais frequentes")
        st.dataframe(erros_por_assunto.sort_values(by="Quantidade", ascending=False), use_container_width=True)

# =========================
# RELATÓRIO SEMANAL
# =========================

elif menu == "📈 Relatório semanal":
    st.subheader("📈 Relatório semanal")
    st.write("Resumo automático da sua semana de preparação para o TJCE.")

    relatorio = gerar_relatorio_semanal()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Questões", relatorio["Questões"])
    col2.metric("Redações", relatorio["Redações"])
    col3.metric("Simulados", relatorio["Simulados"])
    col4.metric("Aproveitamento", f"{relatorio['Aproveitamento médio']}%")

    st.markdown(f"### Semana: {relatorio['Semana']}")
    st.success(f"Melhor matéria: **{relatorio['Melhor matéria']}**")
    st.warning(f"Matéria de atenção: **{relatorio['Matéria de atenção']}**")
    st.info(relatorio["Recomendação"])

    texto_relatorio = f"""
PLANOQUEST TJCE 2026 - RELATÓRIO SEMANAL
Semana: {relatorio['Semana']}

Questões feitas: {relatorio['Questões']}
Redações feitas: {relatorio['Redações']}
Simulados feitos: {relatorio['Simulados']}
Aproveitamento médio: {relatorio['Aproveitamento médio']}%

Melhor matéria: {relatorio['Melhor matéria']}
Matéria de atenção: {relatorio['Matéria de atenção']}

Recomendação:
{relatorio['Recomendação']}
"""

    st.download_button(
        "Baixar relatório semanal em TXT",
        data=texto_relatorio.encode("utf-8"),
        file_name="relatorio_semanal_tjce.txt",
        mime="text/plain"
    )

# =========================
# BACKUP
# =========================

elif menu == "💾 Backup":
    st.subheader("💾 Backup e exportação")
    st.write("Baixe seus dados para não perder seu histórico de preparação.")

    st.download_button(
        "Baixar backup completo em TXT/CSV",
        data=exportar_backup_texto(),
        file_name="backup_planoquest_tjce.txt",
        mime="text/plain"
    )

    if DB_PATH.exists():
        with open(DB_PATH, "rb") as arquivo_db:
            db_bytes = arquivo_db.read()

        st.download_button(
            "Baixar banco SQLite completo",
            data=db_bytes,
            file_name="planoquest.db",
            mime="application/octet-stream"
        )

    st.info("Guarde esse backup em um local seguro, como Google Drive, OneDrive ou pendrive.")

# =========================
# GOOGLE SHEETS
# =========================

elif menu == "☁️ Google Sheets":
    st.subheader("☁️ Google Sheets")
    st.write("Use esta tela para conferir se o PlanoQuest está pronto para salvar dados online e funcionar melhor no celular.")

    if usando_google_sheets():
        st.success("Google Sheets está configurado. O app vai salvar seus dados online.")
        try:
            planilha = conectar_google_sheets()
            st.write(f"Planilha conectada: **{planilha.title}**")
            for nome_aba in SHEETS_ABAS:
                obter_aba(nome_aba)
            st.success("Abas verificadas/criadas com sucesso.")
        except Exception as erro:
            st.error(f"Erro ao conectar no Google Sheets: {erro}")
    else:
        st.warning("Google Sheets ainda não está configurado. O app está usando SQLite local como reserva.")

    st.markdown("### Como configurar no Streamlit Cloud")
    st.code('''
[gcp_service_account]
type = "service_account"
project_id = "SEU_PROJECT_ID"
private_key_id = "SUA_PRIVATE_KEY_ID"
private_key = "-----BEGIN PRIVATE KEY-----\nSUA_CHAVE_AQUI\n-----END PRIVATE KEY-----\n"
client_email = "sua-conta@seu-projeto.iam.gserviceaccount.com"
client_id = "SEU_CLIENT_ID"
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "SUA_URL_CERT"

spreadsheet_id = "ID_DA_SUA_PLANILHA"
''', language="toml")

    st.markdown("### Requisitos do projeto")
    st.code("""
streamlit
pandas
gspread
""", language="txt")

    st.info("Depois de configurar, compartilhe a planilha com o e-mail client_email da conta de serviço, dando permissão de editor.")

# =========================
# DIAGNÓSTICO
# =========================

elif menu == "🛠️ Diagnóstico":
    st.subheader("🛠️ Diagnóstico técnico")
    st.write("Use esta tela para conferir se o app, o banco SQLite e os dados carregados estão funcionando corretamente.")

    st.markdown("### Banco de dados")
    modo_armazenamento = "Google Sheets online" if usando_google_sheets() else "SQLite local"
    st.write(f"Modo de armazenamento: **{modo_armazenamento}**")
    st.write(f"Arquivo do banco local: `{DB_PATH}`")
    st.write(f"Banco local encontrado: **{'Sim' if DB_PATH.exists() else 'Não'}**")

    try:
        df_integridade = verificar_integridade_app()
        st.dataframe(df_integridade, use_container_width=True)

        if (df_integridade["Status"] == "Faltando").any():
            st.error("Uma ou mais tabelas estão faltando. Reinicie o app para tentar recriar as tabelas automaticamente.")
        else:
            st.success("Todas as tabelas principais foram encontradas.")
    except Exception as erro:
        st.error(f"Erro ao verificar o banco: {erro}")

    st.divider()
    st.markdown("### Dados em memória")
    try:
        st.dataframe(validar_estado_memoria(), use_container_width=True)
        st.success("Estado interno carregado com sucesso.")
    except Exception as erro:
        st.error(f"Erro ao verificar dados em memória: {erro}")

    st.divider()
    st.markdown("### Testes rápidos")
    testes = []

    try:
        plano_teste = gerar_plano_do_dia()
        testes.append({"Teste": "Gerar plano do dia", "Status": "OK", "Detalhe": plano_teste[1]})
    except Exception as erro:
        testes.append({"Teste": "Gerar plano do dia", "Status": "Erro", "Detalhe": str(erro)})

    try:
        estudo_teste = gerar_estudo_agora()
        testes.append({"Teste": "Gerar estudar agora", "Status": "OK", "Detalhe": estudo_teste["Matéria"]})
    except Exception as erro:
        testes.append({"Teste": "Gerar estudar agora", "Status": "Erro", "Detalhe": str(erro)})

    try:
        relatorio_teste = gerar_relatorio_semanal()
        testes.append({"Teste": "Gerar relatório semanal", "Status": "OK", "Detalhe": relatorio_teste["Semana"]})
    except Exception as erro:
        testes.append({"Teste": "Gerar relatório semanal", "Status": "Erro", "Detalhe": str(erro)})

    st.dataframe(pd.DataFrame(testes), use_container_width=True)

# =========================
# CONFIGURAR ROTINA
# =========================

elif menu == "⚙️ Configurar rotina":
    st.subheader("⚙️ Configurar rotina")

    st.write("Ajuste seus horários fixos. Essa configuração será usada para montar seu plano diário.")

    trabalho_manha_inicio = st.text_input("Trabalho manhã - início", st.session_state.rotina["trabalho_manha_inicio"])
    trabalho_manha_fim = st.text_input("Trabalho manhã - fim", st.session_state.rotina["trabalho_manha_fim"])
    trabalho_tarde_inicio = st.text_input("Trabalho tarde - início", st.session_state.rotina["trabalho_tarde_inicio"])
    trabalho_tarde_fim = st.text_input("Trabalho tarde - fim", st.session_state.rotina["trabalho_tarde_fim"])
    estudo_noite_inicio = st.text_input("Estudo noite - início", st.session_state.rotina["estudo_noite_inicio"])
    estudo_noite_fim = st.text_input("Estudo noite - fim", st.session_state.rotina["estudo_noite_fim"])

    if st.button("Salvar rotina"):
        st.session_state.rotina = {
            "trabalho_manha_inicio": trabalho_manha_inicio,
            "trabalho_manha_fim": trabalho_manha_fim,
            "trabalho_tarde_inicio": trabalho_tarde_inicio,
            "trabalho_tarde_fim": trabalho_tarde_fim,
            "estudo_noite_inicio": estudo_noite_inicio,
            "estudo_noite_fim": estudo_noite_fim
        }
        salvar_rotina_db(st.session_state.rotina)
        st.success("Rotina atualizada e salva no banco de dados!")

    st.divider()
    st.markdown("### Sua rotina atual")
    st.json(st.session_state.rotina)
