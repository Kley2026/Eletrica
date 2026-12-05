from datetime import datetime, timezone
from decimal import Decimal
from ..extensions import db


class ItemCatalogo(db.Model):
    __tablename__ = "itens_catalogo"

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(10), nullable=False, index=True)  # PRODUTO ou SERVICO
    codigo = db.Column(db.String(40), nullable=True, unique=True, index=True)
    nome = db.Column(db.String(150), nullable=False, index=True)
    descricao = db.Column(db.Text, nullable=True)
    categoria = db.Column(db.String(100), nullable=True, index=True)
    unidade = db.Column(db.String(12), nullable=False, default="un")
    preco_custo = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    preco_venda = db.Column(db.Numeric(12, 2), nullable=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True, index=True)
    criado_em = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    atualizado_em = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    @property
    def lucro_bruto(self):
        return (self.preco_venda or Decimal("0.00")) - (self.preco_custo or Decimal("0.00"))

    @property
    def margem_lucro(self):
        venda = self.preco_venda or Decimal("0.00")
        if venda <= 0:
            return None
        return (self.lucro_bruto / venda) * Decimal("100")

    @property
    def tipo_label(self):
        return "Produto" if self.tipo == "PRODUTO" else "Serviço"

    def __repr__(self):
        return f"<ItemCatalogo {self.tipo} {self.nome!r}>"
