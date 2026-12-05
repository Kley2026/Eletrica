from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from ..extensions import db

CENTAVO = Decimal("0.01")


class Orcamento(db.Model):
    __tablename__ = "orcamentos"

    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(30), unique=True, nullable=True, index=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id", ondelete="RESTRICT"), nullable=False, index=True)
    status = db.Column(db.String(15), nullable=False, default="RASCUNHO", index=True)
    data_emissao = db.Column(db.Date, nullable=False)
    data_validade = db.Column(db.Date, nullable=True)
    desconto_percentual = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    condicoes_pagamento = db.Column(db.String(250), nullable=True)
    prazo_entrega = db.Column(db.String(150), nullable=True)
    observacoes = db.Column(db.Text, nullable=True)
    criado_em = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    atualizado_em = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    cliente = db.relationship("Cliente", backref=db.backref("orcamentos", lazy=True))
    itens = db.relationship(
        "OrcamentoItem", back_populates="orcamento",
        cascade="all, delete-orphan", order_by="OrcamentoItem.ordem, OrcamentoItem.id",
    )
    acompanhamentos = db.relationship(
        "AcompanhamentoOrcamento", back_populates="orcamento",
        cascade="all, delete-orphan",
        order_by=lambda: [
            AcompanhamentoOrcamento.data_contato.desc(),
            AcompanhamentoOrcamento.id.desc(),
        ],
    )
    propostas = db.relationship(
        "Proposta", back_populates="orcamento",
        cascade="all, delete-orphan", order_by="Proposta.gerada_em.desc()",
    )

    @property
    def subtotal(self):
        total = sum((item.valor_total for item in self.itens), Decimal("0.00"))
        return total.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def valor_desconto(self):
        desconto = self.subtotal * (Decimal(self.desconto_percentual or 0) / Decimal("100"))
        return desconto.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def total(self):
        return (self.subtotal - self.valor_desconto).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def custo_total(self):
        total = sum((item.custo_total for item in self.itens), Decimal("0.00"))
        return total.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def status_label(self):
        return {
            "RASCUNHO": "Rascunho", "ENVIADO": "Enviado",
            "APROVADO": "Aprovado", "RECUSADO": "Recusado",
            "CANCELADO": "Cancelado",
        }.get(self.status, self.status)

    def __repr__(self):
        return f"<Orcamento {self.numero or self.id}>"


class OrcamentoItem(db.Model):
    __tablename__ = "orcamento_itens"

    id = db.Column(db.Integer, primary_key=True)
    orcamento_id = db.Column(db.Integer, db.ForeignKey("orcamentos.id", ondelete="CASCADE"), nullable=False, index=True)
    catalogo_item_id = db.Column(db.Integer, db.ForeignKey("itens_catalogo.id", ondelete="SET NULL"), nullable=True, index=True)
    tipo = db.Column(db.String(10), nullable=False)
    codigo = db.Column(db.String(40), nullable=True)
    descricao = db.Column(db.String(180), nullable=False)
    unidade = db.Column(db.String(12), nullable=False, default="un")
    quantidade = db.Column(db.Numeric(12, 3), nullable=False)
    preco_unitario = db.Column(db.Numeric(12, 2), nullable=False)
    custo_unitario = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    ordem = db.Column(db.Integer, nullable=False, default=0)

    orcamento = db.relationship("Orcamento", back_populates="itens")
    item_catalogo = db.relationship("ItemCatalogo")

    @property
    def valor_total(self):
        valor = Decimal(self.quantidade or 0) * Decimal(self.preco_unitario or 0)
        return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def custo_total(self):
        valor = Decimal(self.quantidade or 0) * Decimal(self.custo_unitario or 0)
        return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)

    @property
    def tipo_label(self):
        return "Produto" if self.tipo == "PRODUTO" else "Serviço"

    def __repr__(self):
        return f"<OrcamentoItem {self.descricao!r}>"


class AcompanhamentoOrcamento(db.Model):
    """Registro de contato ou próxima ação ligado a um orçamento."""
    __tablename__ = "orcamento_acompanhamentos"

    id = db.Column(db.Integer, primary_key=True)
    orcamento_id = db.Column(
        db.Integer,
        db.ForeignKey("orcamentos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    canal = db.Column(db.String(15), nullable=False, default="TELEFONE")
    data_contato = db.Column(db.Date, nullable=False, default=date.today, index=True)
    descricao = db.Column(db.Text, nullable=False)
    proxima_acao = db.Column(db.String(180), nullable=True)
    data_proxima_acao = db.Column(db.Date, nullable=True, index=True)
    criado_em = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    orcamento = db.relationship("Orcamento", back_populates="acompanhamentos")

    @property
    def canal_label(self):
        return {
            "TELEFONE": "Telefone",
            "WHATSAPP": "WhatsApp",
            "EMAIL": "E-mail",
            "REUNIAO": "Reunião",
            "PRESENCIAL": "Presencial",
            "OUTRO": "Outro",
        }.get(self.canal, self.canal)

    def __repr__(self):
        return f"<AcompanhamentoOrcamento {self.id} orçamento={self.orcamento_id}>"
