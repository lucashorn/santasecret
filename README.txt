AMIGO SECRETO COM ENVIO POR WHATSAPP
====================================

O QUE É
-------
Aplicação web (Flask) para organizar um amigo secreto. Você cadastra os
participantes (nome + telefone), o sistema faz o sorteio sem ninguém tirar a
si mesmo e avisa cada pessoa, pelo WhatsApp Web, quem ela tirou. Os pares NUNCA
aparecem na tela: só quem recebe a mensagem sabe quem tirou.

O envio é feito por automação de navegador (Playwright + Chromium) rodando
dentro de um container Docker. Você acompanha e escaneia o QR Code do WhatsApp
por um navegador remoto (noVNC).


COMO FUNCIONA
-------------
1. Cadastro: informe nome e telefone (com DDD; o país padrão é o Brasil, +55).
   Os telefones aparecem mascarados na tela e nos relatórios.
2. Sorteio: o botão "Realizar sorteio" gera os pares (mínimo de 3
   participantes). Cadastrar ou remover alguém depois do sorteio invalida o
   sorteio e é preciso sortear de novo.
3. Conexão com o WhatsApp: na primeira vez, abra o noVNC e escaneie o QR Code
   com o celular. A sessão fica salva no volume do Docker e não precisa ser
   repetida.
4. Envio: "Iniciar / retomar envio" manda as mensagens uma a uma, com intervalo
   aleatório entre 40 s e 240 s, simulando comportamento humano.
   Para cada pessoa o sistema:
     - envia, na conversa "Você", um link api.whatsapp.com/send?phone=NUMERO;
     - clica no link e em "Conversar com" para abrir a conversa com o número
       (funciona mesmo se o número não estiver salvo nos contatos);
     - envia a mensagem (modelo em santa/message_template.txt);
     - por padrão, apaga a mensagem "para mim" em seguida (DELETE_AFTER_SEND=1),
       para o remetente não ver quem tirou quem.
5. Você pode cancelar e retomar o envio. Quem já recebeu não recebe de novo.
   O botão "Reenviar" é explícito, por pessoa. Falhas consecutivas
   (DISPATCH_MAX_FAILURES) interrompem o disparo.
6. Boletim: baixe o relatório do envio em CSV ou PDF (/report), com status por
   participante e telefones mascarados.

Ordem do envio: segue a ordem dos pares gravada no momento do sorteio.

Estrutura do projeto:
  app.py                  rotas Flask e autenticação
  santa/draw.py           algoritmo do sorteio
  santa/participants.py   cadastro, validação e máscara de telefone
  santa/dispatch.py       fila e estado do envio
  santa/report.py         boletim em CSV/PDF
  santa/whatsapp/         automação do WhatsApp Web (Playwright)
    selectors.py          seletores da tela (podem precisar de calibração)
  templates/, static/     interface
  docker/start.sh         sobe Xvfb + noVNC + a aplicação
  tests/                  testes automatizados
  openspec/               especificações do projeto


COMO INSTALAR (DOCKER)
----------------------
Requisitos: Docker e Docker Compose, e um celular com WhatsApp.
Recomenda-se usar um número secundário (veja "ATENÇÃO").

  git clone <URL-DO-REPOSITORIO> amigo-secreto
  cd amigo-secreto
  cp .env.example .env        # edite o .env e troque TODAS as senhas
  docker compose up --build -d

Acessos:
  Aplicação ....... http://localhost:5001
                    login: ADMIN_USER / ADMIN_PASSWORD do .env
  WhatsApp (QR) ... http://localhost:6080/vnc.html
                    senha: VNC_PASSWORD do .env

Os dados (participantes, sorteio, estado do envio e sessão do WhatsApp) ficam
no volume Docker "secret-santa-data" (/app/data no container). NÃO versione
essa pasta: ela contém nomes, telefones e a sessão do seu WhatsApp.

Comandos úteis:
  docker compose logs -f          ver logs
  docker compose restart          reiniciar
  docker compose down             parar (mantém os dados)
  docker compose down -v          parar e APAGAR todos os dados

Para colocar em produção, defina APP_ENV=production: nesse modo a aplicação
recusa iniciar com senha ou SECRET_KEY padrão. Não exponha as portas 5001 e
6080 diretamente na internet; use VPN ou proxy reverso com HTTPS.


COMO USAR (PASSO A PASSO)
-------------------------
1. Abra http://localhost:5001 e faça login.
2. Cadastre os participantes (mínimo 3).
3. Clique em "Realizar sorteio". Se quiser, renomeie o sorteio (ele aparece na
   mensagem).
4. Clique em "Iniciar / retomar envio".
5. Na primeira vez, abra http://localhost:6080/vnc.html, digite a senha do VNC e
   escaneie o QR Code no celular (WhatsApp > Aparelhos conectados).
6. Acompanhe o andamento pela tela. As mensagens saem com intervalos de 40 a
   240 segundos; 20 pessoas levam cerca de uma hora.
7. Ao terminar, baixe o boletim (CSV ou PDF). Quem falhou pode ser reenviado
   individualmente, ou basta clicar de novo em "Iniciar / retomar envio".
8. "Resetar" limpa participantes e sorteio e mantém a sessão do
   WhatsApp.


VARIÁVEIS DE AMBIENTE
---------------------
  APP_ENV              development (padrão) ou production
  SECRET_KEY           chave de sessão do Flask
  ADMIN_USER           usuário do painel (padrão: admin)
  ADMIN_PASSWORD       senha do painel (padrão: admin)
  VNC_PASSWORD         senha do noVNC (QR Code)
  VNC_VIEW_ONLY        1 = noVNC só visualização (padrão); 0 = permite interagir
  DELETE_AFTER_SEND    1 = apaga a mensagem para o remetente após enviar (padrão)
  DISPATCH_DELAY_MIN   intervalo mínimo entre envios, em segundos (padrão 40)
  DISPATCH_DELAY_MAX   intervalo máximo entre envios, em segundos (padrão 240)
  DISPATCH_MAX_FAILURES falhas seguidas até parar o disparo (padrão 3)
  WHATSAPP_AUTH_WAIT   tempo para escanear o QR Code, em segundos (padrão 180)
  DATA_DIR             pasta de dados (padrão /app/data no container)
  PORT                 porta interna da aplicação (padrão 5000)


RODANDO SEM DOCKER (DESENVOLVIMENTO)
------------------------------------
Requer Python 3.10+.

  python -m venv .venv && source .venv/bin/activate
  pip install -r requirements.txt
  playwright install chromium
  python app.py

Sem Docker não há noVNC: o Chromium abre na própria máquina para o QR Code.

Testes:
  pip install -r requirements.txt
  python -m pytest


SOLUÇÃO DE PROBLEMAS
--------------------
- "Não foi possível abrir a conversa com o número": o clique no link do número
  não abriu a conversa (costuma ser intermitente). Clique em "Iniciar / retomar
  envio" para tentar de novo. Se persistir, confira o telefone cadastrado.
  Capturas de tela de falha ficam em data/debug/ (no volume).
- QR Code não aparece ou a autenticação expira: reinicie o envio e escaneie
  dentro de WHATSAPP_AUTH_WAIT segundos.
- Mensagens não saem após uma atualização do WhatsApp Web: os seletores em
  santa/whatsapp/selectors.py precisam de calibração com o HTML atual.


ATENÇÃO
-------
Automatizar o WhatsApp Web viola os termos de uso da Meta e pode levar ao
bloqueio da conta, mesmo com intervalos e comportamento humano. Use por sua
conta e risco, de preferência com um número secundário e poucas mensagens.
Todo o conteúdo do .env e da pasta data/ é sensível: nunca publique.
