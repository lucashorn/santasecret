## Why

O processo de organizar um amigo secreto costuma depender de planilhas, mensagens manuais e muita coordenação. Este projeto elimina a etapa manual ao centralizar a configuração dos participantes, gerar o sorteio de forma segura e disparar as mensagens de WhatsApp por meio de automação controlada, reduzindo erros e acelerando a execução do evento.

## What Changes

- Cria uma tela de configuração para cadastrar nomes e números de telefone dos participantes.
- Persiste os dados em um arquivo JSON para manter a base de participantes e o histórico do sorteio.
- Implementa a lógica de sorteio do amigo secreto, evitando auto-associação e garantindo uma distribuição válida.
- Salva o resultado do sorteio em um arquivo de saída para conferência posterior.
- Dispara mensagens automáticas por WhatsApp usando Chromium em uma sessão real de navegador, simulando um usuário para reduzir bloqueios da plataforma.
- Adiciona controle de delays aleatórios entre as mensagens para evitar padrões detectáveis.
- Permite acesso inicial ao painel de configuração com credenciais admin/admin e uma camada simples de autenticação.

## Capabilities

### New Capabilities
- `participant-configuration`: gerenciamento da lista de participantes, inclusão de nome e telefone e armazenamento em arquivo JSON.
- `secret-santa-draw`: lógica de sorteio, validação e persistência do resultado final.
- `whatsapp-dispatch`: automação de envio de mensagens via WhatsApp com controle de atraso e integração com Chromium.

### Modified Capabilities
- Nenhuma.

## Impact

- Aplicação web local ou servidor simples para administração do sorteio.
- Persistência em arquivos JSON/JSON.txt no filesystem do projeto.
- Automação de navegador baseada em Chromium para interação com WhatsApp Web.
- Dependência de contatos e rede de contatos do usuário para localizar destinatários ou envio via número direto.
- Processos de logística e envio: histórico, retries e logs de execução.
