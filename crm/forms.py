from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import (
    StringField, SelectField, TextAreaField, SubmitField, DecimalField, DateField
)
from wtforms.widgets import TextInput
from wtforms.validators import (
    DataRequired, Email, Length, Optional, InputRequired, NumberRange
)


class ClienteForm(FlaskForm):
    tipo_pessoa = SelectField(
        "Tipo de pessoa", choices=[("PF", "Pessoa física"), ("PJ", "Pessoa jurídica")],
        validators=[DataRequired(message="Selecione o tipo de pessoa.")]
    )
    nome = StringField("Nome completo / Razão social", validators=[DataRequired(message="Informe o nome ou razão social."), Length(max=150)])
    nome_fantasia = StringField("Nome fantasia", validators=[Optional(), Length(max=150)])
    documento = StringField("CPF / CNPJ", validators=[Optional(), Length(max=30)])
    email = StringField("E-mail", validators=[Optional(), Email(message="Informe um e-mail válido."), Length(max=150)])
    telefone = StringField("Telefone", validators=[Optional(), Length(max=30)])
    whatsapp = StringField("WhatsApp", validators=[Optional(), Length(max=30)])
    cep = StringField("CEP", validators=[Optional(), Length(max=12)])
    logradouro = StringField("Rua / Avenida", validators=[Optional(), Length(max=180)])
    numero = StringField("Número", validators=[Optional(), Length(max=30)])
    complemento = StringField("Complemento", validators=[Optional(), Length(max=120)])
    bairro = StringField("Bairro", validators=[Optional(), Length(max=100)])
    cidade = StringField("Cidade", validators=[Optional(), Length(max=100)])
    estado = StringField("UF", validators=[Optional(), Length(max=2)])
    observacoes = TextAreaField("Observações", validators=[Optional(), Length(max=5000)])
    submit = SubmitField("Salvar cliente")


class MoedaField(DecimalField):
    """Campo monetário que aceita 1250.50 ou 1.250,50."""
    widget = TextInput()

    def process_formdata(self, valuelist):
        if valuelist:
            raw = (valuelist[0] or "").strip()
            if raw and "," in raw:
                raw = raw.replace(".", "").replace(",", ".")
            super().process_formdata([raw])
        else:
            super().process_formdata(valuelist)


class CatalogoItemForm(FlaskForm):
    tipo = SelectField(
        "Tipo de item",
        choices=[("PRODUTO", "Produto / Material"), ("SERVICO", "Serviço / Mão de obra")],
        validators=[DataRequired(message="Selecione o tipo de item.")],
    )
    codigo = StringField("Código / Referência", validators=[Optional(), Length(max=40)])
    nome = StringField(
        "Nome do item",
        validators=[DataRequired(message="Informe o nome do produto ou serviço."), Length(max=150)],
    )
    descricao = TextAreaField("Descrição", validators=[Optional(), Length(max=4000)])
    categoria = StringField("Categoria", validators=[Optional(), Length(max=100)])
    unidade = SelectField(
        "Unidade de medida",
        choices=[
            ("un", "Unidade (un)"), ("m", "Metro (m)"), ("m²", "Metro quadrado (m²)"),
            ("m³", "Metro cúbico (m³)"), ("kg", "Quilograma (kg)"),
            ("h", "Hora (h)"), ("diária", "Diária"), ("serviço", "Serviço"),
            ("rolo", "Rolo"), ("caixa", "Caixa"), ("pacote", "Pacote"),
        ],
        validators=[DataRequired(message="Selecione a unidade de medida.")],
    )
    preco_custo = MoedaField(
        "Preço de custo (R$)", places=2,
        validators=[InputRequired(message="Informe o custo (use 0,00 se não houver custo direto."), NumberRange(min=Decimal("0.00"), message="O custo não pode ser negativo.")],
    )
    preco_venda = MoedaField(
        "Preço de venda (R$)", places=2,
        validators=[InputRequired(message="Informe o preço de venda."), NumberRange(min=Decimal("0.01"), message="O preço de venda deve ser maior que zero.")],
    )
    status = SelectField(
        "Situação", choices=[("ATIVO", "Ativo"), ("INATIVO", "Inativo")],
        validators=[DataRequired(message="Selecione a situação.")], default="ATIVO",
    )
    submit = SubmitField("Salvar item")


from datetime import date, timedelta


class OrcamentoForm(FlaskForm):
    cliente_id = SelectField(
        "Cliente", coerce=int, choices=[(0, "Selecione um cliente")],
        validators=[InputRequired(message="Selecione o cliente do orçamento.")],
    )
    data_emissao = DateField(
        "Data de emissão", format="%Y-%m-%d", default=date.today,
        validators=[DataRequired(message="Informe a data de emissão.")],
    )
    data_validade = DateField(
        "Validade da proposta", format="%Y-%m-%d",
        default=lambda: date.today() + timedelta(days=15), validators=[Optional()],
    )
    status = SelectField(
        "Situação", choices=[
            ("RASCUNHO", "Rascunho"), ("ENVIADO", "Enviado"),
            ("APROVADO", "Aprovado"), ("RECUSADO", "Recusado"),
            ("CANCELADO", "Cancelado"),
        ], default="RASCUNHO", validators=[DataRequired()],
    )
    desconto_percentual = MoedaField(
        "Desconto (%)", places=2, default=Decimal("0.00"),
        validators=[InputRequired(message="Informe o desconto (use 0,00 se não houver)."), NumberRange(min=Decimal("0.00"), max=Decimal("100.00"), message="O desconto deve estar entre 0 e 100%.")],
    )
    condicoes_pagamento = StringField("Condições de pagamento", validators=[Optional(), Length(max=250)])
    prazo_entrega = StringField("Prazo de execução / entrega", validators=[Optional(), Length(max=150)])
    observacoes = TextAreaField("Observações e escopo", validators=[Optional(), Length(max=5000)])
    submit = SubmitField("Salvar orçamento")


class StatusOrcamentoForm(FlaskForm):
    status = SelectField(
        "Situação do orçamento",
        choices=[
            ("RASCUNHO", "Rascunho"),
            ("ENVIADO", "Enviado"),
            ("APROVADO", "Aprovado"),
            ("RECUSADO", "Recusado"),
            ("CANCELADO", "Cancelado"),
        ],
        validators=[DataRequired(message="Selecione a situação do orçamento.")],
    )
    submit = SubmitField("Atualizar situação")


class AcompanhamentoOrcamentoForm(FlaskForm):
    canal = SelectField(
        "Canal de contato",
        choices=[
            ("TELEFONE", "Telefone"),
            ("WHATSAPP", "WhatsApp"),
            ("EMAIL", "E-mail"),
            ("REUNIAO", "Reunião"),
            ("PRESENCIAL", "Presencial"),
            ("OUTRO", "Outro"),
        ],
        validators=[DataRequired(message="Selecione o canal de contato.")],
    )
    data_contato = DateField(
        "Data do contato", format="%Y-%m-%d", default=date.today,
        validators=[DataRequired(message="Informe a data do contato.")],
    )
    descricao = TextAreaField(
        "Resumo do contato / negociação",
        validators=[DataRequired(message="Descreva o contato realizado."), Length(max=3000)],
    )
    proxima_acao = StringField("Próxima ação", validators=[Optional(), Length(max=180)])
    data_proxima_acao = DateField(
        "Data da próxima ação", format="%Y-%m-%d", validators=[Optional()]
    )
    submit = SubmitField("Registrar acompanhamento")
