from adicionais.decoradores import ADICIONAIS, BordaRecheada, QueijoExtra
from config.configuracao import Configuracao
from database.conexao import ConexaoBanco
from database.seed import DB_PATH, seed
from facade.pedido_facade import PedidoFacade
from factories.pedido_factory import PedidoEntregaFactory
from models.cliente import Cliente
from observers.observador import LogSistema, NotificadorCliente, PainelCozinha
from repositories.cliente_repository import ClienteRepository
from repositories.pedido_repository import PedidoRepository
from repositories.produto_repository import ProdutoRepository
from strategies.desconto import CupomPercentual
from strategies.frete import FreteGratis, FretePorDistancia


def brl(valor: float) -> str:
    return f"R$ {valor:.2f}".replace(".", ",")


def titulo(numero: int, texto: str, padrao: str) -> None:
    print(f"\n=== [{numero}] {texto}  ({padrao}) ===")


def chave_adicional(classe) -> str:
    return next(chave for chave, c in ADICIONAIS.items() if c is classe)


def id_do_pedido(pedido) -> int:
    if getattr(pedido, "id", None) is not None:
        return pedido.id
    linha = ConexaoBanco.obter().execute("SELECT MAX(id) AS ultimo FROM pedido").fetchone()
    return linha["ultimo"]


def resumir(pedido) -> None:
    for item in pedido.itens:
        print(f"  - {item.descricao()}: {brl(item.preco())}")
    print(f"  Subtotal: {brl(pedido.subtotal())}")
    print(f"  Desconto: -{brl(pedido.valor_desconto())}")
    print(f"  Frete:    +{brl(pedido.valor_frete())}")
    print(f"  TOTAL:    {brl(pedido.total())}")


def mostrar_historico() -> None:
    linhas = ConexaoBanco.obter().execute(
        "SELECT * FROM historico_status ORDER BY rowid"
    ).fetchall()
    if not linhas:
        print("  (histórico vazio)")
    for linha in linhas:
        print("  " + " | ".join(str(valor) for valor in dict(linha).values()))


def preparar_banco() -> None:
    titulo(1, "Criar o banco e carregar os dados iniciais", "Singleton: conexão")
    seed()  
    ConexaoBanco.obter(str(DB_PATH))  


def demonstrar_singleton() -> None:
    titulo(2, "Uma única instância de cada recurso global", "Singleton")
    config_a, config_b = Configuracao(), Configuracao()
    print(f"Configuracao() is Configuracao(): {config_a is config_b}")
    print(f"Frete base: {brl(config_a.frete_base)} | "
          f"frete grátis acima de: {brl(config_a.frete_gratis_acima)}")
    print(f"Mesma conexão com o banco: {ConexaoBanco.obter() is ConexaoBanco.obter()}")


def demonstrar_factory():
    titulo(3, "Criar um pedido de entrega pela fábrica", "Factory Method")
    cliente = ClienteRepository().buscar(1)
    pedido = PedidoEntregaFactory().criar(cliente)
    print(f"Pedido de {pedido.tipo} criado para {cliente.nome} ({cliente.endereco})")

    sem_endereco = Cliente(nome="Cliente Sem Endereço", telefone="0")
    try:
        PedidoEntregaFactory().criar(sem_endereco)
    except ValueError as erro:
        print(f"Fábrica recusou um cliente sem endereço: {erro}")
    return pedido


def demonstrar_decorator(pedido) -> None:
    titulo(4, "Montar uma pizza com adicionais", "Decorator")
    pizza = ProdutoRepository().buscar(6)  # Pizza Calabresa
    print(f"Item base: {pizza.descricao()} = {brl(pizza.preco())}")

    com_extras = QueijoExtra(BordaRecheada(pizza))
    print(f"Com adicionais: {com_extras.descricao()} = {brl(com_extras.preco())}")

    pedido.adicionar_item(com_extras)
    pedido.adicionar_item(ProdutoRepository().buscar(3))  


def demonstrar_strategy(pedido) -> FretePorDistancia:
    titulo(5, "Calcular o total trocando as estratégias", "Strategy")
    frete_distancia = FretePorDistancia(distancia_km=5)
    pedido.frete = frete_distancia
    pedido.desconto = CupomPercentual(15)
    print("Frete por distância (5 km) + cupom de 15%:")
    resumir(pedido)

    pedido.frete = FreteGratis(frete_gratis_acima=40.0)
    print("\nTrocando só o frete para 'frete grátis' (sem alterar o pedido):")
    resumir(pedido)

    pedido.frete = frete_distancia 
    return frete_distancia


def demonstrar_observer(pedido) -> None:
    titulo(6, "Registrar quem será avisado das mudanças", "Observer")
    for observador in (NotificadorCliente(), PainelCozinha(), LogSistema()):
        pedido.adicionar_observador(observador)
        print(f"Observador registrado: {type(observador).__name__}")


def demonstrar_state(pedido, repositorio: PedidoRepository) -> int:
    titulo(7, "Avançar o pedido até Entregue", "State + Observer")
    pedido_id = repositorio.salvar(pedido)
    if getattr(pedido, "id", None) is None:
        pedido.id = pedido_id
    print(f"Pedido #{pedido_id} salvo com status: {pedido.status}")

    for _ in range(3):
        pedido.avancar()  
        repositorio.atualizar_status(pedido)
    print(f"Status final: {pedido.status}")

    try:
        pedido.cancelar()
    except ValueError as erro: 
        print(f"Cancelamento recusado: {erro}")
    return pedido_id


def demonstrar_repository(pedido, pedido_id: int, repositorio: PedidoRepository) -> None:
    titulo(8, "Recarregar o pedido do banco", "Repository")
    recarregado = repositorio.buscar(pedido_id)
    print(f"Pedido #{pedido_id} recarregado ({recarregado.tipo}), status: {recarregado.status}")
    resumir(recarregado)
    print(f"Total igual ao original: {recarregado.total() == pedido.total()}")
    print("Histórico de status gravado pelo LogSistema:")
    mostrar_historico()


def demonstrar_facade() -> None:
    titulo(9, "O mesmo fluxo usando só a fachada", "Facade")
    fachada = PedidoFacade()

    pedido = fachada.fazer_pedido(
        cliente_id=3,
        tipo="entrega",
        itens=[
            {"produto_id": 2, "adicionais": [chave_adicional(BordaRecheada)]},
            {"produto_id": 3},
        ],
        frete="distancia",
        parametros_frete={"distancia_km": 3},
        desconto="primeira_compra",
    )
    pedido_id = id_do_pedido(pedido)
    print(f"Pedido #{pedido_id} criado pela fachada:")
    resumir(pedido)

    for _ in range(3):
        fachada.avancar_pedido(pedido_id)

    try:
        fachada.cancelar_pedido(pedido_id)
    except ValueError as erro:
        print(f"Cancelamento recusado: {erro}")

    final = fachada.consultar(pedido_id)
    print(f"Status consultado pela fachada: {final.status}")


def main() -> None:
    print("=== Sistema de Delivery ===")
    preparar_banco()
    demonstrar_singleton()
    pedido = demonstrar_factory()
    demonstrar_decorator(pedido)
    demonstrar_strategy(pedido)
    demonstrar_observer(pedido)
    repositorio = PedidoRepository()
    pedido_id = demonstrar_state(pedido, repositorio)
    demonstrar_repository(pedido, pedido_id, repositorio)
    demonstrar_facade()
    print("\n=== Demonstração concluída ===")
    ConexaoBanco.fechar()


if __name__ == "__main__":
    main()