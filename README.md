# CRM Elétrico — estrutura inicial

Projeto base em Flask + SQLite + Tailwind CSS.

## 1. Abrir no VS Code
Extraia a pasta e abra `CRM_ELETRICO_BASE` no VS Code.

## 2. Configurar Python
No terminal PowerShell, dentro da pasta do projeto:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se o ambiente virtual já existe na sua pasta de trabalho, você pode reutilizá-lo. O importante é executar os comandos na pasta que contém `app.py`.

## 3. Configurar Tailwind
Instale as dependências JavaScript:

```powershell
npm install
```

Gere o CSS (ou mantenha o modo de observação aberto em um segundo terminal):

```powershell
npm run build-css
```

Para acompanhar alterações automaticamente:

```powershell
npm run watch-css
```

## 4. Configurar variáveis locais
Copie `.env.example` para `.env`. Para desenvolvimento local, os valores de exemplo já permitem iniciar.

## 5. Criar o banco SQLite
Com o ambiente virtual ativo:

```powershell
flask --app app init-db
```

O banco será criado na pasta `instance`.

## 6. Iniciar o CRM
```powershell
python app.py
```

Abra `http://127.0.0.1:5000` no navegador.

Verificações:
- `http://127.0.0.1:5000/health`
- `http://127.0.0.1:5000/teste-banco`

## Propostas comerciais em PDF (Fase 6)

Na tela de detalhes de um orçamento, use **Gerar proposta em PDF**. Os arquivos ficam salvos em `instance/propostas`, e o histórico pode ser consultado no menu **Propostas**. O modelo do documento utiliza os dados do orçamento, cliente, itens, descontos, condições de pagamento, prazo e validade.

O logotipo PRIMESERV já está integrado ao cabeçalho das propostas. Para personalizar os dados de contato da empresa, preencha no arquivo `.env` as variáveis `EMPRESA_NOME`, `EMPRESA_DOCUMENTO`, `EMPRESA_TELEFONE`, `EMPRESA_EMAIL`, `EMPRESA_ENDERECO` e `EMPRESA_SITE`. Os campos são opcionais; sem configuração, o PDF utiliza o logotipo PRIMESERV incluído no projeto e a identificação padrão **PRIMESERV**.

Após atualizar o projeto, execute uma vez:

```powershell
flask --app app upgrade-db
```

O comando cria a tabela de histórico de propostas sem apagar os dados existentes.

## Estrutura
- `crm/`: aplicação Flask, rotas, extensões e modelos.
- `crm/models/cliente.py`: primeiro modelo do banco (Cliente).
- `templates/`: páginas HTML.
- `static/`: CSS, JavaScript e imagens.
- `instance/`: banco SQLite local.
