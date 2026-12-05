from datetime import datetime, timezone
from ..extensions import db


class Proposta(db.Model):
    """Arquivo de proposta comercial gerado a partir de um orçamento."""
    __tablename__ = "propostas"

    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(30), unique=True, nullable=False, index=True)
    orcamento_id = db.Column(
        db.Integer, db.ForeignKey("orcamentos.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    arquivo = db.Column(db.String(80), nullable=False, unique=True)
    gerada_em = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc), index=True,
    )

    orcamento = db.relationship("Orcamento", back_populates="propostas")

    def __repr__(self):
        return f"<Proposta {self.numero}>"
