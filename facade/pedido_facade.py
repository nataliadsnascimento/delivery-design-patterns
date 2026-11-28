from typing import Optional

from adicionais.decoradores import ADICIONAIS
from factories.pedido_factory import (
    PedidoEntregaFactory,
    PedidoLocalFactory,
    PedidoRetiradaFactory,
)
from models.item import Item
from models.pedido import Pedido
from observers.notificadores import (
    LogSistema,
    NotificadorCliente,
    PainelCozinha,
)
from repositories.cliente_repository import ClienteRepository
from repositories.pedido_repository import PedidoRepository
from repositories.produto_repository import ProdutoRepository
from strategies.desconto import DESCONTOS
from strategies.frete import FRETES


class PedidoFacade:
    """Ponto único de entrada do sistema de delivery.

    Só orquestra: cada passo chama uma peça que já existe. Regras de valor,
    estado e validação continuam nas classes de cada padrão.
    """

    _FABRICAS = {
        "entrega": PedidoEntregaFactory,
        "retirada": PedidoRetiradaFactory,
        "local": PedidoLocalFactory,
    }

    def __init__(self, pedidos=None, produtos=None, clientes=None) -> None:
        self._pedidos = pedidos if pedidos is not None else PedidoRepository()
        self._produtos = produtos if produtos is not None else ProdutoRepository()
        self._clientes = clientes if clientes is not None else ClienteRepository()

    def fazer_pedido(
            self,
            cliente_id: int,
            tipo: str,
            itens: list[dict],
            frete: Optional[str] = None,
            desconto: Optional[str] = None,
            parametros_frete: Optional[dict] = None,
            parametros_desconto: Optional[dict] = None,
    ) -> Pedido:
        cliente = self._clientes.buscar(cliente_id)
        if cliente is None:
            raise ValueError(f"Cliente não encontrado: {cliente_id}")

        fabrica = self._FABRICAS.get(tipo)
        if fabrica is None:
            raise ValueError(f"Tipo de pedido desconhecido: {tipo}")

        pedido = fabrica().criar(cliente)

        for dados in itens:
            pedido.adicionar_item(self._montar_item(dados))

        if frete is not None:
            pedido.frete = self._criar_estrategia(
                FRETES, frete, parametros_frete, "Frete"
            )

        if desconto is not None:
            pedido.desconto = self._criar_estrategia(
                DESCONTOS, desconto, parametros_desconto, "Desconto"
            )

        self._pedidos.salvar(pedido)
        self._registrar_observadores(pedido)

        return pedido

    def avancar_pedido(self, pedido_id: int) -> Pedido:
        pedido = self._carregar(pedido_id)
        self._registrar_observadores(pedido)

        pedido.avancar()
        self._pedidos.atualizar_status(pedido)

        return pedido

    def cancelar_pedido(self, pedido_id: int) -> Pedido:
        pedido = self._carregar(pedido_id)
        self._registrar_observadores(pedido)

        pedido.cancelar()
        self._pedidos.atualizar_status(pedido)

        return pedido

    def consultar(self, pedido_id: int) -> Optional[Pedido]:
        return self._pedidos.buscar(pedido_id)

    def _carregar(self, pedido_id: int) -> Pedido:
        pedido = self._pedidos.buscar(pedido_id)
        if pedido is None:
            raise ValueError(f"Pedido não encontrado: {pedido_id}")
        return pedido

    def _montar_item(self, dados: dict) -> Item:
        item = self._produtos.buscar(dados["produto_id"])
        if item is None:
            raise ValueError(f"Produto não encontrado: {dados['produto_id']}")

        for nome in dados.get("adicionais", []):
            classe = ADICIONAIS.get(nome)
            if classe is None:
                raise ValueError(f"Adicional desconhecido: {nome}")
            item = classe(item)

        return item

    @staticmethod
    def _criar_estrategia(catalogo: dict, nome: str, parametros: Optional[dict], rotulo: str):
        classe = catalogo.get(nome)
        if classe is None:
            raise ValueError(f"{rotulo} desconhecido: {nome}")
        return classe(**(parametros or {}))

    @staticmethod
    def _registrar_observadores(pedido: Pedido) -> None:
        for observador in (NotificadorCliente(), PainelCozinha(), LogSistema()):
            pedido.adicionar_observador(observador)