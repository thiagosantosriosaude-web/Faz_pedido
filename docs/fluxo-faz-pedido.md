# Faz Pedido — visão geral do fluxo

## 1. Qual é a ideia?

O Faz Pedido é um projeto de aprendizado para uma loja de salgadinhos. A loja guarda sua produção congelada em pacotes no freezer e oferece:

- **Combos fritos:** o cliente escolhe uma quantidade e distribui os salgadinhos entre os produtos disponíveis.
- **Pacotes congelados:** o cliente compra pacotes fechados para levar.

O objetivo é ajudar a controlar produtos, estoque e pedidos. Nesta etapa, estamos construindo e aprendendo a lógica em Python.

## 2. O que cadastramos?

| Cadastro | Exemplo | Para que serve? |
|---|---|---|
| Produto | Coxinha de frango | Identificar o salgadinho. |
| Opção de pacote | Pacote com 25 coxinhas por R$ 12,00 | Definir quantidade e preço de uma opção de pacote fechado. |
| Combo | 10 salgados por R$ 7,00 | Oferecer uma quantidade de salgadinhos por um preço. |

Um produto pode ter opções de pacote de tamanhos diferentes. O combo não tem estoque próprio: ele usa as unidades dos produtos escolhidos pelo cliente.

## 3. Como o estoque é abastecido?

O lojista registra a entrada da produção em **pacotes fechados**. Depois, pode abrir um pacote para disponibilizar suas unidades aos combos fritos.

```text
Entrada: 3 pacotes fechados de 25 coxinhas
                     ↓
Lojista abre 1 pacote
                     ↓
Saldo: 2 pacotes fechados
       25 coxinhas disponíveis para fritura
```

As coxinhas do pacote aberto ainda estão congeladas no freezer, mas aquele pacote não pode mais ser vendido fechado. A abertura fica registrada no histórico.

## 4. Como o cliente faz um pedido?

Um pedido pode conter vários combos e pacotes congelados. Em cada combo, a soma dos produtos escolhidos deve ser igual à quantidade oferecida.

```text
Cliente escolhe um combo de 20
             ↓
Escolhe 10 coxinhas e 10 quibes
             ↓
Adiciona, se quiser, pacotes congelados
             ↓
Envia o pedido
```

O pedido também pode ter uma observação geral, como “não fritar demais”. A cobrança é feita fora do sistema.

## 5. O que acontece quando o pedido é enviado?

O serviço de pedidos confere os itens e verifica se há quantidade disponível de cada produto e pacote. Se estiver tudo disponível, ele reserva as quantidades e o pedido passa a **aguardar aceite**.

**Reservar** significa separar uma quantidade para um pedido. Ela ainda está no estoque físico, mas não deve ser oferecida a outro pedido.

```text
Disponível = estoque físico − reservado
```

Exemplo: se há 25 coxinhas no freezer e 10 ficam reservadas, ainda há 25 fisicamente, mas apenas 15 estão disponíveis para novos pedidos. Se faltar estoque para algum item, o envio é recusado.

No envio, o pedido recebe data, hora e um código como `202612-000001`. Enquanto está em rascunho, ainda não tem código nem data de envio.

## 6. Aceite e cancelamento

### Quando o lojista aceita

O sistema confirma a saída das quantidades reservadas. O estoque físico e a reserva diminuem, e o pedido passa a **aceito**.

| Situação | Estoque físico | Reservado | Disponível |
|---|---:|---:|---:|
| Após reservar 10 de 25 coxinhas | 25 | 10 | 15 |
| Após aceitar o pedido | 15 | 0 | 15 |

### Se cancelar antes do aceite

As reservas são liberadas. O estoque físico não muda, pois os produtos ainda não haviam saído.

### Se cancelar depois do aceite

O lojista informa quais itens podem voltar ao estoque. Por exemplo, um pacote não entregue pode voltar; salgadinhos já fritos não devem retornar como unidades congeladas.

Na implementação atual, a devolução é escolhida por **item completo**: todo o combo escolhido ou toda a quantidade de uma linha de pacote.

## 7. Por que guardar um histórico?

O saldo mostra **quanto existe agora**. O histórico ajuda a entender **o que aconteceu**: entradas, aberturas, saídas, ajustes e devoluções.

As saídas e devoluções realizadas pelo serviço de pedidos registram o código do pedido. Assim, podemos identificar a que pedido uma movimentação se refere.

Se a contagem física for diferente do saldo, o lojista pode registrar um ajuste com motivo. O ajuste não pode deixar o estoque abaixo do que já está reservado.

## 8. Como os arquivos conversam?

```text
Produto e opções de pacote ──→ EstoqueService
                                      ↑
Combo ──→ ItemCombo ──┐              │
                      ├──→ Pedido ──→ PedidoService
Opção de pacote ──→ ItemPacote ──────┘
```

Em termos simples:

- `produto.py`, `opcao_pacote.py` e `combo.py` representam os cadastros.
- Os arquivos `*_service.py` organizam operações, como cadastrar, consultar e trabalhar com o estoque e os pedidos.
- `item_combo.py` e `item_pacote.py` representam escolhas para o pedido.
- `pedido.py` reúne os itens e calcula o total; `pedido_service.py` coordena envio, aceite e cancelamento com o estoque.

## 9. O que já temos e o que vem depois?

**Hoje:** temos um protótipo em Python, testado passo a passo no terminal. Os dados ficam em memória e desaparecem quando o Python é encerrado. Os exemplos ainda não formam uma interface de cardápio para o cliente.

**Pontos a evoluir:**

- Guardar produtos, estoque, histórico e pedidos no MySQL.
- Garantir que a sequência dos pedidos seja única e não reinicie. No protótipo atual ela reinicia ao encerrar o Python.
- Proteger as operações de reserva e estoque quando houver acessos simultâneos e garantir que operações com vários itens sejam concluídas juntas.
- Ligar reservas de forma duradoura aos pedidos e ampliar a rastreabilidade do histórico.
- Construir a API com FastAPI e, depois, a interface com React.

## 10. Sugestão de roteiro para apresentação

1. **Problema:** como organizar estoque e pedidos de uma loja de salgadinhos?
2. **Produtos e ofertas:** explicar produto, pacote congelado e combo.
3. **Estoque:** mostrar a entrada e a abertura de um pacote.
4. **Pedido:** apresentar uma escolha com combo e pacote.
5. **Reserva e aceite:** explicar por que disponível e físico não são sempre iguais.
6. **Cancelamento e histórico:** mostrar como uma devolução pode ser registrada.
7. **Próximos passos:** banco de dados, API e interface.

## 11. Roteiro complementar: apresentando o back-end

Além de apresentar a necessidade da loja, você pode mostrar **como o código recebe uma solicitação, verifica as regras e altera os dados**. Abaixo está uma sugestão de roteiro usando o envio e o aceite de um pedido.

### 11.1. O papel do back-end

O back-end contém a lógica que faz o sistema funcionar: ele organiza os dados, aplica as regras de negócio e coordena as operações.

Neste protótipo, nós chamamos essa lógica diretamente pelo Python no terminal. No futuro, a ideia é que uma API com FastAPI receba as solicitações e chame essa mesma lógica. **A API ainda não foi implementada.**

### 11.2. Os dados envolvidos

Para explicar um pedido, apresente primeiro os objetos que participam dele:

| Arquivo | Responsabilidade no exemplo |
|---|---|
| `produto.py` | Representa um produto, como coxinha. |
| `opcao_pacote.py` | Relaciona o produto a uma opção de pacote, com unidades e preço. |
| `combo.py` | Representa uma oferta com nome, quantidade e preço. |
| `item_combo.py` | Guarda um combo escolhido e a distribuição dos produtos. |
| `item_pacote.py` | Guarda uma opção de pacote e a quantidade escolhida. |
| `pedido.py` | Reúne os itens, guarda informações do pedido e calcula o total. |

Uma forma de explicar a ligação é: **o pedido tem itens; o item de combo tem escolhas de produtos; e o item de pacote está ligado a uma opção de pacote, que por sua vez está ligada a um produto.**

### 11.3. Os serviços e suas ligações

Os serviços reúnem operações que usam esses objetos:

- `ProdutoService`: cadastra e busca produtos.
- `OpcaoPacoteService`: cadastra opções vinculadas aos produtos.
- `EstoqueService`: controla saldos, reservas e movimentações.
- `PedidoService`: coordena o envio, o aceite e o cancelamento com o estoque.

As dependências são passadas quando criamos os serviços. Por exemplo:

```python
pacotes = OpcaoPacoteService(produtos)
estoque = EstoqueService(pacotes)
servico_pedidos = PedidoService(estoque)
```

Isso permite que o serviço de pedidos use o estoque; que o estoque consulte as opções de pacote; e que o cadastro de opções encontre os produtos. Nesse trecho, os nomes `produtos`, `pacotes` e `estoque` representam objetos criados anteriormente.

### 11.4. Caminho de execução: envio de um pedido

Use um exemplo de pedido com **10 coxinhas em um combo e 1 pacote congelado**:

```text
pedido.adicionar_combo(item_combo)
pedido.adicionar_pacote(item_pacote)
              ↓
servico_pedidos.enviar(pedido)
              ↓
PedidoService confere os itens e soma quantidades repetidas
              ↓
EstoqueService informa as quantidades disponíveis
              ↓
PedidoService solicita a reserva das unidades e do pacote
              ↓
Pedido recebe código, data e situação “aguardando aceite”
```

Se faltar estoque, o envio apresenta um `ValueError` e o pedido permanece em rascunho. Se algum erro ocorrer durante as reservas, o serviço tenta liberar as reservas que já tiver feito naquela tentativa.

### 11.5. Caminho de execução: aceite e histórico

```text
servico_pedidos.aceitar(pedido)
              ↓
PedidoService confere a situação e as reservas
              ↓
EstoqueService confirma a saída das quantidades reservadas
              ↓
EstoqueService registra as saídas no histórico
              ↓
Pedido passa para “aceito”
```

As movimentações de saída feitas pelo serviço de pedidos incluem o código do pedido. Em um cancelamento após o aceite, os itens escolhidos para devolução voltam ao estoque e geram registros de devolução.

### 11.6. Conceitos de Python para destacar

- **Classe e objeto:** `Produto` é uma classe; uma coxinha criada com `Produto("Coxinha")` é um objeto.
- **Método:** uma função ligada a um objeto, como `estoque.abrir_pacote(...)`.
- **Dicionário:** relaciona uma chave a um valor, como um código de produto ao objeto cadastrado.
- **Lista e `for`:** permitem guardar e percorrer itens ou movimentações.
- **`if` e `raise ValueError`:** verificam regras e sinalizam uma operação inválida.
- **`@property` e setter:** permitem consultar e validar atributos, como o nome e o preço.
- **`Decimal`:** é usado nos preços para trabalhar com valores decimais.

### 11.7. Limites do protótipo para mencionar

O fluxo apresentado funciona **em memória e no terminal**. Ainda precisamos persistir os dados no MySQL, garantir a sequência permanente dos pedidos e proteger operações simultâneas. A API com FastAPI e a interface React são próximas etapas, não partes já concluídas.
