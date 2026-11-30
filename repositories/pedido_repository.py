import sqlite3
from typing import List, Optional, Tuple

from adicionais.decoradores import ADICIONAIS, AdicionalDecorator
from database.conexao import ConexaoBanco
from factories.pedido_factory import (
    PedidoEntregaFactory,
    PedidoFactory,
    PedidoLocalFactory,
    PedidoRetiradaFactory,
)
from models.item import Item
from models.pedido import Pedido
from repositories.cliente_repository import ClienteRepository
from repositories.produto_repository import ProdutoRepository
from states.estados_pedido import ESTADOS
from strategies.desconto import DESCONTOS
from strategies.frete import FRETES


class PedidoRepository:

    _FABRICAS: dict[str, type[PedidoFactory]] = {
        "entrega": PedidoEntregaFactory,
        "retirada": PedidoRetiradaFactory,
        "local": PedidoLocalFactory,
    }

    _ADICIONAIS_POR_NOME = {
        classe.nome: classe for classe in ADICIONAIS.values()
    }

    def __init__(self, conexao: Optional[sqlite3.Connection] = None):
        self._conexao = conexao if conexao is not None else ConexaoBanco.obter()

    def salvar(self, pedido: Pedido) -> int:
        if pedido.cliente is None or pedido.cliente.id is None:
            raise ValueError("O pedido precisa ter um cliente salvo com id válido.")

        id_anterior = pedido.id

        try:
            self._conexao.execute("BEGIN")

            cursor_pedido = self._conexao.execute(
                """
                INSERT INTO pedido (
                    cliente_id, tipo, status, subtotal, frete, desconto, total
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pedido.cliente.id,
                    pedido.tipo,
                    pedido.status,
                    pedido.subtotal(),
                    pedido.valor_frete(),
                    pedido.valor_desconto(),
                    pedido.total(),
                ),
            )
            pedido_id = cursor_pedido.lastrowid

            for item in pedido.itens:
                item_base, adicionais = self._desembrulhar_item(item)
                produto_id = self._obter_produto_id(item_base)

                cursor_item = self._conexao.execute(
                    """
                    INSERT INTO item_pedido (
                        pedido_id, produto_id, quantidade, preco_unitario
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        pedido_id,
                        produto_id,
                        1,
                        item_base.preco(),
                    ),
                )
                item_pedido_id = cursor_item.lastrowid

                for adicional in adicionais:
                    self._conexao.execute(
                        """
                        INSERT INTO item_adicional (
                            item_pedido_id, nome, preco
                        )
                        VALUES (?, ?, ?)
                        """,
                        (
                            item_pedido_id,
                            adicional.nome,
                            adicional.preco_adicional,
                        ),
                    )

            self._conexao.commit()
            pedido.id = pedido_id
            return pedido_id

        except Exception:
            self._conexao.rollback()
            pedido.id = id_anterior
            raise

    def buscar(self, id: int) -> Optional[Pedido]:
        row_pedido = self._conexao.execute(
            """
            SELECT id, cliente_id, tipo, status, subtotal, frete, desconto, total
            FROM pedido
            WHERE id = ?
            """,
            (id,),
        ).fetchone()

        if row_pedido is None:
            return None

        cliente_repo = ClienteRepository()
        cliente_repo._conexao = self._conexao
        cliente = cliente_repo.buscar(row_pedido["cliente_id"])
        if cliente is None:
            raise ValueError(f"Cliente não encontrado para o pedido: {row_pedido['cliente_id']}")

        tipo = row_pedido["tipo"]
        fabrica_cls = self._FABRICAS.get(tipo)
        if fabrica_cls is None:
            raise ValueError(f"Tipo de pedido desconhecido: {tipo}")

        pedido = fabrica_cls().criar(cliente)
        pedido.id = row_pedido["id"]

        status = row_pedido["status"]
        if status not in ESTADOS:
            raise ValueError(f"Status de pedido desconhecido: {status}")
        pedido.estado = ESTADOS[status]()

        produto_repo = ProdutoRepository()
        produto_repo._conexao = self._conexao

        rows_itens = self._conexao.execute(
            """
            SELECT id, produto_id, quantidade, preco_unitario
            FROM item_pedido
            WHERE pedido_id = ?
            ORDER BY id
            """,
            (id,),
        ).fetchall()

        for row_item in rows_itens:
            rows_adicionais = self._conexao.execute(
                """
                SELECT nome, preco
                FROM item_adicional
                WHERE item_pedido_id = ?
                ORDER BY id
                """,
                (row_item["id"],),
            ).fetchall()

            for _ in range(row_item["quantidade"]):
                item = produto_repo.buscar(row_item["produto_id"])
                if item is None:
                    raise ValueError(f"Produto não encontrado: {row_item['produto_id']}")

                for row_adicional in rows_adicionais:
                    decorador_cls = self._ADICIONAIS_POR_NOME.get(row_adicional["nome"])
                    if decorador_cls is None:
                        raise ValueError(f"Adicional desconhecido: {row_adicional['nome']}")
                    item = decorador_cls(item)

                pedido.adicionar_item(item)

        valor_frete = float(row_pedido["frete"])
        pedido.frete = FRETES["fixo"](valor_frete)

        valor_desconto = float(row_pedido["desconto"])
        subtotal_atual = pedido.subtotal()
        if valor_desconto > 0 and subtotal_atual > 0:
            percentual = (valor_desconto / subtotal_atual) * 100
            pedido.desconto = DESCONTOS["cupom"](percentual)
        else:
            pedido.desconto = DESCONTOS["sem_desconto"]()

        return pedido

    def atualizar_status(self, pedido: Pedido) -> None:
        if pedido.id is None:
            raise ValueError("O pedido precisa estar salvo para atualizar o status.")

        self._conexao.execute(
            "UPDATE pedido SET status = ? WHERE id = ?",
            (pedido.status, pedido.id),
        )
        self._conexao.commit()

    @staticmethod
    def _desembrulhar_item(item: Item) -> Tuple[Item, List[AdicionalDecorator]]:
        adicionais: List[AdicionalDecorator] = []
        atual = item
        while isinstance(atual, AdicionalDecorator):
            adicionais.append(atual)
            atual = atual.item
        adicionais.reverse()
        return atual, adicionais

    def _obter_produto_id(self, item_base: Item) -> int:
        resultado = self._conexao.execute(
            "SELECT id FROM produto WHERE nome = ?",
            (item_base.descricao(),),
        ).fetchone()

        if resultado is None:
            raise ValueError(f"Produto não cadastrado no banco: {item_base.descricao()}")

        return resultado["id"]