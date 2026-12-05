import re
import uuid
from pathlib import Path
from xml.sax.saxutils import escape
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for, send_file
from sqlalchemy import or_, func, text
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image as RLImage
from ..extensions import db
from ..forms import (ClienteForm, CatalogoItemForm, OrcamentoForm, StatusOrcamentoForm, AcompanhamentoOrcamentoForm)
from ..models import Cliente, ItemCatalogo, Orcamento, OrcamentoItem, AcompanhamentoOrcamento, Proposta

main_bp = Blueprint("main", __name__)


def limpar_documento(valor):
    return re.sub(r"[^0-9A-Za-z]", "", (valor or "")).upper()


def documento_tem_formato_valido(tipo_pessoa, documento):
    if not documento:
        return True
    if tipo_pessoa == "PF":
        return len(documento) == 11 and documento.isdigit()
    return len(documento) == 14 and documento.isalnum()


def documento_duplicado(documento, ignorar_id=None):
    if not documento:
        return False
    clientes = Cliente.query.filter(Cliente.documento.isnot(None)).all()
    return any(
        limpar_documento(c.documento) == documento and c.id != ignorar_id
        for c in clientes
    )


def preencher_cliente(cliente, form):
    documento = limpar_documento(form.documento.data)
    cliente.tipo_pessoa = form.tipo_pessoa.data
    cliente.nome = (form.nome.data or "").strip()
    cliente.nome_fantasia = (form.nome_fantasia.data or "").strip() or None
    cliente.documento = documento or None
    cliente.email = (form.email.data or "").strip() or None
    cliente.telefone = (form.telefone.data or "").strip() or None
    cliente.whatsapp = (form.whatsapp.data or "").strip() or None
    cliente.cep = (form.cep.data or "").strip() or None
    cliente.logradouro = (form.logradouro.data or "").strip() or None
    cliente.numero = (form.numero.data or "").strip() or None
    cliente.complemento = (form.complemento.data or "").strip() or None
    cliente.bairro = (form.bairro.data or "").strip() or None
    cliente.cidade = (form.cidade.data or "").strip() or None
    cliente.estado = (form.estado.data or "").strip().upper() or None
    cliente.observacoes = (form.observacoes.data or "").strip() or None
    # Mantém também o campo legado preenchido para compatibilidade.
    partes = []
    linha = " ".join(p for p in [cliente.logradouro, cliente.numero] if p)
    if linha:
        partes.append(linha)
    for parte in [cliente.complemento, cliente.bairro]:
        if parte:
            partes.append(parte)
    cidade_uf = " / ".join(p for p in [cliente.cidade, cliente.estado] if p)
    if cidade_uf:
        partes.append(cidade_uf)
    if cliente.cep:
        partes.append(f"CEP {cliente.cep}")
    cliente.endereco = ", ".join(partes) or None


def validar_documento(form, ignorar_id=None):
    documento = limpar_documento(form.documento.data)
    if documento and not documento_tem_formato_valido(form.tipo_pessoa.data, documento):
        esperado = "11 números para CPF" if form.tipo_pessoa.data == "PF" else "14 caracteres para CNPJ"
        form.documento.errors.append(f"Formato inválido: informe {esperado}.")
        return False
    if documento and documento_duplicado(documento, ignorar_id):
        form.documento.errors.append("Já existe um cliente cadastrado com esse CPF/CNPJ.")
        return False
    return True


@main_bp.get("/")
def index():
    total_clientes = Cliente.query.count()
    total_produtos = ItemCatalogo.query.filter_by(tipo="PRODUTO").count()
    total_servicos = ItemCatalogo.query.filter_by(tipo="SERVICO").count()
    recentes = Cliente.query.order_by(Cliente.id.desc()).limit(5).all()
    return render_template("index.html", total_clientes=total_clientes, total_produtos=total_produtos, total_servicos=total_servicos, recentes=recentes)


@main_bp.get("/health")
def health():
    return {"status": "ok", "app": "CRM Elétrico"}


@main_bp.get("/teste-banco")
def teste_banco():
    try:
        db.session.execute(text("SELECT 1"))
        return {"status": "ok", "banco": "SQLite conectado"}
    except Exception as exc:
        return {"status": "erro", "mensagem": str(exc)}, 500


@main_bp.get("/clientes")
def clientes_lista():
    busca = request.args.get("q", "").strip()
    consulta = Cliente.query
    if busca:
        termo = f"%{busca}%"
        consulta = consulta.filter(or_(
            Cliente.nome.ilike(termo),
            Cliente.nome_fantasia.ilike(termo),
            Cliente.documento.ilike(termo),
            Cliente.email.ilike(termo),
            Cliente.telefone.ilike(termo),
            Cliente.cidade.ilike(termo),
        ))
    clientes = consulta.order_by(Cliente.nome.asc()).all()
    return render_template("clientes/index.html", clientes=clientes, busca=busca)


@main_bp.route("/clientes/novo", methods=["GET", "POST"])
def cliente_novo():
    form = ClienteForm()
    if form.validate_on_submit() and validar_documento(form):
        cliente = Cliente()
        preencher_cliente(cliente, form)
        db.session.add(cliente)
        db.session.commit()
        flash("Cliente cadastrado com sucesso.", "success")
        return redirect(url_for("main.clientes_lista"))
    return render_template("clientes/form.html", form=form, titulo="Novo cliente", cliente=None)


@main_bp.get("/clientes/<int:cliente_id>")
def cliente_detalhe(cliente_id):
    cliente = db.get_or_404(Cliente, cliente_id)
    return render_template("clientes/detalhe.html", cliente=cliente)


@main_bp.route("/clientes/<int:cliente_id>/editar", methods=["GET", "POST"])
def cliente_editar(cliente_id):
    cliente = db.get_or_404(Cliente, cliente_id)
    form = ClienteForm(obj=cliente)
    if form.validate_on_submit() and validar_documento(form, ignorar_id=cliente.id):
        preencher_cliente(cliente, form)
        db.session.commit()
        flash("Cadastro atualizado com sucesso.", "success")
        return redirect(url_for("main.cliente_detalhe", cliente_id=cliente.id))
    return render_template("clientes/form.html", form=form, titulo="Editar cliente", cliente=cliente)


@main_bp.post("/clientes/<int:cliente_id>/excluir")
def cliente_excluir(cliente_id):
    cliente = db.get_or_404(Cliente, cliente_id)
    # O token CSRF é validado pelo Flask-WTF no formulário da tela de detalhes.
    from flask_wtf.csrf import validate_csrf
    from wtforms.validators import ValidationError
    try:
        validate_csrf(request.form.get("csrf_token"))
    except ValidationError:
        flash("Não foi possível validar a solicitação. Atualize a página e tente novamente.", "error")
        return redirect(url_for("main.cliente_detalhe", cliente_id=cliente.id))
    db.session.delete(cliente)
    db.session.commit()
    flash("Cliente excluído.", "success")
    return redirect(url_for("main.clientes_lista"))


# -----------------------------------------------------------------------------
# Catálogo de produtos e serviços
# -----------------------------------------------------------------------------


@main_bp.app_template_filter("brl")
def formatar_brl(valor):
    """Formata valores Decimal no padrão monetário brasileiro."""
    try:
        numero = f"{Decimal(str(valor or 0)) :,.2f}"
    except Exception:
        numero = "0.00"
    return "R$ " + numero.replace(",", "X").replace(".", ",").replace("X", ".")


@main_bp.app_template_filter("percentual")
def formatar_percentual(valor):
    if valor is None:
        return "—"
    return f"{Decimal(str(valor)):.1f}%".replace(".", ",")


def _listar_itens_catalogo(tipo_fixo=None):
    busca = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().upper()
    consulta = ItemCatalogo.query

    if tipo_fixo:
        consulta = consulta.filter_by(tipo=tipo_fixo)
    if busca:
        termo = f"%{busca}%"
        consulta = consulta.filter(or_(
            ItemCatalogo.codigo.ilike(termo),
            ItemCatalogo.nome.ilike(termo),
            ItemCatalogo.descricao.ilike(termo),
            ItemCatalogo.categoria.ilike(termo),
            ItemCatalogo.unidade.ilike(termo),
        ))
    if status == "ATIVO":
        consulta = consulta.filter_by(ativo=True)
    elif status == "INATIVO":
        consulta = consulta.filter_by(ativo=False)

    itens = consulta.order_by(ItemCatalogo.tipo.asc(), ItemCatalogo.nome.asc()).all()
    titulo = "Produtos" if tipo_fixo == "PRODUTO" else "Serviços" if tipo_fixo == "SERVICO" else "Catálogo"
    return render_template(
        "catalogo/index.html", itens=itens, busca=busca, status=status,
        active_tipo=tipo_fixo, titulo=titulo,
    )


@main_bp.get("/catalogo")
def catalogo_lista():
    return _listar_itens_catalogo()


@main_bp.get("/produtos")
def produtos_lista():
    return _listar_itens_catalogo("PRODUTO")


@main_bp.get("/servicos")
def servicos_lista():
    return _listar_itens_catalogo("SERVICO")


def _codigo_catalogo_duplicado(codigo, ignorar_id=None):
    if not codigo:
        return False
    consulta = ItemCatalogo.query.filter(func.lower(ItemCatalogo.codigo) == codigo.lower())
    if ignorar_id is not None:
        consulta = consulta.filter(ItemCatalogo.id != ignorar_id)
    return db.session.query(consulta.exists()).scalar()


def _preencher_item_catalogo(item, form):
    item.tipo = form.tipo.data
    item.codigo = (form.codigo.data or "").strip().upper() or None
    item.nome = (form.nome.data or "").strip()
    item.descricao = (form.descricao.data or "").strip() or None
    item.categoria = (form.categoria.data or "").strip() or None
    item.unidade = form.unidade.data
    item.preco_custo = form.preco_custo.data or Decimal("0.00")
    item.preco_venda = form.preco_venda.data
    item.ativo = form.status.data == "ATIVO"


@main_bp.route("/catalogo/novo", methods=["GET", "POST"])
def catalogo_novo():
    tipo_inicial = request.args.get("tipo", "").upper()
    form = CatalogoItemForm()
    if request.method == "GET" and tipo_inicial in ("PRODUTO", "SERVICO"):
        form.tipo.data = tipo_inicial
    if form.validate_on_submit():
        codigo = (form.codigo.data or "").strip().upper()
        if _codigo_catalogo_duplicado(codigo):
            form.codigo.errors.append("Já existe um item cadastrado com esse código.")
        else:
            item = ItemCatalogo()
            _preencher_item_catalogo(item, form)
            db.session.add(item)
            db.session.commit()
            flash(f"{item.tipo_label} cadastrado com sucesso.", "success")
            return redirect(url_for("main.catalogo_lista"))
    return render_template("catalogo/form.html", form=form, titulo="Novo item", item=None)


@main_bp.get("/catalogo/<int:item_id>")
def catalogo_detalhe(item_id):
    item = db.get_or_404(ItemCatalogo, item_id)
    return render_template("catalogo/detalhe.html", item=item)


@main_bp.route("/catalogo/<int:item_id>/editar", methods=["GET", "POST"])
def catalogo_editar(item_id):
    item = db.get_or_404(ItemCatalogo, item_id)
    form = CatalogoItemForm(obj=item)
    if request.method == "GET":
        form.status.data = "ATIVO" if item.ativo else "INATIVO"
    if form.validate_on_submit():
        codigo = (form.codigo.data or "").strip().upper()
        if _codigo_catalogo_duplicado(codigo, ignorar_id=item.id):
            form.codigo.errors.append("Já existe outro item cadastrado com esse código.")
        else:
            _preencher_item_catalogo(item, form)
            db.session.commit()
            flash("Item atualizado com sucesso.", "success")
            return redirect(url_for("main.catalogo_detalhe", item_id=item.id))
    return render_template("catalogo/form.html", form=form, titulo="Editar item", item=item)


@main_bp.post("/catalogo/<int:item_id>/excluir")
def catalogo_excluir(item_id):
    item = db.get_or_404(ItemCatalogo, item_id)
    nome = item.nome
    db.session.delete(item)
    db.session.commit()
    flash(f"Item '{nome}' excluído do catálogo.", "success")
    return redirect(url_for("main.catalogo_lista"))


# -----------------------------------------------------------------------------
# FASE 4 — Orçamentos
# -----------------------------------------------------------------------------

CENTAVO = Decimal("0.01")


def _clientes_para_orcamento(form):
    clientes = Cliente.query.order_by(Cliente.nome.asc()).all()
    form.cliente_id.choices = [(0, "Selecione um cliente")] + [
        (cliente.id, cliente.nome_fantasia or cliente.nome) for cliente in clientes
    ]
    return clientes


def _decimal_local(valor, campo):
    texto = str(valor or "").strip().replace("R$", "").replace(" ", "")
    if not texto:
        raise ValueError(f"Informe {campo}.")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        raise ValueError(f"O valor de {campo} não é válido.")
    if not numero.is_finite():
        raise ValueError(f"O valor de {campo} não é válido.")
    return numero


def _linhas_postadas():
    ids = request.form.getlist("item_catalogo_id")
    quantidades = request.form.getlist("quantidade")
    precos = request.form.getlist("preco_unitario")
    linhas = []
    erros = []
    for indice, item_id_raw in enumerate(ids):
        quantidade_raw = quantidades[indice] if indice < len(quantidades) else ""
        preco_raw = precos[indice] if indice < len(precos) else ""
        if not item_id_raw:
            # Ignora a linha inicial vazia (quantidade 1 e preço em branco).
            if not preco_raw and (not quantidade_raw or quantidade_raw.strip() in {"1", "1.0", "1.00", "1.000"}):
                continue
            if not (quantidade_raw or preco_raw):
                continue
            erros.append(f"Selecione um produto ou serviço na linha {indice + 1}.")
            continue
        try:
            item_id = int(item_id_raw)
        except (TypeError, ValueError):
            erros.append(f"O item da linha {indice + 1} é inválido.")
            continue
        item = db.session.get(ItemCatalogo, item_id)
        if item is None:
            erros.append(f"O item selecionado na linha {indice + 1} não existe mais no catálogo.")
            continue
        if not item.ativo:
            # Permite manter no orçamento em edição itens que já estavam selecionados,
            # mas impede adicionar itens inativos a um novo orçamento.
            ids_antigos = set()
            if request.view_args and request.view_args.get("orcamento_id"):
                orçamento_atual = db.session.get(Orcamento, request.view_args["orcamento_id"])
                if orçamento_atual:
                    ids_antigos = {linha.catalogo_item_id for linha in orçamento_atual.itens}
            if item.id not in ids_antigos:
                erros.append(f"O item '{item.nome}' está inativo e não pode ser adicionado.")
                continue
        try:
            quantidade = _decimal_local(quantidade_raw, f"quantidade da linha {indice + 1}")
            preco = _decimal_local(preco_raw, f"preço unitário da linha {indice + 1}")
            if quantidade <= 0 or quantidade > Decimal("999999.999"):
                raise ValueError(f"A quantidade da linha {indice + 1} deve ser maior que zero.")
            if preco < 0 or preco > Decimal("9999999999.99"):
                raise ValueError(f"O preço da linha {indice + 1} não pode ser negativo ou exceder o limite.")
            quantidade = quantidade.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            preco = preco.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        except ValueError as exc:
            erros.append(str(exc))
            continue
        linhas.append(OrcamentoItem(
            catalogo_item_id=item.id,
            tipo=item.tipo,
            codigo=item.codigo,
            descricao=item.nome,
            unidade=item.unidade,
            quantidade=quantidade,
            preco_unitario=preco,
            custo_unitario=Decimal(item.preco_custo or 0).quantize(CENTAVO),
            ordem=len(linhas),
        ))
    if not linhas and not erros:
        erros.append("Adicione pelo menos um produto ou serviço ao orçamento.")
    return linhas, erros


def _catalogo_para_formulario():
    itens = ItemCatalogo.query.order_by(ItemCatalogo.tipo.asc(), ItemCatalogo.nome.asc()).all()
    return [{
        "id": item.id,
        "tipo": item.tipo,
        "codigo": item.codigo or "",
        "nome": item.nome,
        "unidade": item.unidade,
        "preco_venda": str(item.preco_venda or 0),
        "ativo": bool(item.ativo),
    } for item in itens]


def _linhas_iniciais(orcamento=None):
    if request.method == "POST":
        ids = request.form.getlist("item_catalogo_id")
        quantidades = request.form.getlist("quantidade")
        precos = request.form.getlist("preco_unitario")
        return [{
            "item_id": ids[i] if i < len(ids) else "",
            "quantidade": quantidades[i] if i < len(quantidades) else "1",
            "preco_unitario": precos[i] if i < len(precos) else "",
            "descricao": "",
        } for i in range(max(len(ids), len(quantidades), len(precos)))]
    if orcamento is not None:
        return [{
            "item_id": linha.catalogo_item_id or "",
            "quantidade": str(linha.quantidade),
            "preco_unitario": str(linha.preco_unitario),
            "descricao": linha.descricao,
        } for linha in orcamento.itens]
    return [{"item_id": "", "quantidade": "1", "preco_unitario": "", "descricao": ""}]


def _preencher_orcamento(orcamento, form, linhas):
    orcamento.cliente_id = form.cliente_id.data
    orcamento.data_emissao = form.data_emissao.data
    orcamento.data_validade = form.data_validade.data
    orcamento.status = form.status.data
    orcamento.desconto_percentual = form.desconto_percentual.data or Decimal("0.00")
    orcamento.condicoes_pagamento = (form.condicoes_pagamento.data or "").strip() or None
    orcamento.prazo_entrega = (form.prazo_entrega.data or "").strip() or None
    orcamento.observacoes = (form.observacoes.data or "").strip() or None
    orcamento.itens.clear()
    for linha in linhas:
        orcamento.itens.append(linha)


def _render_form_orcamento(form, titulo, orcamento=None, linhas=None):
    clientes = _clientes_para_orcamento(form)
    catalogo = _catalogo_para_formulario()
    return render_template(
        "orcamentos/form.html", form=form, titulo=titulo, orcamento=orcamento,
        clientes=clientes, catalogo_json=catalogo,
        linhas_iniciais=linhas if linhas is not None else _linhas_iniciais(orcamento),
    )


@main_bp.get("/orcamentos")
def orcamentos_lista():
    busca = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().upper()
    cliente_raw = request.args.get("cliente_id", "").strip()
    inicio_raw = request.args.get("data_inicio", "").strip()
    fim_raw = request.args.get("data_fim", "").strip()

    consulta = Orcamento.query.join(Cliente)
    if busca:
        termo = f"%{busca}%"
        consulta = consulta.filter(or_(
            Orcamento.numero.ilike(termo), Cliente.nome.ilike(termo),
            Cliente.nome_fantasia.ilike(termo),
        ))
    if status in {"RASCUNHO", "ENVIADO", "APROVADO", "RECUSADO", "CANCELADO"}:
        consulta = consulta.filter(Orcamento.status == status)

    cliente_id = None
    if cliente_raw:
        try:
            cliente_id = int(cliente_raw)
            consulta = consulta.filter(Orcamento.cliente_id == cliente_id)
        except ValueError:
            flash("O filtro de cliente informado é inválido.", "error")

    data_inicio = None
    data_fim = None
    try:
        data_inicio = date.fromisoformat(inicio_raw) if inicio_raw else None
        data_fim = date.fromisoformat(fim_raw) if fim_raw else None
    except ValueError:
        flash("Informe um período válido para filtrar os orçamentos.", "error")
        data_inicio = data_fim = None
    if data_inicio:
        consulta = consulta.filter(Orcamento.data_emissao >= data_inicio)
    if data_fim:
        consulta = consulta.filter(Orcamento.data_emissao <= data_fim)
    if data_inicio and data_fim and data_fim < data_inicio:
        flash("A data final do filtro não pode ser anterior à data inicial.", "error")
        consulta = Orcamento.query.join(Cliente)
        if busca:
            termo = f"%{busca}%"
            consulta = consulta.filter(or_(
                Orcamento.numero.ilike(termo), Cliente.nome.ilike(termo),
                Cliente.nome_fantasia.ilike(termo),
            ))
        if status in {"RASCUNHO", "ENVIADO", "APROVADO", "RECUSADO", "CANCELADO"}:
            consulta = consulta.filter(Orcamento.status == status)
        if cliente_id:
            consulta = consulta.filter(Orcamento.cliente_id == cliente_id)

    orcamentos = consulta.order_by(Orcamento.id.desc()).all()
    clientes_filtro = Cliente.query.order_by(Cliente.nome.asc()).all()
    return render_template(
        "orcamentos/index.html", orcamentos=orcamentos, busca=busca, status=status,
        clientes_filtro=clientes_filtro, cliente_id=cliente_raw,
        data_inicio=inicio_raw, data_fim=fim_raw,
    )


@main_bp.get("/gestao-comercial")
def gestao_comercial():
    hoje = date.today()
    limite = hoje + timedelta(days=7)
    orcamentos = Orcamento.query.order_by(Orcamento.id.desc()).all()
    status_codes = ["RASCUNHO", "ENVIADO", "APROVADO", "RECUSADO", "CANCELADO"]
    status_counts = {codigo: sum(1 for o in orcamentos if o.status == codigo) for codigo in status_codes}

    aprovados = [o for o in orcamentos if o.status == "APROVADO"]
    recusados = [o for o in orcamentos if o.status == "RECUSADO"]
    em_aberto = [o for o in orcamentos if o.status in {"RASCUNHO", "ENVIADO"}]
    respondidos = len(aprovados) + len(recusados)
    taxa_aprovacao = (Decimal(len(aprovados)) / Decimal(respondidos) * Decimal("100")) if respondidos else Decimal("0")

    vencidos = [o for o in em_aberto if o.data_validade and o.data_validade < hoje]
    vencendo = [o for o in em_aberto if o.data_validade and hoje <= o.data_validade <= limite]
    vencidos.sort(key=lambda o: o.data_validade or date.max)
    vencendo.sort(key=lambda o: o.data_validade or date.max)

    acompanhamentos_pendentes = AcompanhamentoOrcamento.query.join(Orcamento).filter(
        AcompanhamentoOrcamento.data_proxima_acao.isnot(None),
        AcompanhamentoOrcamento.data_proxima_acao <= limite,
        Orcamento.status.in_(["RASCUNHO", "ENVIADO"]),
    ).order_by(AcompanhamentoOrcamento.data_proxima_acao.asc()).limit(12).all()

    valor_em_aberto = sum((o.total for o in em_aberto), Decimal("0.00"))
    valor_aprovado = sum((o.total for o in aprovados), Decimal("0.00"))
    valor_total = sum((o.total for o in orcamentos if o.status != "CANCELADO"), Decimal("0.00"))

    return render_template(
        "comercial/index.html", hoje=hoje, total_orcamentos=len(orcamentos),
        total_em_aberto=len(em_aberto), total_aprovados=len(aprovados),
        taxa_aprovacao=taxa_aprovacao, valor_em_aberto=valor_em_aberto,
        valor_aprovado=valor_aprovado, valor_total=valor_total,
        status_counts=status_counts, status_codes=status_codes,
        vencidos=vencidos[:8], vencendo=vencendo[:8],
        acompanhamentos_pendentes=acompanhamentos_pendentes,
        recentes=orcamentos[:8],
    )


@main_bp.route("/orcamentos/novo", methods=["GET", "POST"])
def orcamento_novo():
    form = OrcamentoForm()
    clientes = _clientes_para_orcamento(form)
    if not clientes:
        flash("Cadastre pelo menos um cliente antes de criar um orçamento.", "error")
    if form.validate_on_submit():
        if not db.session.get(Cliente, form.cliente_id.data):
            flash("Selecione um cliente válido.", "error")
            return _render_form_orcamento(form, "Novo orçamento")
        if form.data_validade.data and form.data_validade.data < form.data_emissao.data:
            flash("A validade não pode ser anterior à data de emissão.", "error")
            return _render_form_orcamento(form, "Novo orçamento")
        linhas, erros = _linhas_postadas()
        if erros:
            for erro in erros:
                flash(erro, "error")
            return _render_form_orcamento(form, "Novo orçamento")
        orcamento = Orcamento()
        _preencher_orcamento(orcamento, form, linhas)
        try:
            db.session.add(orcamento)
            db.session.flush()
            orcamento.numero = f"ORC-{orcamento.data_emissao.year}-{orcamento.id:06d}"
            db.session.commit()
            flash(f"Orçamento {orcamento.numero} criado com sucesso.", "success")
            return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))
        except Exception:
            db.session.rollback()
            flash("Não foi possível salvar o orçamento. Verifique os dados e tente novamente.", "error")
            current_app.logger.exception("Falha ao criar orçamento")
    return _render_form_orcamento(form, "Novo orçamento")


def _texto_pdf(valor):
    """Escapa texto do banco para uso seguro em Paragraph (ReportLab)."""
    return escape(str(valor or "")).replace("\n", "<br/>")


def _formatar_data_pdf(valor):
    return valor.strftime("%d/%m/%Y") if valor else "Não definida"


def _gerar_pdf_proposta(orcamento, proposta, destino):
    """Gera o PDF com os dados atuais do orçamento e a identidade configurada."""
    azul = colors.HexColor("#173B5B")
    azul_claro = colors.HexColor("#EAF1F6")
    dourado = colors.HexColor("#E7B64B")
    cinza = colors.HexColor("#657789")
    estilos = getSampleStyleSheet()
    estilos.add(ParagraphStyle(
        name="Marca", parent=estilos["Title"], fontName="Helvetica-Bold",
        fontSize=17, leading=20, textColor=colors.white, alignment=TA_LEFT,
        spaceAfter=2,
    ))
    estilos.add(ParagraphStyle(
        name="SubMarca", parent=estilos["Normal"], fontSize=8, leading=11,
        textColor=colors.HexColor("#D8E3EC"),
    ))
    estilos.add(ParagraphStyle(
        name="Secao", parent=estilos["Heading2"], fontName="Helvetica-Bold",
        fontSize=10, leading=13, textColor=azul, spaceBefore=10, spaceAfter=6,
    ))
    estilos.add(ParagraphStyle(
        name="CorpoCRM", parent=estilos["BodyText"], fontName="Helvetica",
        fontSize=8.5, leading=12, textColor=colors.HexColor("#263B4D"),
    ))
    estilos.add(ParagraphStyle(
        name="PequenoCRM", parent=estilos["BodyText"], fontSize=7.5,
        leading=10, textColor=cinza,
    ))
    estilos.add(ParagraphStyle(
        name="TabelaCab", parent=estilos["BodyText"], fontName="Helvetica-Bold",
        fontSize=7.5, leading=9, textColor=colors.white,
    ))
    estilos.add(ParagraphStyle(
        name="Tabela", parent=estilos["BodyText"], fontSize=7.5,
        leading=10, textColor=colors.HexColor("#263B4D"),
    ))
    estilos.add(ParagraphStyle(
        name="Total", parent=estilos["BodyText"], fontName="Helvetica-Bold",
        fontSize=12, leading=15, textColor=azul, alignment=TA_RIGHT,
    ))

    empresa = current_app.config.get("EMPRESA_NOME") or "PRIMESERV"
    contato = [
        current_app.config.get("EMPRESA_DOCUMENTO"),
        current_app.config.get("EMPRESA_TELEFONE"),
        current_app.config.get("EMPRESA_EMAIL"),
        current_app.config.get("EMPRESA_ENDERECO"),
        current_app.config.get("EMPRESA_SITE"),
    ]
    contato = [str(x).strip() for x in contato if str(x or "").strip()]

    doc = SimpleDocTemplate(
        str(destino), pagesize=A4, rightMargin=17*mm, leftMargin=17*mm,
        topMargin=15*mm, bottomMargin=18*mm,
        title=f"Proposta {proposta.numero}", author=empresa,
    )
    story = []
    caminho_logo = Path(current_app.root_path) / ".." / "static" / "img" / "primeserv-logo.png"
    caminho_logo = caminho_logo.resolve()
    if caminho_logo.exists():
        marca = RLImage(str(caminho_logo), width=53*mm, height=16*mm, kind="proportional")
        marca.hAlign = "LEFT"
        bloco_marca = [marca, Paragraph("PROPOSTA COMERCIAL DE FORNECIMENTO E SERVIÇOS", estilos["SubMarca"])]
    else:
        bloco_marca = [Paragraph(_texto_pdf(empresa).upper(), estilos["Marca"]),
                       Paragraph("PROPOSTA COMERCIAL DE FORNECIMENTO E SERVIÇOS", estilos["SubMarca"])]
    cabecalho = Table([[
        bloco_marca,
        [Paragraph(f"<b>{_texto_pdf(proposta.numero)}</b>", ParagraphStyle(
            "NumProp", parent=estilos["CorpoCRM"], fontName="Helvetica-Bold",
            fontSize=10, leading=13, textColor=colors.white, alignment=TA_RIGHT)),
         Paragraph(f"Emissão: {_formatar_data_pdf(orcamento.data_emissao)}", ParagraphStyle(
            "DataProp", parent=estilos["SubMarca"], alignment=TA_RIGHT))]
    ]], colWidths=[112*mm, 64*mm])
    cabecalho.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), azul), ("BOX", (0,0), (-1,-1), 0, azul),
        ("LINEBELOW", (0,0), (-1,-1), 3, dourado),
        ("LEFTPADDING", (0,0), (-1,-1), 12), ("RIGHTPADDING", (0,0), (-1,-1), 12),
        ("TOPPADDING", (0,0), (-1,-1), 12), ("BOTTOMPADDING", (0,0), (-1,-1), 12),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
    ]))
    story += [cabecalho, Spacer(1, 8*mm)]
    if contato:
        story += [Paragraph("  •  ".join(_texto_pdf(x) for x in contato), estilos["PequenoCRM"]), Spacer(1, 3*mm)]

    cliente = orcamento.cliente
    nome_cliente = cliente.nome_fantasia or cliente.nome
    dados_cliente = [
        [Paragraph("<b>CLIENTE</b>", estilos["PequenoCRM"]), Paragraph("<b>DOCUMENTO</b>", estilos["PequenoCRM"])],
        [Paragraph(_texto_pdf(nome_cliente), estilos["CorpoCRM"]), Paragraph(_texto_pdf(cliente.documento or "Não informado"), estilos["CorpoCRM"])],
        [Paragraph("<b>E-MAIL / TELEFONE</b>", estilos["PequenoCRM"]), Paragraph("<b>ENDEREÇO</b>", estilos["PequenoCRM"])],
        [Paragraph(_texto_pdf(" / ".join(x for x in [cliente.email, cliente.telefone, cliente.whatsapp] if x) or "Não informado"), estilos["CorpoCRM"]), Paragraph(_texto_pdf(cliente.endereco_completo), estilos["CorpoCRM"])],
    ]
    tabela_cliente = Table(dados_cliente, colWidths=[88*mm, 88*mm])
    tabela_cliente.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#F7F9FB")),
        ("BOX", (0,0), (-1,-1), .6, colors.HexColor("#DCE5EC")),
        ("INNERGRID", (0,0), (-1,-1), .35, colors.HexColor("#E3E9EE")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 8), ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    story += [Paragraph("DADOS DO CLIENTE", estilos["Secao"]), tabela_cliente]
    story += [Paragraph("ITENS E SERVIÇOS", estilos["Secao"])]

    linhas = [[
        Paragraph("DESCRIÇÃO", estilos["TabelaCab"]),
        Paragraph("UN.", estilos["TabelaCab"]),
        Paragraph("QTD.", estilos["TabelaCab"]),
        Paragraph("VALOR UNIT.", estilos["TabelaCab"]),
        Paragraph("TOTAL", estilos["TabelaCab"]),
    ]]
    for item in orcamento.itens:
        qtd = f"{Decimal(item.quantidade):,.3f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")
        linhas.append([
            Paragraph(_texto_pdf(item.descricao), estilos["Tabela"]),
            Paragraph(_texto_pdf(item.unidade), estilos["Tabela"]),
            Paragraph(qtd, estilos["Tabela"]),
            Paragraph(formatar_brl(item.preco_unitario), estilos["Tabela"]),
            Paragraph(f"<b>{formatar_brl(item.valor_total)}</b>", estilos["Tabela"]),
        ])
    tabela_itens = Table(linhas, colWidths=[82*mm, 14*mm, 18*mm, 30*mm, 32*mm], repeatRows=1)
    tabela_itens.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), azul), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F7F9FB")]),
        ("GRID", (0,0), (-1,-1), .35, colors.HexColor("#DCE5EC")),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ("LEFTPADDING", (0,0), (-1,-1), 6), ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story += [tabela_itens]

    totais = [
        ["Subtotal", formatar_brl(orcamento.subtotal)],
        [f"Desconto ({str(orcamento.desconto_percentual).replace('.', ',')}%)", formatar_brl(orcamento.valor_desconto)],
        ["TOTAL DA PROPOSTA", formatar_brl(orcamento.total)],
    ]
    tabela_totais = Table(totais, colWidths=[54*mm, 42*mm], hAlign="RIGHT")
    tabela_totais.setStyle(TableStyle([
        ("ALIGN", (1,0), (1,-1), "RIGHT"), ("FONTNAME", (0,0), (-1,-2), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 8), ("TEXTCOLOR", (0,0), (-1,-2), cinza),
        ("LINEABOVE", (0,-1), (-1,-1), 1, dourado), ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,-1), (-1,-1), 10), ("TEXTCOLOR", (0,-1), (-1,-1), azul),
        ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    story += [Spacer(1, 4*mm), tabela_totais]

    story.append(Paragraph("CONDIÇÕES COMERCIAIS", estilos["Secao"]))
    condicoes = [
        [Paragraph("<b>Validade</b>", estilos["PequenoCRM"]), Paragraph("<b>Pagamento</b>", estilos["PequenoCRM"]), Paragraph("<b>Prazo de execução / entrega</b>", estilos["PequenoCRM"])],
        [Paragraph(_formatar_data_pdf(orcamento.data_validade), estilos["CorpoCRM"]), Paragraph(_texto_pdf(orcamento.condicoes_pagamento or "A combinar"), estilos["CorpoCRM"]), Paragraph(_texto_pdf(orcamento.prazo_entrega or "A combinar"), estilos["CorpoCRM"])],
    ]
    tabela_condicoes = Table(condicoes, colWidths=[45*mm, 70*mm, 61*mm])
    tabela_condicoes.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), azul_claro), ("BOX", (0,0), (-1,-1), .5, colors.HexColor("#DCE5EC")),
        ("INNERGRID", (0,0), (-1,-1), .3, colors.HexColor("#DCE5EC")),
        ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 7),
        ("RIGHTPADDING", (0,0), (-1,-1), 7), ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story.append(tabela_condicoes)
    if orcamento.observacoes:
        story += [Paragraph("ESCOPO E OBSERVAÇÕES", estilos["Secao"]), Paragraph(_texto_pdf(orcamento.observacoes), estilos["CorpoCRM"])]
    story += [Spacer(1, 12*mm), Paragraph("Agradecemos a oportunidade. Permanecemos à disposição para esclarecer quaisquer dúvidas.", estilos["CorpoCRM"]), Spacer(1, 15*mm)]

    assinatura = Table([
        ["", ""],
        [Paragraph("________________________________________<br/><b>Responsável pela contratação</b>", estilos["PequenoCRM"]), Paragraph("________________________________________<br/><b>Responsável comercial</b>", estilos["PequenoCRM"])],
    ], colWidths=[88*mm, 88*mm])
    assinatura.setStyle(TableStyle([("ALIGN", (0,0), (-1,-1), "CENTER"), ("TOPPADDING", (0,0), (-1,-1), 5)]))
    story.append(KeepTogether(assinatura))

    def rodape(canvas, documento):
        canvas.saveState()
        largura, altura = A4
        canvas.setStrokeColor(dourado)
        canvas.setLineWidth(1.2)
        canvas.line(17*mm, 13*mm, largura-17*mm, 13*mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(cinza)
        canvas.drawString(17*mm, 8*mm, f"{empresa}  •  {proposta.numero}")
        canvas.drawRightString(largura-17*mm, 8*mm, f"Página {documento.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=rodape, onLaterPages=rodape)


@main_bp.post("/orcamentos/<int:orcamento_id>/propostas/gerar")
def proposta_gerar(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    if not orcamento.itens:
        flash("Adicione itens ao orçamento antes de gerar a proposta.", "error")
        return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))
    try:
        pasta = Path(current_app.instance_path) / "propostas"
        pasta.mkdir(parents=True, exist_ok=True)
        nome_arquivo = f"{uuid.uuid4().hex}.pdf"
        proposta = Proposta(
            numero="PENDENTE", orcamento=orcamento, arquivo=nome_arquivo,
        )
        db.session.add(proposta)
        db.session.flush()
        proposta.numero = f"PROP-{date.today().year}-{proposta.id:06d}"
        destino = pasta / nome_arquivo
        _gerar_pdf_proposta(orcamento, proposta, destino)
        db.session.commit()
        flash(f"Proposta {proposta.numero} gerada com sucesso.", "success")
        return redirect(url_for("main.proposta_pdf", proposta_id=proposta.id))
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao gerar proposta PDF")
        try:
            if 'destino' in locals() and destino.exists():
                destino.unlink()
        except OSError:
            current_app.logger.warning("Não foi possível remover PDF incompleto.")
        flash("Não foi possível gerar a proposta. Confira os dados e tente novamente.", "error")
        return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))


@main_bp.get("/propostas")
def propostas_lista():
    propostas = Proposta.query.join(Orcamento).join(Cliente).order_by(Proposta.gerada_em.desc()).all()
    return render_template("propostas/index.html", propostas=propostas)


@main_bp.get("/propostas/<int:proposta_id>/pdf")
def proposta_pdf(proposta_id):
    proposta = db.get_or_404(Proposta, proposta_id)
    caminho = Path(current_app.instance_path) / "propostas" / proposta.arquivo
    if not caminho.is_file():
        flash("O arquivo PDF desta proposta não foi encontrado. Gere uma nova versão.", "error")
        return redirect(url_for("main.orcamento_detalhe", orcamento_id=proposta.orcamento_id))
    return send_file(
        caminho, mimetype="application/pdf", as_attachment=True,
        download_name=f"{proposta.numero}.pdf", conditional=True,
    )


@main_bp.get("/orcamentos/<int:orcamento_id>")
def orcamento_detalhe(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    status_form = StatusOrcamentoForm(status=orcamento.status)
    acompanhamento_form = AcompanhamentoOrcamentoForm()
    return render_template(
        "orcamentos/detalhe.html", orcamento=orcamento,
        status_form=status_form, acompanhamento_form=acompanhamento_form,
    )


@main_bp.post("/orcamentos/<int:orcamento_id>/status")
def orcamento_alterar_status(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    form = StatusOrcamentoForm()
    if form.validate_on_submit():
        orcamento.status = form.status.data
        db.session.commit()
        flash(f"Situação do orçamento {orcamento.numero} atualizada para {orcamento.status_label}.", "success")
    else:
        for erros in form.errors.values():
            for erro in erros:
                flash(erro, "error")
    return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))


@main_bp.post("/orcamentos/<int:orcamento_id>/acompanhamentos")
def orcamento_registrar_acompanhamento(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    form = AcompanhamentoOrcamentoForm()
    if form.validate_on_submit():
        if form.data_proxima_acao.data and form.data_proxima_acao.data < form.data_contato.data:
            flash("A próxima ação não pode ter data anterior à data do contato.", "error")
            return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))
        acompanhamento = AcompanhamentoOrcamento(
            canal=form.canal.data,
            data_contato=form.data_contato.data,
            descricao=(form.descricao.data or "").strip(),
            proxima_acao=(form.proxima_acao.data or "").strip() or None,
            data_proxima_acao=form.data_proxima_acao.data,
        )
        orcamento.acompanhamentos.append(acompanhamento)
        db.session.commit()
        flash("Acompanhamento registrado com sucesso.", "success")
    else:
        for erros in form.errors.values():
            for erro in erros:
                flash(erro, "error")
    return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))


@main_bp.route("/orcamentos/<int:orcamento_id>/editar", methods=["GET", "POST"])
def orcamento_editar(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    form = OrcamentoForm(obj=orcamento)
    _clientes_para_orcamento(form)
    if form.validate_on_submit():
        if not db.session.get(Cliente, form.cliente_id.data):
            flash("Selecione um cliente válido.", "error")
            return _render_form_orcamento(form, "Editar orçamento", orcamento)
        if form.data_validade.data and form.data_validade.data < form.data_emissao.data:
            flash("A validade não pode ser anterior à data de emissão.", "error")
            return _render_form_orcamento(form, "Editar orçamento", orcamento)
        linhas, erros = _linhas_postadas()
        if erros:
            for erro in erros:
                flash(erro, "error")
            return _render_form_orcamento(form, "Editar orçamento", orcamento)
        try:
            _preencher_orcamento(orcamento, form, linhas)
            db.session.commit()
            flash(f"Orçamento {orcamento.numero} atualizado com sucesso.", "success")
            return redirect(url_for("main.orcamento_detalhe", orcamento_id=orcamento.id))
        except Exception:
            db.session.rollback()
            flash("Não foi possível atualizar o orçamento. Tente novamente.", "error")
            current_app.logger.exception("Falha ao editar orçamento")
    return _render_form_orcamento(form, "Editar orçamento", orcamento)


@main_bp.post("/orcamentos/<int:orcamento_id>/excluir")
def orcamento_excluir(orcamento_id):
    orcamento = db.get_or_404(Orcamento, orcamento_id)
    numero = orcamento.numero or f"#{orcamento.id}"
    db.session.delete(orcamento)
    db.session.commit()
    flash(f"Orçamento {numero} excluído.", "success")
    return redirect(url_for("main.orcamentos_lista"))
