from pathlib import Path

import pytest

from database.conexao import ConexaoBanco
from models.cliente import Cliente
from models.itens import Pizza
from models.pedido import Pedido
from repositories.pedido_repository import PedidoRepository


SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "database"
    / "schema.sql"
)


@pytest.fixture
def repository():

    ConexaoBanco.fechar()

    conexao = ConexaoBanco.obter(":memory:")

    try:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        conexao.executescript(schema)

        conexao.execute("""
            INSERT INTO produto (nome, categoria, preco)
            VALUES ('Pizza Mussarela', 'pizza', 45.0)
        """)
        conexao.execute("""
            INSERT INTO cliente (nome, telefone, endereco)
            VALUES ('Maria Silva', '87900000001', 'Rua A, 100')
        """)
        conexao.commit()

        yield PedidoRepository()

    finally:
        ConexaoBanco.fechar()


def _pedido_salvo(repository):
    cliente = Cliente(
        id=1, nome="Maria Silva", telefone="87900000001", endereco="Rua A, 100"
    )
    pedido = Pedido(cliente=cliente, tipo="entrega")
    pedido.adicionar_item(Pizza())
    repository.salvar(pedido)
    return pedido


def test_atualizar_status_persiste_a_mudanca(repository):
    pedido = _pedido_salvo(repository)

    pedido.avancar()
    repository.atualizar_status(pedido)

    assert repository.buscar(pedido.id).status == "preparando"


def test_atualizar_status_cancelado(repository):
    pedido = _pedido_salvo(repository)

    pedido.cancelar()
    repository.atualizar_status(pedido)

    assert repository.buscar(pedido.id).status == "cancelado"


def test_atualizar_status_nao_duplica_o_pedido(repository):
    pedido = _pedido_salvo(repository)

    pedido.avancar()
    repository.atualizar_status(pedido)

    total = ConexaoBanco.obter().execute("SELECT COUNT(*) FROM pedido").fetchone()[0]
    assert total == 1


def test_atualizar_status_pedido_sem_id(repository):
    cliente = Cliente(id=1, nome="Maria Silva", telefone="87900000001")
    pedido = Pedido(cliente=cliente, tipo="local")

    with pytest.raises(ValueError):
        repository.atualizar_status(pedido)