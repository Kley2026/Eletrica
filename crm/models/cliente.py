from datetime import datetime, timezone
from ..extensions import db


class Cliente(db.Model):
    __tablename__ = "clientes"

    id = db.Column(db.Integer, primary_key=True)
    # Campos legados mantidos para compatibilidade com o banco já criado.
    nome = db.Column(db.String(150), nullable=False, index=True)
    email = db.Column(db.String(150), nullable=True)
    telefone = db.Column(db.String(30), nullable=True)
    documento = db.Column(db.String(30), nullable=True, index=True)
    endereco = db.Column(db.String(250), nullable=True)
    observacoes = db.Column(db.Text, nullable=True)
    criado_em = db.Column(
        db.DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    # Campos adicionais do cadastro completo (adicionados por upgrade-db).
    tipo_pessoa = db.Column(db.String(2), nullable=False, default="PF")
    nome_fantasia = db.Column(db.String(150), nullable=True)
    whatsapp = db.Column(db.String(30), nullable=True)
    cep = db.Column(db.String(12), nullable=True)
    logradouro = db.Column(db.String(180), nullable=True)
    numero = db.Column(db.String(30), nullable=True)
    complemento = db.Column(db.String(120), nullable=True)
    bairro = db.Column(db.String(100), nullable=True)
    cidade = db.Column(db.String(100), nullable=True)
    estado = db.Column(db.String(2), nullable=True)

    @property
    def endereco_completo(self):
        partes = []
        linha = " ".join(p for p in [self.logradouro, self.numero] if p)
        if linha:
            partes.append(linha)
        if self.complemento:
            partes.append(self.complemento)
        if self.bairro:
            partes.append(self.bairro)
        cidade_uf = " / ".join(p for p in [self.cidade, self.estado] if p)
        if cidade_uf:
            partes.append(cidade_uf)
        if self.cep:
            partes.append(f"CEP {self.cep}")
        return ", ".join(partes) or self.endereco or "Não informado"

    @property
    def identificacao(self):
        return "Pessoa Jurídica" if self.tipo_pessoa == "PJ" else "Pessoa Física"

    def __repr__(self):
        return f"<Cliente {self.nome!r}>"
