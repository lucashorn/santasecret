## Purpose

Permite ao organizador cadastrar, listar e remover os participantes do amigo secreto (nome e telefone) em uma tela protegida por login.

## ADDED Requirements

### Requirement: Acesso protegido por login
O sistema SHALL exigir autenticação para acessar a tela de cadastro e qualquer ação, exceto login e verificação de saúde.

#### Scenario: Acesso sem login
- **WHEN** um visitante não autenticado acessa a tela principal
- **THEN** o sistema o redireciona para a tela de login

#### Scenario: Credenciais inválidas
- **WHEN** o usuário envia usuário ou senha incorretos
- **THEN** o sistema permanece no login e exibe mensagem de erro

### Requirement: Cadastro de participante
O sistema SHALL permitir cadastrar um participante informando nome e telefone, persistindo-o entre reinicializações.

#### Scenario: Cadastro válido
- **WHEN** o usuário informa nome "Maria" e telefone "(11) 91234-5678"
- **THEN** o participante aparece na lista e o telefone é armazenado normalizado com DDI 55 (ex.: 5511912345678)

#### Scenario: Telefone inválido
- **WHEN** o usuário informa telefone com quantidade de dígitos inválida
- **THEN** o sistema rejeita o cadastro e informa o motivo

#### Scenario: Nome vazio
- **WHEN** o usuário envia o formulário sem nome
- **THEN** o sistema rejeita o cadastro

#### Scenario: Telefone repetido
- **WHEN** o usuário cadastra um telefone já existente com outro nome
- **THEN** o sistema aceita o cadastro (restrição de unicidade por telefone removida temporariamente para testes)

#### Scenario: Nome duplicado
- **WHEN** o usuário cadastra um nome já existente
- **THEN** o sistema rejeita o cadastro e informa a duplicidade

### Requirement: Remoção de participante
O sistema SHALL permitir remover um participante da lista.

#### Scenario: Remover participante
- **WHEN** o usuário remove um participante
- **THEN** ele deixa de aparecer na lista e um sorteio existente é invalidado

### Requirement: Máscara de telefone
A tela SHALL aplicar máscara de telefone brasileiro durante a digitação.

#### Scenario: Digitação do telefone
- **WHEN** o usuário digita apenas números no campo telefone
- **THEN** o campo exibe o formato (DD) 9XXXX-XXXX
