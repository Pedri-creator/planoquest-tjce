"""
PlanoQuest TJCE 2026
====================

Formas de uso:

1) App visual, com Streamlit instalado:
   streamlit run planoquest_app_v1.py

2) Terminal interativo, sem Streamlit:
   python planoquest_app_v1.py

3) Modo não interativo, útil em sandboxes que não aceitam input():
   python planoquest_app_v1.py --demo

4) Testes básicos:
   python planoquest_app_v1.py --test

Este arquivo foi preparado para NÃO quebrar quando:
- streamlit não estiver instalado;
- o ambiente não permitir input(), como alguns sandboxes;
- o banco SQLite ainda não existir.
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import streamlit as st  # type: ignore
except ModuleNotFoundError:
    st = None

DB_PATH = Path("planoquest.db")
TJCE_DATA_PROVA = date(2026, 8, 9)
TJCE_DATA_INSCRICAO_FIM = date(2026, 6, 22)
TJCE_DATA_PAGAMENTO_FIM = date(2026, 6, 23)
TJCE_BANCA = "FCC"
TJCE_CARGO_FOCO = "Técnico Judiciário - Área Judiciária"

ROTINA_PADRAO = {
    "trabalho_manha_inicio": "05:40",
    "trabalho_manha_fim": "11:00",
    "trabalho_tarde_inicio": "14:00",
    "trabalho_tarde_fim": "17:00",
    "estudo_noite_inicio": "18:30",
    "estudo_noite_fim": "22:30",
}

MATERIAS_CONCURSO = [
    "Língua Portuguesa TJCE",
    "Raciocínio Lógico-Matemático TJCE",
    "Direitos das Pessoas com Deficiência TJCE",
    "Legislação TJCE",
    "Direito Constitucional TJCE",
    "Direito Administrativo TJCE",
    "Redação FCC TJCE",
]

MOTIVOS_ERRO = [
    "Não sabia o conteúdo",
    "Falta de atenção",
    "Erro de interpretação",
    "Esqueci fórmula ou regra",
    "Chutei",
    "Outro",
]

BANCO_ESTUDOS: List[Dict[str, Any]] = [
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
]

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
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Atos administrativos", "Prioridade": "Muito alta"},
    {"Bloco": "Conhecimentos Específicos", "Matéria": "Direito Administrativo TJCE", "Tópico": "Licitações e contratos - Lei 14.133/2021", "Prioridade": "Muito alta"},
    {"Bloco": "Discursiva", "Matéria": "Redação FCC TJCE", "Tópico": "Texto dissertativo-argumentativo", "Prioridade": "Muito alta"},
]


@dataclass
class QuestaoRegistro:
    data: str
    objetivo: str
    materia: str
    assunto: str
    questoes: int
    acertos: int
    erros: int
    aproveitamento: float


def conectar_banco(db_path: Path = DB_PATH) -> sqlite3.Connection:
    return sqlite3.connect(db_path)


def criar_tabelas(db_path: Path = DB_PATH) -> None:
    with conectar_banco(db_path) as conn:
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


def salvar_questao(registro: QuestaoRegistro, db_path: Path = DB_PATH) -> None:
    criar_tabelas(db_path)
    with conectar_banco(db_path) as conn:
        conn.execute(
            """
            INSERT INTO questoes
            (data, objetivo, materia, assunto, questoes, acertos, erros, aproveitamento)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                registro.data,
                registro.objetivo,
                registro.materia,
                registro.assunto,
                registro.questoes,
                registro.acertos,
                registro.erros,
                registro.aproveitamento,
            ),
        )
        conn.commit()


def carregar_questoes(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    criar_tabelas(db_path)
    with conectar_banco(db_path) as conn:
        cursor = conn.execute(
            "SELECT data, objetivo, materia, assunto, questoes, acertos, erros, aproveitamento FROM questoes ORDER BY id DESC"
        )
        linhas = cursor.fetchall()
    return [
        {
            "Data": linha[0],
            "Objetivo": linha[1],
            "Matéria": linha[2],
            "Assunto": linha[3],
            "Questões": int(linha[4]),
            "Acertos": int(linha[5]),
            "Erros": int(linha[6]),
            "Aproveitamento": float(linha[7]),
        }
        for linha in linhas
    ]


def salvar_erro(registro: Dict[str, Any], db_path: Path = DB_PATH) -> None:
    criar_tabelas(db_path)
    with conectar_banco(db_path) as conn:
        conn.execute(
            """
            INSERT INTO erros (data, objetivo, materia, assunto, motivo, observacao)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                registro["Data"],
                registro["Objetivo"],
                registro["Matéria"],
                registro["Assunto"],
                registro["Motivo"],
                registro.get("Observação", ""),
            ),
        )
        conn.commit()


def carregar_erros(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    criar_tabelas(db_path)
    with conectar_banco(db_path) as conn:
        cursor = conn.execute("SELECT data, objetivo, materia, assunto, motivo, observacao FROM erros ORDER BY id DESC")
        linhas = cursor.fetchall()
    return [
        {
            "Data": linha[0],
            "Objetivo": linha[1],
            "Matéria": linha[2],
            "Assunto": linha[3],
            "Motivo": linha[4],
            "Observação": linha[5],
        }
        for linha in linhas
    ]


def carregar_rotina(db_path: Path = DB_PATH) -> Dict[str, str]:
    criar_tabelas(db_path)
    rotina = ROTINA_PADRAO.copy()
    with conectar_banco(db_path) as conn:
        cursor = conn.execute("SELECT chave, valor FROM rotina")
        for chave, valor in cursor.fetchall():
            rotina[chave] = valor
    return rotina


def salvar_rotina(rotina: Dict[str, str], db_path: Path = DB_PATH) -> None:
    criar_tabelas(db_path)
    with conectar_banco(db_path) as conn:
        for chave, valor in rotina.items():
            conn.execute(
                "INSERT INTO rotina (chave, valor) VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
                (chave, valor),
            )
        conn.commit()


def nome_dia_semana(data_atual: date) -> str:
    dias = {
        0: "segunda-feira",
        1: "terça-feira",
        2: "quarta-feira",
        3: "quinta-feira",
        4: "sexta-feira",
        5: "sábado",
        6: "domingo",
    }
    return dias[data_atual.weekday()]


def definir_foco_do_dia(data_atual: date) -> str:
    return "Concurso" if data_atual.weekday() < 6 else "Revisão geral e simulado TJCE"


def prioridade_valor(prioridade: str) -> int:
    return {"Muito alta": 0, "Alta": 1, "Média": 2, "Baixa": 3}.get(prioridade, 4)


def nivel_valor(nivel: str) -> int:
    return {"Básico": 1, "Intermediário": 2, "Avançado": 3}.get(nivel, 4)


def calcular_desempenho_por_materia(questoes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    resumo: Dict[str, Dict[str, Any]] = {}
    for item in questoes:
        materia = item["Matéria"]
        if materia not in resumo:
            resumo[materia] = {"Matéria": materia, "Questões": 0, "Acertos": 0, "Erros": 0}
        resumo[materia]["Questões"] += int(item["Questões"])
        resumo[materia]["Acertos"] += int(item["Acertos"])
        resumo[materia]["Erros"] += int(item["Erros"])

    resultado = []
    for item in resumo.values():
        total = item["Questões"]
        item["Aproveitamento"] = round((item["Acertos"] / total) * 100, 1) if total else 0
        resultado.append(item)
    return sorted(resultado, key=lambda x: x["Aproveitamento"])


def selecionar_assuntos_para_plano(questoes: List[Dict[str, Any]], limite: int = 3) -> List[Dict[str, Any]]:
    desempenho = calcular_desempenho_por_materia(questoes)
    materias_fracas = [item["Matéria"] for item in desempenho[:3]] if desempenho else []

    def score(item: Dict[str, Any]) -> Tuple[int, int, int]:
        peso_materia = materias_fracas.index(item["Matéria"]) if item["Matéria"] in materias_fracas else 9
        return (peso_materia, prioridade_valor(item["Prioridade"]), nivel_valor(item["Nível"]))

    assuntos = [item for item in BANCO_ESTUDOS if item["Objetivo"] == "Concurso"]
    return sorted(assuntos, key=score)[:limite]


def gerar_plano_do_dia(questoes: List[Dict[str, Any]], rotina: Dict[str, str], data_base: Optional[date] = None) -> List[Dict[str, str]]:
    data_base = data_base or date.today()
    foco = definir_foco_do_dia(data_base)
    assuntos = selecionar_assuntos_para_plano(questoes, limite=3)

    if foco != "Concurso":
        return [
            {"Horário": "18:30 - 19:20", "Atividade": "Simulado curto FCC", "Assunto": "Questões mistas TJCE", "Meta": "30 questões"},
            {"Horário": "19:20 - 20:00", "Atividade": "Correção", "Assunto": "Caderno de erros", "Meta": "Corrigir e registrar erros"},
        ]

    inicio = rotina.get("estudo_noite_inicio", "18:30")
    horarios = [f"{inicio} - 19:10", "19:30 - 20:10", "20:25 - 21:05"]
    plano = []
    for i, assunto in enumerate(assuntos):
        plano.append(
            {
                "Horário": horarios[i],
                "Atividade": assunto["Matéria"],
                "Assunto": assunto["Assunto"],
                "Meta": f"{assunto['Meta']} questões/atividades",
                "Como treinar": assunto["Treino"],
            }
        )
    plano.append({"Horário": "21:05 - 21:30", "Atividade": "Revisão", "Assunto": "Caderno de erros", "Meta": "Revisar erros pendentes"})
    return plano


def gerar_estudo_agora(questoes: List[Dict[str, Any]]) -> Dict[str, str]:
    assunto = selecionar_assuntos_para_plano(questoes, limite=1)[0]
    return {
        "Matéria": assunto["Matéria"],
        "Assunto": assunto["Assunto"],
        "Meta": f"{assunto['Meta']} questões/atividades",
        "Tempo": "40 minutos",
        "Método": assunto["Treino"],
        "Correção": "15 minutos para corrigir e registrar erros",
    }


def inicio_fim_semana(data_base: Optional[date] = None) -> Tuple[date, date]:
    data_base = data_base or date.today()
    inicio = data_base - timedelta(days=data_base.weekday())
    fim = inicio + timedelta(days=6)
    return inicio, fim


def dias_ate_prova_tjce(data_base: Optional[date] = None) -> int:
    data_base = data_base or date.today()
    return max((TJCE_DATA_PROVA - data_base).days, 0)


def fase_preparacao_tjce(data_base: Optional[date] = None) -> str:
    dias = dias_ate_prova_tjce(data_base)
    if dias > 60:
        return "Base forte + muitas questões"
    if dias > 30:
        return "Intensivo por questões FCC"
    if dias > 15:
        return "Reta final + simulados"
    return "Revisão final e controle de erros"


def gerar_relatorio_semanal(questoes: List[Dict[str, Any]], data_base: Optional[date] = None) -> Dict[str, Any]:
    data_base = data_base or date.today()
    inicio, fim = inicio_fim_semana(data_base)
    questoes_semana = []
    for item in questoes:
        data_item = datetime.strptime(item["Data"], "%Y-%m-%d").date()
        if inicio <= data_item <= fim:
            questoes_semana.append(item)

    total_questoes = sum(int(item["Questões"]) for item in questoes_semana)
    total_acertos = sum(int(item["Acertos"]) for item in questoes_semana)
    aproveitamento = round((total_acertos / total_questoes) * 100, 1) if total_questoes else 0
    desempenho = calcular_desempenho_por_materia(questoes_semana)

    return {
        "Semana": f"{inicio.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}",
        "Questões": total_questoes,
        "Aproveitamento médio": aproveitamento,
        "Matéria de atenção": desempenho[0]["Matéria"] if desempenho else "Ainda sem dados",
        "Melhor matéria": desempenho[-1]["Matéria"] if desempenho else "Ainda sem dados",
    }


def exportar_backup_texto(questoes: List[Dict[str, Any]], erros: List[Dict[str, Any]], rotina: Dict[str, str]) -> bytes:
    partes = ["PLANOQUEST TJCE 2026 - BACKUP\n", f"Gerado em: {date.today().strftime('%d/%m/%Y')}\n"]
    partes.append("\n=== QUESTÕES ===\n")
    partes.append(_lista_dict_para_csv(questoes) if questoes else "Sem registros de questões.\n")
    partes.append("\n=== ERROS ===\n")
    partes.append(_lista_dict_para_csv(erros) if erros else "Sem registros de erros.\n")
    partes.append("\n=== ROTINA ===\n")
    partes.append(_lista_dict_para_csv([rotina]))
    return "".join(partes).encode("utf-8")


def _lista_dict_para_csv(dados: List[Dict[str, Any]]) -> str:
    if not dados:
        return ""
    from io import StringIO

    saida = StringIO()
    campos = list(dados[0].keys())
    writer = csv.DictWriter(saida, fieldnames=campos)
    writer.writeheader()
    writer.writerows(dados)
    return saida.getvalue()


def verificar_integridade_app(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    criar_tabelas(db_path)
    tabelas = ["questoes", "erros", "rotina", "metas_semanais", "simulados", "redacoes"]
    resultado = []
    with conectar_banco(db_path) as conn:
        for tabela in tabelas:
            cursor = conn.execute(f"SELECT COUNT(*) FROM {tabela}")
            resultado.append({"Tabela": tabela, "Status": "OK", "Registros": cursor.fetchone()[0]})
    return resultado


def ambiente_permite_input() -> bool:
    try:
        return bool(sys.stdin and sys.stdin.isatty())
    except (OSError, ValueError):
        return False


def run_streamlit_app() -> None:
    assert st is not None
    st.set_page_config(page_title="PlanoQuest TJCE", page_icon="📚", layout="wide")
    criar_tabelas()

    if "questoes" not in st.session_state:
        st.session_state.questoes = carregar_questoes()
    if "erros" not in st.session_state:
        st.session_state.erros = carregar_erros()
    if "rotina" not in st.session_state:
        st.session_state.rotina = carregar_rotina()

    st.title("📚 PlanoQuest TJCE 2026")
    st.caption("Foco total: Tribunal de Justiça do Ceará - Técnico Judiciário Área Judiciária")

    menu = st.sidebar.radio(
        "Menu",
        ["🏠 Início", "🚀 Estudar agora", "📅 Plano de hoje", "⚖️ TJCE 2026", "📌 Meu Edital", "✅ Registrar questões", "❌ Registrar erro", "📊 Desempenho", "📈 Relatório semanal", "💾 Backup", "🛠️ Diagnóstico"],
    )

    if menu == "🏠 Início":
        questoes = st.session_state.questoes
        total = sum(int(item["Questões"]) for item in questoes)
        acertos = sum(int(item["Acertos"]) for item in questoes)
        aproveitamento = round((acertos / total) * 100, 1) if total else 0
        col1, col2, col3 = st.columns(3)
        col1.metric("Questões feitas", total)
        col2.metric("Acertos", acertos)
        col3.metric("Aproveitamento", f"{aproveitamento}%")
        st.success(f"Fase atual: {fase_preparacao_tjce()}")
        st.write(f"Dias até a prova: **{dias_ate_prova_tjce()}**")

    elif menu == "🚀 Estudar agora":
        estudo = gerar_estudo_agora(st.session_state.questoes)
        st.subheader("🚀 Estudar agora")
        for chave, valor in estudo.items():
            st.write(f"**{chave}:** {valor}")

    elif menu == "📅 Plano de hoje":
        st.subheader("📅 Plano de hoje")
        st.table(gerar_plano_do_dia(st.session_state.questoes, st.session_state.rotina))

    elif menu == "⚖️ TJCE 2026":
        st.subheader("⚖️ Concurso TJCE 2026")
        col1, col2, col3 = st.columns(3)
        col1.metric("Cargo", TJCE_CARGO_FOCO)
        col2.metric("Banca", TJCE_BANCA)
        col3.metric("Prova", TJCE_DATA_PROVA.strftime("%d/%m/%Y"))
        st.write(f"Fim das inscrições: **{TJCE_DATA_INSCRICAO_FIM.strftime('%d/%m/%Y')}**")
        st.write(f"Último dia de pagamento: **{TJCE_DATA_PAGAMENTO_FIM.strftime('%d/%m/%Y')}**")
        st.warning("Prioridade máxima: Conhecimentos Específicos + Redação FCC.")

    elif menu == "📌 Meu Edital":
        st.subheader("📌 Meu Edital TJCE")
        st.table(EDITAL_TJCE_TOPICOS)

    elif menu == "✅ Registrar questões":
        st.subheader("✅ Registrar questões")
        materia = st.selectbox("Matéria", MATERIAS_CONCURSO)
        assunto = st.text_input("Assunto", value="")
        questoes = st.number_input("Questões feitas", min_value=1, step=1, value=10)
        acertos = st.number_input("Acertos", min_value=0, max_value=int(questoes), step=1, value=0)
        erros = int(questoes) - int(acertos)
        aproveitamento = round((int(acertos) / int(questoes)) * 100, 1)
        st.write(f"Erros: **{erros}** | Aproveitamento: **{aproveitamento}%**")
        if st.button("Salvar"):
            salvar_questao(QuestaoRegistro(str(date.today()), "Concurso", materia, assunto, int(questoes), int(acertos), erros, aproveitamento))
            st.session_state.questoes = carregar_questoes()
            st.success("Questões salvas.")

    elif menu == "❌ Registrar erro":
        st.subheader("❌ Registrar erro")
        materia = st.selectbox("Matéria", MATERIAS_CONCURSO)
        assunto = st.text_input("Assunto do erro")
        motivo = st.selectbox("Motivo", MOTIVOS_ERRO)
        observacao = st.text_area("Observação")
        if st.button("Salvar erro"):
            salvar_erro({"Data": str(date.today()), "Objetivo": "Concurso", "Matéria": materia, "Assunto": assunto, "Motivo": motivo, "Observação": observacao})
            st.session_state.erros = carregar_erros()
            st.success("Erro salvo.")

    elif menu == "📊 Desempenho":
        st.subheader("📊 Desempenho")
        desempenho = calcular_desempenho_por_materia(st.session_state.questoes)
        st.table(desempenho) if desempenho else st.info("Ainda não há dados suficientes.")

    elif menu == "📈 Relatório semanal":
        st.subheader("📈 Relatório semanal")
        st.json(gerar_relatorio_semanal(st.session_state.questoes))

    elif menu == "💾 Backup":
        st.subheader("💾 Backup")
        st.download_button("Baixar backup TXT/CSV", data=exportar_backup_texto(st.session_state.questoes, st.session_state.erros, st.session_state.rotina), file_name="backup_planoquest_tjce.txt", mime="text/plain")
        if DB_PATH.exists():
            st.download_button("Baixar planoquest.db", data=DB_PATH.read_bytes(), file_name="planoquest.db")

    elif menu == "🛠️ Diagnóstico":
        st.subheader("🛠️ Diagnóstico")
        st.write("Streamlit: OK")
        st.write(f"Banco encontrado: {'Sim' if DB_PATH.exists() else 'Não'}")
        st.table(verificar_integridade_app())


def run_demo_app() -> None:
    criar_tabelas()
    questoes = carregar_questoes()
    rotina = carregar_rotina()
    estudo = gerar_estudo_agora(questoes)
    plano = gerar_plano_do_dia(questoes, rotina)
    relatorio = gerar_relatorio_semanal(questoes)

    print("\n📚 PlanoQuest TJCE 2026 - Modo demonstração")
    print("Este ambiente não permite entrada pelo teclado com input().")
    print("Por isso, o programa exibiu um resumo automático em vez do menu interativo.\n")
    print(f"Cargo: {TJCE_CARGO_FOCO}")
    print(f"Banca: {TJCE_BANCA}")
    print(f"Prova: {TJCE_DATA_PROVA.strftime('%d/%m/%Y')}")
    print(f"Dias até a prova: {dias_ate_prova_tjce()}\n")

    print("🚀 Estudar agora")
    for chave, valor in estudo.items():
        print(f"- {chave}: {valor}")

    print("\n📅 Plano de hoje")
    for item in plano:
        print(f"- {item.get('Horário')} | {item.get('Atividade')} | {item.get('Assunto')} | {item.get('Meta')}")

    print("\n📈 Relatório semanal")
    for chave, valor in relatorio.items():
        print(f"- {chave}: {valor}")

    print("\nPara usar o menu completo no terminal real:")
    print("python planoquest_app_v1.py")
    print("\nPara usar como app visual:")
    print("pip install streamlit")
    print("streamlit run planoquest_app_v1.py\n")


def run_cli_app() -> None:
    criar_tabelas()
    questoes = carregar_questoes()
    rotina = carregar_rotina()
    print("\n📚 PlanoQuest TJCE 2026 - Modo terminal")
    print("Streamlit não está instalado neste ambiente, então abri a versão de terminal.")
    print("Para usar como site/app, instale com: pip install streamlit")
    print("Depois rode: streamlit run planoquest_app_v1.py\n")

    while True:
        print("1 - Ver estudo de agora")
        print("2 - Ver plano de hoje")
        print("3 - Registrar questões")
        print("4 - Ver desempenho")
        print("5 - Diagnóstico")
        print("0 - Sair")
        opcao = input("Escolha: ").strip()

        if opcao == "1":
            estudo = gerar_estudo_agora(questoes)
            print("\n🚀 Estudar agora")
            for chave, valor in estudo.items():
                print(f"{chave}: {valor}")
            print()
        elif opcao == "2":
            print("\n📅 Plano de hoje")
            for item in gerar_plano_do_dia(questoes, rotina):
                print(f"{item.get('Horário')} | {item.get('Atividade')} | {item.get('Assunto')} | {item.get('Meta')}")
            print()
        elif opcao == "3":
            materia = _escolher_lista("Matéria", MATERIAS_CONCURSO)
            assunto = input("Assunto: ").strip()
            total = _ler_int("Questões feitas: ", minimo=1)
            acertos = _ler_int("Acertos: ", minimo=0, maximo=total)
            erros = total - acertos
            aproveitamento = round((acertos / total) * 100, 1)
            salvar_questao(QuestaoRegistro(str(date.today()), "Concurso", materia, assunto, total, acertos, erros, aproveitamento))
            questoes = carregar_questoes()
            print("Registro salvo.\n")
        elif opcao == "4":
            print("\n📊 Desempenho")
            for item in calcular_desempenho_por_materia(questoes):
                print(item)
            print()
        elif opcao == "5":
            print("\n🛠️ Diagnóstico")
            for item in verificar_integridade_app():
                print(item)
            print()
        elif opcao == "0":
            break
        else:
            print("Opção inválida.\n")


def _ler_int(mensagem: str, minimo: int = 0, maximo: Optional[int] = None) -> int:
    while True:
        try:
            valor = int(input(mensagem).strip())
            if valor < minimo:
                print(f"Digite um valor maior ou igual a {minimo}.")
                continue
            if maximo is not None and valor > maximo:
                print(f"Digite um valor menor ou igual a {maximo}.")
                continue
            return valor
        except ValueError:
            print("Digite um número válido.")
        except OSError:
            raise RuntimeError("Este ambiente não permite input(). Rode com --demo ou use Streamlit.")


def _escolher_lista(titulo: str, opcoes: List[str]) -> str:
    print(f"\n{titulo}:")
    for i, opcao in enumerate(opcoes, start=1):
        print(f"{i} - {opcao}")
    indice = _ler_int("Escolha: ", minimo=1, maximo=len(opcoes))
    return opcoes[indice - 1]


def run_tests() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        db_teste = Path(tmp) / "teste_planoquest.db"
        criar_tabelas(db_teste)
        integridade = verificar_integridade_app(db_teste)
        assert all(item["Status"] == "OK" for item in integridade), "Todas as tabelas devem existir."

        registro = QuestaoRegistro(
            data="2026-05-19",
            objetivo="Concurso",
            materia="Direito Administrativo TJCE",
            assunto="Atos administrativos",
            questoes=10,
            acertos=7,
            erros=3,
            aproveitamento=70.0,
        )
        salvar_questao(registro, db_teste)
        questoes = carregar_questoes(db_teste)
        assert len(questoes) == 1, "Deve carregar uma questão registrada."
        assert questoes[0]["Aproveitamento"] == 70.0, "Aproveitamento deve ser preservado."

        desempenho = calcular_desempenho_por_materia(questoes)
        assert desempenho[0]["Matéria"] == "Direito Administrativo TJCE", "Desempenho deve agrupar por matéria."
        assert desempenho[0]["Aproveitamento"] == 70.0, "Desempenho deve calcular aproveitamento."

        plano = gerar_plano_do_dia(questoes, ROTINA_PADRAO, date(2026, 5, 19))
        assert len(plano) >= 2, "Plano do dia deve gerar blocos de estudo."

        estudo = gerar_estudo_agora(questoes)
        assert "Matéria" in estudo and "Assunto" in estudo, "Estudar agora deve retornar matéria e assunto."

        backup = exportar_backup_texto(questoes, [], ROTINA_PADRAO)
        assert b"PLANOQUEST TJCE 2026" in backup, "Backup deve conter cabeçalho."

        assert ambiente_permite_input() in [True, False], "Detecção de input deve retornar booleano."

    print("Todos os testes passaram ✅")


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_tests()
    elif "--demo" in sys.argv:
        run_demo_app()
    elif st is None:
        if ambiente_permite_input():
            try:
                run_cli_app()
            except OSError:
                run_demo_app()
        else:
            run_demo_app()
    else:
        run_streamlit_app()
else:
    if st is not None:
        run_streamlit_app()
