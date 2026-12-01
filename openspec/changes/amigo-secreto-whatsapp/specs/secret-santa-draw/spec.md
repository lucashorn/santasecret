## Purpose

Realiza o sorteio do amigo secreto entre os participantes cadastrados, garantindo regras de validade e preservando o sigilo do resultado.

## ADDED Requirements

### Requirement: Sorteio sem auto-associação
O sistema SHALL gerar um sorteio em que cada participante tira exatamente um outro participante e é tirado por exatamente um participante, e ninguém tira a si mesmo.

#### Scenario: Sorteio válido
- **WHEN** o usuário aciona o sorteio com 3 ou mais participantes
- **THEN** o sistema gera pares formando uma permutação sem pontos fixos

#### Scenario: Participantes insuficientes
- **WHEN** o usuário aciona o sorteio com menos de 3 participantes
- **THEN** o sistema recusa e informa o número mínimo exigido

### Requirement: Persistência do resultado
O sistema SHALL persistir o resultado do sorteio, para que o disparo possa ocorrer depois e sobreviva a reinicializações.

#### Scenario: Reinício do serviço
- **WHEN** o serviço é reiniciado após um sorteio
- **THEN** o resultado do sorteio continua disponível para o disparo

### Requirement: Sigilo do resultado
O sistema SHALL NOT exibir quem tirou quem na tela por padrão; a tela mostrará apenas que o sorteio foi realizado, a data e o status de envio por participante.

#### Scenario: Tela após o sorteio
- **WHEN** o sorteio é concluído
- **THEN** a tela não lista os pares sorteados e exibe apenas o status do sorteio

### Requirement: Novo sorteio
O sistema SHALL exigir confirmação explícita para refazer um sorteio já existente e SHALL zerar o status de envio ao refazê-lo.

#### Scenario: Refazer sorteio
- **WHEN** o usuário confirma refazer o sorteio
- **THEN** um novo resultado substitui o anterior e todos os envios voltam para "pendente"
