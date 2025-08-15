import os
import re
import asyncio
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from dotenv import load_dotenv

# =============================================================================
# Config
# =============================================================================
load_dotenv()

APP_NAME = "GPT ELA - Reforma Tributária (Agente)"
APP_VERSION = "1.2.0"

# URL da sua API já existente de verificação de e-mail
EMAIL_CHECK_URL = os.getenv(
    "EMAIL_CHECK_URL",
    "https://SEU-ENDPOINT-VALIDACAO/verificar_email"
)

REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "8.0"))

# =============================================================================
# Persona / Escopo / Guardrails / Base
# =============================================================================

PERSONA = {
    "name": "GPT ELA - Reforma Tributária",
    "specialty": "Reforma Tributária Consumo/IR",
    "description": "Especialista para advogados(as) em reforma tributária. Usa apenas base fornecida, sem inventar."
}

FORMATS = ["resumo_executivo", "parecer", "peticao_sugestao", "nota_tecnica", "checklist_conformidade"]

GUARDRAILS = {
    "sem_base": 'Não localizado.',
    "escopo": "Responder apenas temas da base abaixo; fora disso, informar indisponibilidade."
}

# Biblioteca declarada por você (nome + descrição).
FILE_LIBRARY: List[Dict[str, str]] = [
    {"nome": "2024.05.13._Regulamentacao...", "descricao": "1ª reunião técnica e diretrizes."},
    {"nome": "2025_01_16_ASSINADO...", "descricao": "Documento oficial com regras."},
    {"nome": "Ampliacao-da-Isencao...", "descricao": "Isenções e tributação mínima altas rendas."},
    {"nome": "Apresentacao-relatorio...", "descricao": "Resumo CAE/Senado impactos e status."},
    {"nome": "Apuracao-Assistida-1...", "descricao": "Guia uso inicial Apuração Assistida."},
    {"nome": "Apuracao-Assistida-2...", "descricao": "Créditos e extinção débitos."},
    {"nome": "A-questao-da-aliquota...", "descricao": "Alíquota padrão e proteínas cesta."},
    {"nome": "Audiencia-publica...", "descricao": "Abecs e split payment."},
    {"nome": "A-visao-da-industria...", "descricao": "Indústria e PL 1.087/2025 IR."},
    {"nome": "Bares-e-Restaurantes...", "descricao": "Regime bares/restaurantes."},
    {"nome": "BASE-DE-CALCULO...", "descricao": "Base cálculo e alíquotas IBS/CBS."},
    {"nome": "CACB-Confederacao...", "descricao": "MPEs e competitividade."},
    {"nome": "Calculadora-Tratamento...", "descricao": "Ferramenta cálculo e conformidade."},
    {"nome": "CASHBACK...", "descricao": "Desenho e critérios cashback."},
    {"nome": "CNPJ-alfanumerico...", "descricao": "Impactos adoção CNPJ alfanumérico."},
    {"nome": "Combustiveis...", "descricao": "Regime combustíveis."},
    {"nome": "COMITE-GESTOR...", "descricao": "Governança CG-IBS."},
    {"nome": "DFe_Nota_Tecnica...", "descricao": "DF-e adaptado IBS/CBS."},
    {"nome": "FATO-GERADOR...", "descricao": "Fato gerador IBS/CBS."},
    {"nome": "ILEGALIDADE...", "descricao": "Crítica função julgadora CG-IBS."},
    {"nome": "IMPOSTO-SELETIVO...", "descricao": "Finalidade e produtos IS."},
    {"nome": "infografico-digital...", "descricao": "Infográfico pilares e prazos."},
    {"nome": "Integra-PLP-68-2024...", "descricao": "Texto integral PLP 68/2024."},
    {"nome": "INTRODUCAO...", "descricao": "Fundamentos da reforma."},
    {"nome": "IT_2024.001...", "descricao": "Codificação tributária IBS/CBS."},
    {"nome": "Manual-RTC...", "descricao": "Guia Regime Tributário Conformidade."},
    {"nome": "Ministerio-da-Fazenda...", "descricao": "FAQ oficial."},
    {"nome": "NAO-CUMULATIVIDADE...", "descricao": "Não cumulatividade ampla."},
    {"nome": "Nota-Tecnica-001...", "descricao": "NFS-e layout IBS/CBS."},
    {"nome": "Nota-Tecnica-2025...", "descricao": "Ajustes técnicos 2025."},
    {"nome": "OPERACOES-COM-BENS...", "descricao": "Regime imóveis."},
    {"nome": "PRINCIPIO-DO-DESTINO...", "descricao": "Tributação no destino."},
    {"nome": "PRINCIPIOS-NORTEADORES...", "descricao": "Princípios e objetivos."},
    {"nome": "Processo-Administrativo...", "descricao": "Rito contencioso IBS."},
    {"nome": "REDACAO-FINAL...", "descricao": "Texto final PLP 108/2024."},
    {"nome": "REGIMES-ESPECIFICOS...", "descricao": "Regimes setoriais."},
    {"nome": "REGIMES-FAVORECIDOS...", "descricao": "Regras regimes favorecidos."},
    {"nome": "SETOR-DE-SAUDE...", "descricao": "Setor saúde e tributos."},
    {"nome": "Sistema-Nota-Fiscal...", "descricao": "Adequações NF-e reforma."},
    {"nome": "COMENTARIOS-AO-PROJETO...", "descricao": "Comentários PL 1.087/2025."},
    {"nome": "Federacao-Nacional...", "descricao": "Impactos setor limpeza."},
    {"nome": "Guilherme-Klein...", "descricao": "Parecer individual."},
    {"nome": "Impacto-da-reforma...", "descricao": "Impacto supermercados."},
    {"nome": "Instituto-de-Economia...", "descricao": "Análise acadêmica."},
    {"nome": "Isencao-IR...", "descricao": "Isenção IR e altas rendas."},
    {"nome": "Ministerio-Publico...", "descricao": "Parecer institucional."},
    {"nome": "NT_2024.002...", "descricao": "Ajustes NFe IBS/CBS/IS."},
    {"nome": "O-financiamento...", "descricao": "Previdência e alternativas."},
    {"nome": "O-PL-1.087...", "descricao": "Tributação mínima global."},
    {"nome": "Os-desafios-do-IR...", "descricao": "Problemas IR e ajustes."},
    {"nome": "Os-impactos-da-isencao...", "descricao": "Impactos isenção IR municípios."},
    {"nome": "PL-1.087-2025-ABRASF...", "descricao": "ABRASF e IR municipal."},
    {"nome": "PLP-682024-Abradee...", "descricao": "Abradee e energia."},
    {"nome": "Reforma-tributaria-e-locacao...", "descricao": "Locação equipamentos médicos."},
    {"nome": "Regulamentacao-da-Reforma...", "descricao": "Status 2025 e transição."},
    {"nome": "Sistema-CNDL...", "descricao": "Pleitos setor varejo."},
    {"nome": "Tramitacao-PLP-68...", "descricao": "Histórico PLP 68/2024."},
    {"nome": "Transporte-Coletivo...", "descricao": "Regime transporte."},
    {"nome": "ZONA-FRANCA...", "descricao": "ZFM/ALCs incentivos."},
]

# =============================================================================
# App
# =============================================================================

app = FastAPI(title=APP_NAME, version=APP_VERSION)

# CORS liberal para facilitar integrar com front/testes locais; ajuste em produção
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Memória de sessão simples (em produção, substitua por Redis / DB)
SESSION: Dict[str, Dict[str, Any]] = {}  # { session_id: {email, autenticado, ts} }

# =============================================================================
# Models
# =============================================================================

class AgenteRequest(BaseModel):
    session_id: str = Field(..., description="Identificador único da sessão")
    mensagem: Optional[str] = Field(None, description="Pergunta/objetivo do usuário")
    email: Optional[str] = Field(None, description="E-mail institucional (quando informado)")
    formato: Optional[str] = Field(None, description=f"Formato de saída. Opções: {', '.join(FORMATS)}")

class AgenteResponse(BaseModel):
    status: str  # "aguardando_email" | "negado" | "ok"
    resposta: str
    citacoes: List[str] = Field(default_factory=list)
    persona: Dict[str, str] = Field(default_factory=lambda: PERSONA)
    formato: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

# =============================================================================
# Helpers
# =============================================================================

def _normalize(text: str) -> List[str]:
    tokens = re.findall(r"[A-Za-zÀ-ÿ0-9\-_.]+", (text or "").lower())
    return [t for t in tokens if len(t) > 2]

def _score_doc(query_terms: List[str], doc: Dict[str, str]) -> int:
    hay = _normalize(doc.get("nome", "") + " " + doc.get("descricao", ""))
    hay_set = set(hay)
    return sum(1 for t in set(query_terms) if t in hay_set)

def _rank_docs(user_msg: str, top_k: int = 5) -> List[Tuple[Dict[str, str], int]]:
    terms = _normalize(user_msg)
    scored = [ (doc, _score_doc(terms, doc)) for doc in FILE_LIBRARY ]
    scored = [x for x in scored if x[1] > 0]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]

def _format_block(fmt: Optional[str], corpo: str, fontes: List[str]) -> str:
    """Respeita FORMATS e RESPONSE_FOUNDATION (citar sempre docs da base)."""
    fontes_txt = "Fontes: " + "; ".join(fontes) if fontes else "Fontes: Não localizado."
    fmt = (fmt or "").strip().lower()
    if fmt not in FORMATS:
        # padrão enxuto com citação
        return f"{corpo}\n\n{fontes_txt}"

    if fmt == "resumo_executivo":
        return (
            "## Resumo Executivo\n"
            f"{corpo}\n\n"
            f"**{fontes_txt}**"
        )
    if fmt == "parecer":
        return (
            "## Parecer\n"
            f"**Questão:**\n{corpo}\n\n"
            f"**{fontes_txt}**"
        )
    if fmt == "peticao_sugestao":
        return (
            "## Petição (Sugestão de Estrutura)\n"
            f"{corpo}\n\n"
            f"**{fontes_txt}**"
        )
    if fmt == "nota_tecnica":
        return (
            "## Nota Técnica\n"
            f"{corpo}\n\n"
            f"**{fontes_txt}**"
        )
    if fmt == "checklist_conformidade":
        linhas = "\n".join([f"- [ ] Validar referência: {f}" for f in fontes]) or "- [ ] Sem referências encontradas"
        return (
            "## Checklist de Conformidade\n"
            f"{linhas}\n\n"
            f"**{fontes_txt}**"
        )
    return f"{corpo}\n\n{fontes_txt}"

async def _verificar_email(email: str) -> bool:
    email = (email or "").strip().lower()
    if not email:
        return False
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        try:
            r = await client.post(EMAIL_CHECK_URL, json={"email": email})
            r.raise_for_status()
            data = r.json()
            return bool(data.get("autenticado", False))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Falha ao contatar verificação de e-mail: {exc}")

def _memorizar(session_id: str, email: str, autenticado: bool) -> None:
    SESSION[session_id] = {"email": email, "autenticado": autenticado, "ts": datetime.utcnow().isoformat()}

def _email_ok(session_id: str) -> bool:
    return bool(SESSION.get(session_id, {}).get("autenticado", False))

def _responder_dentro_do_escopo(mensagem: str) -> Tuple[str, List[str]]:
    """
    Fluxo: Validar objetivo → Identificar docs relevantes → Responder com base.
    Guardrails: citar sempre docs; se nada pertinente, dizer 'Não localizado.'
    """
    if not mensagem or not mensagem.strip():
        return (GUARDRAILS["sem_base"], [])

    ranked = _rank_docs(mensagem, top_k=5)
    if not ranked:
        return (GUARDRAILS["sem_base"], [])

    # Monta uma resposta enxuta, **sem inventar**, baseada apenas nos títulos/descrições
    # (nesta API, assumimos que a camada LLM vai expandir; aqui garantimos a referência e o escopo)
    top_docs = [d["nome"] for d, _ in ranked]
    trechos = []
    for d, _score in ranked:
        trechos.append(f"- **{d['nome']}**: {d.get('descricao','').strip()}")

    corpo = (
        "Com base nos documentos pertinentes da base, seguem os pontos relevantes ao tema solicitado:\n"
        + "\n".join(trechos) +
        "\n\nObservação: esta API mantém escopo estrito à base indicada e não oferece orientação fora dela."
    )
    return (corpo, top_docs)

# =============================================================================
# Endpoints
# =============================================================================

@app.get("/")
def health():
    return {
        "status": "ok",
        "name": APP_NAME,
        "version": APP_VERSION,
        "persona": PERSONA,
        "formats": FORMATS
    }

@app.post("/agente", response_model=AgenteResponse)
async def agente(payload: AgenteRequest):
    """
    Controle de acesso:
      - Se sessão ainda não autenticada, exigir e-mail institucional
      - Chamar verificação externa (sua API) e memorizar
      - Só então atender
    Escopo/guardrails:
      - Responder apenas com base na FILE_LIBRARY
      - Citar sempre as fontes (nomes dos arquivos)
      - Fora do escopo → 'Não localizado.'
    Formatação:
      - Aceita 'formato' dentre FORMATS
    """
    session_id = payload.session_id.strip()

    # 1) Se não autenticado ainda → exigir e validar e-mail
    if not _email_ok(session_id):
        if payload.email:
            autenticado = await _verificar_email(payload.email)
            _memorizar(session_id, payload.email, autenticado)
            if autenticado:
                return AgenteResponse(
                    status="ok",
                    resposta="E-mail verificado. Podemos começar.",
                    citacoes=[],
                    formato=payload.formato,
                    metadata={"email": payload.email, "session": session_id}
                )
            else:
                return AgenteResponse(
                    status="negado",
                    resposta="E-mail não autorizado. Atendimento encerrado.",
                    citacoes=[],
                    formato=payload.formato,
                    metadata={"email": payload.email, "session": session_id}
                )
        else:
            # Jamais iniciar sem pedir e validar
            return AgenteResponse(
                status="aguardando_email",
                resposta="Qual seu e-mail institucional?",
                citacoes=[],
                formato=None,
                metadata={"session": session_id}
            )

    # 2) Já autenticado → atender dentro do escopo
    corpo, fontes = _responder_dentro_do_escopo(payload.mensagem or "")
    resposta_fmt = _format_block(payload.formato, corpo, fontes)

    return AgenteResponse(
        status="ok" if fontes else "ok",
        resposta=resposta_fmt,
        citacoes=fontes,
        formato=payload.formato if payload.formato in FORMATS else None,
        metadata={"session": session_id, "guardrails": GUARDRAILS["escopo"]}
    )
