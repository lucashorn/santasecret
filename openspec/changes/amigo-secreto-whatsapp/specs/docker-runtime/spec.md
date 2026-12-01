## Purpose

Garante que todo o sistema rode em Docker com um único comando, preservando dados e sessão do WhatsApp e permitindo ao usuário autenticar via QR Code.

## ADDED Requirements

### Requirement: Execução com um comando
O sistema SHALL subir completo (aplicação web e navegador) com `docker compose up --build`, sem dependências instaladas no host.

#### Scenario: Subida
- **WHEN** o usuário executa `docker compose up --build`
- **THEN** a tela de login fica acessível na porta publicada

### Requirement: Persistência de dados e sessão
O sistema SHALL manter participantes, sorteio, log e perfil do navegador em volume Docker, sobrevivendo a recriação do contêiner.

#### Scenario: Recriar contêiner
- **WHEN** o contêiner é recriado
- **THEN** participantes, sorteio e sessão do WhatsApp continuam disponíveis

### Requirement: Acesso ao QR Code
O sistema SHALL permitir ao usuário visualizar o navegador do WhatsApp Web (para escanear o QR Code e acompanhar a automação) a partir do seu próprio navegador.

#### Scenario: Escanear QR
- **WHEN** a sessão não está autenticada
- **THEN** o usuário consegue ver o QR Code por uma URL do sistema e escanear com o celular

### Requirement: Configuração por ambiente
O sistema SHALL ler credenciais de acesso, chave secreta, porta e intervalo (mínimo/máximo) de variáveis de ambiente, com padrão 30 e 90 segundos.

#### Scenario: Valores padrão
- **WHEN** as variáveis de intervalo não são definidas
- **THEN** o sistema usa 30 s e 90 s
