import sqlite3
from typing import List, Optional, Tuple

from adicionais.decoradores import AdicionalDecorator
from database.conexao import ConexaoBanco
from models.item import Item
from models.pedido import Pedido


class PedidoRepository:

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