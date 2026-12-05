from pathlib import Path
from flask import Flask
from config import Config
from .extensions import db, csrf

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(config_class=Config):
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )
    app.config.from_object(config_class)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401
    from .routes.main import main_bp
    app.register_blueprint(main_bp)

    @app.cli.command("init-db")
    def init_db_command():
        """Cria as tabelas do banco quando ainda não existem."""
        with app.app_context():
            db.create_all()
        print("Banco de dados inicializado com sucesso.")

    @app.cli.command("upgrade-db")
    def upgrade_db_command():
        """Cria tabelas e adiciona colunas novas sem apagar os dados existentes."""
        from sqlalchemy import inspect, text
        with app.app_context():
            db.create_all()
            inspector = inspect(db.engine)
            if "clientes" not in inspector.get_table_names():
                print("Tabela de clientes criada.")
                return
            existing = {col["name"] for col in inspector.get_columns("clientes")}
            additions = {
                "tipo_pessoa": "VARCHAR(2) NOT NULL DEFAULT 'PF'",
                "nome_fantasia": "VARCHAR(150)",
                "whatsapp": "VARCHAR(30)",
                "cep": "VARCHAR(12)",
                "logradouro": "VARCHAR(180)",
                "numero": "VARCHAR(30)",
                "complemento": "VARCHAR(120)",
                "bairro": "VARCHAR(100)",
                "cidade": "VARCHAR(100)",
                "estado": "VARCHAR(2)",
            }
            for column, sql_type in additions.items():
                if column not in existing:
                    db.session.execute(text(f"ALTER TABLE clientes ADD COLUMN {column} {sql_type}"))
            db.session.commit()
        print("Banco atualizado. Os dados existentes foram preservados.")

    return app
