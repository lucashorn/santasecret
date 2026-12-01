## Purpose

Envia a cada participante, via WhatsApp Web automatizado com comportamento semelhante ao de um usuário real, a mensagem informando quem ele tirou no amigo secreto, reduzindo o risco de bloqueio da conta.

## ADDED Requirements

### Requirement: Mensagem ao sorteador
O sistema SHALL enviar a cada participante (sorteador) uma mensagem contendo o nome do participante que ele tirou.

#### Scenario: Conteúdo da mensagem
- **WHEN** o disparo envia a mensagem para "Ana" que tirou "Bruno"
- **THEN** a mensagem é entregue ao telefone de Ana e menciona o nome "Bruno"

### Requirement: Intervalo aleatório entre mensagens
O sistema SHALL aguardar entre 30 e 90 segundos (inclusive), com valor aleatório a cada envio, entre o fim de um envio e o início do seguinte.

#### Scenario: Intervalo respeitado
- **WHEN** duas mensagens consecutivas são enviadas
- **THEN** o intervalo entre elas é no mínimo 30 s e no máximo 90 s

#### Scenario: Primeiro envio
- **WHEN** o disparo começa
- **THEN** o primeiro envio não precisa aguardar o intervalo, mas ocorre somente após o WhatsApp Web estar autenticado

### Requirement: Abertura de conversa via link do número
O sistema SHALL abrir a conversa com o participante enviando, na conversa do próprio usuário ("Você"), o link do número (`api.whatsapp.com/send/?phone=<número>`), clicando nesse link (e na opção de conversar, se o WhatsApp a exibir) para entrar na conversa com o número e então enviar a mensagem. O sistema SHALL NOT navegar diretamente para URLs de envio no navegador.

#### Scenario: Abertura da conversa
- **WHEN** o sistema precisa enviar a mensagem a um participante
- **THEN** envia o link do número na conversa "Você", clica nele, confirma que a conversa aberta é a do número e envia a mensagem

#### Scenario: Número sem WhatsApp
- **WHEN** o WhatsApp informa que o número não está registrado
- **THEN** o sistema registra falha "número sem WhatsApp" para o participante e prossegue para o próximo

#### Scenario: Conversa incorreta
- **WHEN** a conversa aberta não corresponde ao número esperado
- **THEN** o sistema não envia a mensagem e registra falha

### Requirement: Comportamento humanizado
O sistema SHALL digitar mensagens com intervalos variáveis entre caracteres, realizar pausas e movimentos/cliques com pequena variação, usar perfil de navegador persistente com parâmetros realistas (user-agent, idioma, fuso, viewport) e executar o navegador em modo com janela (não headless).

#### Scenario: Digitação
- **WHEN** o sistema escreve a mensagem
- **THEN** os caracteres são digitados com atraso variável em vez de inseridos de uma só vez

### Requirement: Sessão persistente e login por QR Code
O sistema SHALL manter a sessão do WhatsApp Web entre execuções e SHALL informar ao usuário, na tela, quando for necessário escanear o QR Code, sem iniciar envios até a autenticação.

#### Scenario: Sessão não autenticada
- **WHEN** o WhatsApp Web exibe o QR Code
- **THEN** o sistema não envia mensagens e a tela instrui o usuário a escanear

#### Scenario: Sessão válida
- **WHEN** o perfil já está autenticado
- **THEN** o disparo prossegue sem pedir novo QR Code

### Requirement: Execução em segundo plano com progresso
O sistema SHALL executar o disparo em segundo plano e exibir o progresso (pendente, enviando, enviado, falhou) por participante, sem bloquear a requisição HTTP.

#### Scenario: Acompanhamento
- **WHEN** o usuário inicia o disparo
- **THEN** a tela responde imediatamente e atualiza o status de cada participante conforme avança

### Requirement: Cancelamento e retomada sem duplicidade
O sistema SHALL permitir cancelar o disparo em andamento e retomar depois, enviando apenas aos participantes que ainda não receberam; SHALL NOT enviar mais de uma vez a mesma mensagem ao mesmo participante, salvo reenvio explícito.

#### Scenario: Retomada
- **WHEN** o usuário retoma um disparo interrompido
- **THEN** somente participantes com status pendente ou falhou recebem mensagem

#### Scenario: Disparo concorrente
- **WHEN** já existe um disparo em andamento e o usuário inicia outro
- **THEN** o sistema recusa o novo disparo

### Requirement: Registro de envios
O sistema SHALL registrar cada tentativa com participante, status, motivo e data/hora, sem registrar o amigo sorteado no log.

#### Scenario: Falha registrada
- **WHEN** um envio falha por seletor não encontrado
- **THEN** o log registra status "falhou" com o motivo e o disparo continua nos demais após o intervalo

### Requirement: Parada em sinais de risco
O sistema SHALL interromper o disparo quando detectar aviso de bloqueio/limitação, perda de sessão ou falhas consecutivas (3), informando o usuário.

#### Scenario: Falhas consecutivas
- **WHEN** ocorrem 3 falhas consecutivas
- **THEN** o disparo é interrompido com status "pausado por falhas"

### Requirement: Exclusão da mensagem após o envio
Após confirmar o envio, o sistema SHALL apagar a mensagem enviada somente para o usuário ("Apagar para mim"), imediatamente, e SHALL NOT usar "Apagar para todos". O resultado da exclusão SHALL ser registrado por participante (apagada, não apagada com motivo, ou não realizada) e constar no boletim com data e hora.

#### Scenario: Mensagem apagada
- **WHEN** o envio é confirmado e a exclusão para o usuário é concluída
- **THEN** a mensagem some da conversa do usuário, o participante fica marcado como "apagada" e o boletim registra a data e hora da exclusão

#### Scenario: Falha ao apagar
- **WHEN** o menu ou o botão "Apagar para mim" não é encontrado
- **THEN** o envio continua válido, o participante fica marcado como "NÃO apagada" com o motivo, o boletim destaca o aviso e o sistema salva captura e HTML do menu para calibração
