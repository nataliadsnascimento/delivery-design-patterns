# Sistema de Delivery de Restaurante

Projeto final da disciplina de **Padrões de Projeto**. É um sistema de pedidos de delivery de restaurante, em Python e com banco SQLite, construído para mostrar **7 padrões de projeto do catálogo GoF** (*Gang of Four*) funcionando juntos num mesmo domínio.

> **Disciplina:** Padrões de Projeto · **Professor(a):** Carlos Melo · 

## Visão geral

O cliente monta um pedido com itens e adicionais, escolhe o tipo (**local**, **retirada** ou **entrega**), recebe frete e desconto calculados e acompanha o status até a entrega. A cozinha e o cliente são avisados a cada mudança, e tudo fica salvo no banco.

O foco do trabalho **não** é interface nem volume de funcionalidades, e sim **código bem estruturado, em que cada padrão resolve um problema real do sistema**. Por isso o domínio é simples e conhecido, o que facilita enxergar o que cada padrão faz.

O sistema roda no terminal. Não há interface gráfica, servidor web nem pagamento real.

## Padrões utilizados

| Padrão | Categoria | Problema que resolve | Onde está |
|---|---|---|---|
| **Singleton** | Criacional | Garantir uma única instância com acesso global | `config/configuracao.py`, `database/conexao.py` |
| **Factory Method** | Criacional | Centralizar a criação dos tipos de pedido | `factories/pedido_factory.py` |
| **Decorator** | Estrutural | Combinar adicionais sem uma subclasse para cada combinação | `adicionais/decoradores.py` |
| **Facade** | Estrutural | Dar uma interface simples a um subsistema complexo | `facade/pedido_facade.py` |
| **Strategy** | Comportamental | Trocar algoritmos de frete e desconto sem alterar o pedido | `strategies/frete.py`, `strategies/desconto.py` |
| **State** | Comportamental | Mudar o comportamento do pedido conforme o estado | `states/estados_pedido.py` |
| **Observer** | Comportamental | Avisar vários interessados quando o status muda | `observers/observador.py` |

Além dos 7 padrões GoF, o acesso ao banco usa **Repository** (`repositories/`). Ele **não faz parte do catálogo GoF** (vem do catálogo de Martin Fowler), por isso não entra na contagem dos 7. Serve para isolar todo o SQL numa camada própria.

### Como os padrões se conectam

Os padrões não ficam isolados. O fluxo completo de um pedido passa por todos:

1. A **Factory** cria o pedido do tipo certo (local, retirada ou entrega).
2. Os itens do cardápio são enriquecidos com **Decorators** (ex.: pizza + borda recheada + queijo extra).
3. O pedido recebe uma **Strategy** de frete e uma de desconto para calcular o total.
4. O pedido nasce no estado **Recebido** e avança pelo **State** até Entregue.
5. A cada mudança de estado, o pedido avisa seus **Observers** (cliente, cozinha e log).
6. O **Repository** grava e recarrega o pedido, usando a conexão **Singleton** com o SQLite.
7. A **Facade** reúne tudo isso em poucas chamadas, escondendo os subsistemas de quem usa.

## Como rodar

**Requisitos:** Python 3.9 ou superior e `git`. Não é preciso instalar banco de dados: o SQLite já vem com o Python.

```bash
git clone https://github.com/nataliadsnascimento/delivery-design-patterns.git
cd delivery-design-patterns
git checkout main

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py                     # roda a demonstração completa
pytest                             # roda os testes
```

O `main.py` já recria o banco do zero a cada execução. Para recriar só o banco, com os dados iniciais, rode `python -m database.seed`. O arquivo gerado é `database/delivery.db`, que não vai para o Git.


## Estrutura do projeto

```text
delivery-design-patterns/
├── main.py                      
├── requirements.txt              
├── conftest.py                   
├── config/
│   └── configuracao.py         
├── database/
│   ├── conexao.py              
│   ├── schema.sql               
│   └── seed.py                  
├── models/
│   ├── item.py                  
│   ├── itens.py                 
│   ├── cliente.py                
│   └── pedido.py                 
├── factories/
│   └── pedido_factory.py        
├── adicionais/
│   └── decoradores.py         
├── strategies/
│   ├── frete.py               
│   └── desconto.py              
├── states/
│   └── estados_pedido.py       
├── observers/
│   └── observador.py           
├── repositories/                
│   ├── cliente_repository.py
│   ├── produto_repository.py
│   └── pedido_repository.py
├── facade/
│   └── pedido_facade.py          
├── tests/                      
├── docs/                         
└── .github/workflows/tests.yml   
```

## Os padrões em detalhe

Para cada padrão: o **problema**, como ficaria **sem** ele e o que ele **melhorou**. Os diagramas de classes mostram o papel de cada classe.

### Singleton

![Singleton](docs/01_singleton.png)

- **Problema:** parâmetros globais (taxas, limite de frete grátis) e a conexão com o banco precisam existir uma única vez. Várias instâncias dariam valores diferentes e várias conexões abertas.
- **Sem o padrão:** cada módulo criaria a sua própria configuração e abriria a sua própria conexão.
- **Com o padrão:** `Configuracao()` devolve sempre o mesmo objeto, e `ConexaoBanco.obter()` devolve sempre a mesma conexão.


### Factory Method

![Factory Method](docs/02_factory_method.png)

- **Problema:** existem três tipos de pedido (local, retirada e entrega) com regras de criação diferentes.
- **Sem o padrão:** `if/elif` espalhado pelo código, repetido em cada lugar que cria um pedido.
- **Com o padrão:** cada tipo tem a sua fábrica, e quem cria o pedido só chama `criar(cliente)`. A fábrica de entrega valida que o cliente tem endereço.

### Decorator

![Decorator](docs/03_decorator.png)

- **Problema:** os itens aceitam adicionais combináveis (borda recheada, queijo extra, bacon, embalagem para presente).
- **Sem o padrão:** uma subclasse para cada combinação (`PizzaComBordaEQueijo`, `PizzaComBaconEBorda`...), um número que explode.
- **Com o padrão:** cada adicional envolve outro `Item` e soma seu preço e sua descrição. As combinações são livres e em qualquer ordem.

### Strategy

![Strategy](docs/04_strategy.png)

- **Problema:** frete e desconto podem ser calculados de várias formas, e a regra pode mudar.
- **Sem o padrão:** vários `if/else` dentro de `Pedido.total()`, alterado a cada regra nova.
- **Com o padrão:** o pedido guarda uma estratégia de frete e outra de desconto e só chama `calcular(pedido)`. A troca pode acontecer em tempo de execução.

| Família | Estratégias |
|---|---|
| Frete | `FreteFixo`, `FretePorDistancia`, `FreteGratis` |
| Desconto | `SemDesconto`, `CupomPercentual`, `PrimeiraCompra` |

### State

![State](docs/05_state.png)

- **Problema:** o que um pedido pode fazer depende do estado em que ele está. Não se cancela um pedido já entregue.
- **Sem o padrão:** `if status == "..."` repetido em `avancar()`, `cancelar()` e em qualquer outro método.
- **Com o padrão:** cada estado é uma classe que sabe qual é o próximo estado e quais transições aceita. Uma transição inválida lança `TransicaoInvalidaError`.

Ciclo de vida: `Recebido → Preparando → ACaminho → Entregue`, com `Cancelado` como estado alternativo. O `Pedido` delega `avancar()` e `cancelar()` ao estado atual.

### Observer

![Observer](docs/06_observer.png)

- **Problema:** várias partes do sistema precisam saber quando o status muda: o cliente, a cozinha e o registro de histórico.
- **Sem o padrão:** o `Pedido` chamaria cada um diretamente, ficando acoplado a todos eles.
- **Com o padrão:** o `Pedido` (Subject) mantém uma lista de observadores e chama `notificar()` a cada mudança de estado. Adicionar um novo observador não altera o `Pedido`.

| Observador | O que faz |
|---|---|
| `NotificadorCliente` | Avisa o cliente do novo status |
| `PainelCozinha` | Mostra o pedido e os itens para a cozinha |
| `LogSistema` | Grava cada mudança na tabela `historico_status` |

### Facade

![Facade](docs/07_facade.png)

- **Problema:** para fazer um pedido completo é preciso usar fábrica, repositórios, decorators, estratégias e observadores, o que exige conhecer todas as peças.
- **Sem o padrão:** quem usa o sistema repetiria essa orquestração toda vez.
- **Com o padrão:** `PedidoFacade` oferece poucos métodos e esconde os subsistemas. Ela só orquestra e não tem regra de negócio.

Métodos: `fazer_pedido()`, `avancar_pedido()`, `cancelar_pedido()` e `consultar()`.

### Repository (complemento)

![Repository](docs/08_repository.png)

Isola todo o SQL em três classes: `ClienteRepository`, `ProdutoRepository` e `PedidoRepository`. As demais classes do sistema não conhecem o banco. Todas as consultas são parametrizadas (`?`), nunca concatenadas.

![Diagrama ER](docs/diagramaER.png)

## Equipe

| Integrante | GitHub |
|---|---|
| Antônio Sereno | [@antoniosereno95](https://github.com/antoniosereno95) |
| Jamili Martins | [@Jamili-Martins](https://github.com/Jamili-Martins) |
| Lucas Albuquerque | [@lucas-allb](https://github.com/lucas-allb) |
| Natália Nascimento | [@nataliadsnascimento](https://github.com/nataliadsnascimento) |