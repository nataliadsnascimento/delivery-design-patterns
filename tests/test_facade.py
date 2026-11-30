from pathlib import Path

import pytest

from database.conexao import ConexaoBanco
from facade.pedido_facade import PedidoFacade
from states.estados_pedido import TransicaoInvalidaError


SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "database"
    / "schema.sql"
)


@pytest.fixture
def facade():

    ConexaoBanco.fechar()

    conexao = ConexaoBanco.obter(":memory:")

    try:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        conexao.executescript(schema)

        conexao.executemany("""
            INSERT INTO produto (nome, categoria, preco)
            VALUES (?, ?, ?)
        """, [
            ("Hambúrguer Artesanal", "hamburguer", 28.0),
            ("Pizza Mussarela", "pizza", 45.0),
            ("Refrigerante Lata", "bebida", 7.0),
            ("Pudim", "sobremesa", 12.0),
        ])

        conexao.executemany("""
            INSERT INTO cliente (nome, telefone, endereco)
            VALUES (?, ?, ?)
        """, [
            ("Maria Silva", "87900000001", "Rua A, 100"),
            ("João Santos", "87900000002", None),
        ])
        conexao.commit()

        yield PedidoFacade()

    finally:
        ConexaoBanco.fechar()


def _pedido_entrega(facade):
    return facade.fazer_pedido(
        cliente_id=1,
        tipo="entrega",
        itens=[{"produto_id": 1}],
    )


def test_fazer_pedido_entrega_completo(facade):
    pedido = facade.fazer_pedido(
        cliente_id=1,
        tipo="entrega",
        itens=[
            {"produto_id": 2, "adicionais": ["borda_recheada"]},
            {"produto_id": 3},
        ],
        frete="fixo",
        parametros_frete={"valor": 8.0},
    )

    assert pedido.id is not None

    salvo = facade.consultar(pedido.id)

    assert salvo.tipo == "entrega"
    assert salvo.status == "recebido"
    assert [item.descricao() for item in salvo.itens] == [
        "Pizza Mussarela + Borda Recheada",
        "Refrigerante Lata",
    ]
    assert salvo.subtotal() == 60.0
    assert salvo.total() == 68.0


def test_fazer_pedido_com_desconto_e_frete(facade):
    pedido = facade.fazer_pedido(
        cliente_id=1,
        tipo="entrega",
        itens=[
            {"produto_id": 2, "adicionais": ["borda_recheada"]},
            {"produto_id": 3},
        ],
        frete="fixo",
        parametros_frete={"valor": 8.0},
        desconto="cupom",
        parametros_desconto={"percentual": 10},
    )

    # 60.0 - 6.0 + 8.0
    assert pedido.total() == pytest.approx(62.0)
    assert facade.consultar(pedido.id).total() == pytest.approx(62.0)


def test_pedido_de_retirada_sem_frete(facade):
    pedido = facade.fazer_pedido(
        cliente_id=2,
        tipo="retirada",
        itens=[{"produto_id": 4}],
    )

    salvo = facade.consultar(pedido.id)

    assert salvo.tipo == "retirada"
    assert salvo.total() == 12.0


def test_entrega_sem_endereco(facade):
    with pytest.raises(ValueError):
        facade.fazer_pedido(
            cliente_id=2,
            tipo="entrega",
            itens=[{"produto_id": 1}],
        )


@pytest.mark.parametrize("kwargs", [
    {"cliente_id": 999, "tipo": "local", "itens": [{"produto_id": 1}]},
    {"cliente_id": 1, "tipo": "drive-thru", "itens": [{"produto_id": 1}]},
    {"cliente_id": 1, "tipo": "local", "itens": [{"produto_id": 999}]},
    {"cliente_id": 1, "tipo": "local",
     "itens": [{"produto_id": 1, "adicionais": ["inexistente"]}]},
    {"cliente_id": 1, "tipo": "local",
     "itens": [{"produto_id": 1}], "frete": "inexistente"},
    {"cliente_id": 1, "tipo": "local",
     "itens": [{"produto_id": 1}], "desconto": "inexistente"},
])
def test_fazer_pedido_com_dados_invalidos(facade, kwargs):
    with pytest.raises(ValueError):
        facade.fazer_pedido(**kwargs)


def test_consultar_pedido_inexistente(facade):
    assert facade.consultar(999) is None


def test_avancar_pedido_persiste_o_status(facade):
    pedido = _pedido_entrega(facade)

    avancado = facade.avancar_pedido(pedido.id)

    assert avancado.status == "preparando"
    assert facade.consultar(pedido.id).status == "preparando"


def test_fluxo_completo_ate_entregue(facade):
    pedido = _pedido_entrega(facade)

    for esperado in ("preparando", "a_caminho", "entregue"):
        assert facade.avancar_pedido(pedido.id).status == esperado

    assert facade.consultar(pedido.id).status == "entregue"

    with pytest.raises(TransicaoInvalidaError):
        facade.avancar_pedido(pedido.id)


def test_cancelar_pedido(facade):
    pedido = _pedido_entrega(facade)

    cancelado = facade.cancelar_pedido(pedido.id)

    assert cancelado.status == "cancelado"
    assert facade.consultar(pedido.id).status == "cancelado"

    with pytest.raises(TransicaoInvalidaError):
        facade.avancar_pedido(pedido.id)


def test_avancar_e_cancelar_pedido_inexistente(facade):
    with pytest.raises(ValueError):
        facade.avancar_pedido(999)

    with pytest.raises(ValueError):
        facade.cancelar_pedido(999)


def test_observadores_sao_avisados_ao_avancar(facade, capsys):
    pedido = _pedido_entrega(facade)

    facade.avancar_pedido(pedido.id)

    saida = capsys.readouterr().out
    assert "[Cliente] Maria Silva" in saida
    assert "[Cozinha]" in saida
    assert "Preparando" in saida