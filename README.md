# Manutenção RD - GYN

Criador: **Leonardo de Souza Neres**.

Sistema web com o módulo **Gerador de Ofício AMMA**. Gera PDF, Word (.docx) ou um ZIP com ambos, usando o mesmo modelo de conteúdo. Interface em português, responsiva, com localização e foto por ponto, assinatura editável e clientes beneficiados opcionais.

## Executar

Requer Python 3.12 (versão usada na validação).

```bash
cd /workspace/Sistema-MAN-RD
python -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python app.py
```

O servidor de desenvolvimento escuta na porta 5000. `GET /health` informa a disponibilidade. Não precisa de banco de dados, credenciais ou serviços externos. Fotos e documentos são processados em memória e não são persistidos no servidor. O formulário preserva os campos e arquivos após erros de validação, enquanto a página permanecer aberta.

## Identidade visual do documento

- **Logo oficial:** adicione `assets/logo.png` ou anexe-o no formulário. O repositório inicial não continha esse arquivo. O sistema exige um logo para gerar o documento, remove bordas transparentes e o repete em todas as páginas. Não inclui um logo fictício.
- **Times New Roman:** o DOCX define Times New Roman, tamanho 11, espaçamento 1,5 e corpo justificado. Para incorporá-la também ao PDF, disponibilize arquivos licenciados `assets/fonts/times.ttf` e `assets/fonts/timesbd.ttf` e reinicie o servidor. Sem esses arquivos, o PDF incorpora Liberation Serif (licença SIL OFL, incluída), com métricas compatíveis com Times New Roman. Essa substituição é uma limitação conhecida frente ao requisito da fonte exata.
- Cabeçalho e rodapé são repetidos; fotografias mantêm suas proporções. Um ofício curto com um ponto cabe em uma página. Conteúdo longo ocupa mais páginas. A paginação do Word pode variar conforme a fonte instalada e o aplicativo utilizado para abrir o arquivo.

## Validações

Localização e foto são obrigatórias em cada ponto. Até 20 pontos, imagens PNG/JPG/WebP e requisição total de até 45 MB. Cidade, data, signatário e cargo são obrigatórios. Quantidade de clientes aceita inteiro positivo de até nove dígitos e é omitida do documento quando vazia. Número do ofício é opcional.

```bash
.venv/bin/python -m pytest -q
# Com o servidor iniciado e Chromium disponível em /usr/bin/chromium:
.venv/bin/python tests/browser_smoke.py
```

Os testes cobrem conteúdo dos dois formatos, negrito da quantidade, paginação PDF, cabeçalho/rodapé, recorte transparente, entradas inválidas e ZIP. O teste de navegador cobre inclusão/remoção, erros sem perda de dados e arquivos, download e ausência de overflow em celular. Os anexos sintéticos são usados somente pelos testes; seus resultados ficam em `.runtime/`, ignorada pelo Git. A paginação visual do DOCX não foi validada em Microsoft Word ou LibreOffice nesta máquina.

## Estrutura

- `app.py`: servidor, validação e tratamento das imagens.
- `documents.py`: conteúdo compartilhado e renderização PDF/DOCX.
- `templates/index.html`, `static/`: interface.
- `requirements.lock`: versões completas usadas na validação, incluindo ferramentas de teste.

O comando acima inicia um servidor de desenvolvimento. A publicação de um serviço de produção requer um servidor WSGI e a configuração de hospedagem correspondente.

## Usar no GitHub Codespaces

No repositório GitHub, abra **Code → Codespaces → Create codespace on main**. A configuração `.devcontainer/devcontainer.json` instala as dependências e inicia a aplicação automaticamente. Após o preparo, abra a aba **Ports** e use **Open in Browser** na porta **5000**. Mantenha a visibilidade da porta privada para uso pessoal.

Para reiniciar manualmente: `bash .devcontainer/start.sh`. Os logs ficam em `.runtime/server.log`. Um Codespace é um ambiente de desenvolvimento e está sujeito à cota e cobrança da conta GitHub; não equivale a hospedagem permanente.

## Cronograma PTP

A aba `/cronograma-ptp` oferece calendário mensal e cadastro diário de equipe, subestação, tipo de equipe, serviço, prioridade e revisão de coerência. Permite incluir, editar e excluir; oferece validação Ok, Incoerente ou Improcedente e observações opcionais. A conferência automática verifica preenchimento e impede OSEs repetidas; para serviços sem OSE, impede dois cadastros da mesma equipe no mesmo dia. Ela não substitui a conferência técnica pelo responsável. Alterações concorrentes são detectadas para não sobrescrever edições de outra pessoa.

### Armazenamento compartilhado (Supabase)

O cronograma agora lê e grava serviços no mesmo Supabase do mural. A consulta é pública para visitantes do site; criar, editar, excluir, importar e publicar dados locais exige a chave `MURAL_ADMIN_TOKEN`, aplicada em **Configurações**, na engrenagem ao lado do nome do criador. A autorização dura até 30 dias neste navegador, em cookie assinado HttpOnly; a chave não é persistida no armazenamento da página. Não é necessário configurar `DATABASE_URL`.

**Ativação:** execute [`supabase/ptp.sql`](supabase/ptp.sql) no SQL Editor do Supabase. O script cria `ptp_events` e funções transacionais, com RLS e acesso direto restrito. Use as variáveis já existentes `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` e `MURAL_ADMIN_TOKEN` na Vercel e faça novo deploy.

No navegador onde estavam os registros, abra **Configurações → Chave de edição**, aplique a chave e, em **Sincronização do cronograma**, clique em **Publicar serviços deste navegador**. Nenhum dado local é removido. Serviços idênticos são ignorados; OSEs ou identificadores divergentes ficam para revisão e não são sobrescritos. OSE é única; sem OSE, a chave é equipe normalizada + data. A importação usa lotes de 100; se houver falha após alguns lotes, eles permanecem salvos e repetir a publicação não os duplica. O relatório mostra o total confirmado e as divergências.

**Exportar backup** baixa a versão compartilhada carregada. **Baixar cópia dos dados locais** exporta o armazenamento antigo, inclusive se a conexão falhar. **Importar backup** adiciona serviços ao Supabase sem substituir existentes. As alterações são verificadas automaticamente a cada 15 segundos enquanto a página está visível e sem formulários abertos. O botão **Atualizar** continua disponível. Edições e exclusões conferem a versão dentro de uma transação e rejeitam mudanças sobre versões antigas. Sem conexão, a cópia local pode ser visualizada, com aviso explícito de que não está sincronizada; gravações não caem silenciosamente no navegador.

Validação: `.venv/bin/python -m pytest -q` e, com o servidor iniciado, `.venv/bin/python tests/ptp_shared_smoke.py`. Os scripts antigos com `local` no nome documentam o fluxo anterior e não representam mais o armazenamento ativo.

### Importar planilha PTP

Use **Importar planilha** e selecione XLSX ou CSV (até 25 MB e 10.000 linhas de dados por aba). A aba Orçamento é selecionada quando existe; outras abas podem ser escolhidas. São obrigatórias as colunas **EQUIPE**, **DATA DA PROGRAMAÇÃO**, **SE_AL** e **OSE**. Acentos, espaços e underscores dos cabeçalhos são normalizados. Datas Excel, DD/MM/AAAA e AAAA-MM-DD são aceitas. Em CSV, identificadores com zeros iniciais são mantidos; no Excel, armazene-os como texto para preservar os zeros. Fórmulas precisam ter resultado salvo pelo Excel; não são executadas pelo sistema.

A prévia informa novos serviços, duplicados, divergências e linhas inválidas. Somente os novos válidos são importados após confirmação. **OSE é a chave de duplicidade**, inclusive entre dias: uma OSE já presente com equipe, data ou SE_AL diferentes é sinalizada para revisão e não sobrescreve o serviço. Reimportar a mesma planilha não duplica o cronograma. Para reprogramar uma OSE existente, edite o cadastro. OSEs diferentes da mesma equipe no mesmo dia são permitidas.

Se houver TIPO DA DEMANDA, seu texto é aproveitado na descrição do serviço. Os demais valores iniciais são: tipo de equipe Não informado, prioridade Média e conferência Pendente. Revise-os após importar. OSE também pode ser editada no formulário manual. Backups anteriores sem OSE continuam aceitos.

O arquivo é lido inteiramente no navegador, em um Web Worker, sem upload ao Vercel. Filtros visuais do Excel (incluindo agrupamentos por mês/ano) são ignorados na cópia em memória: todas as linhas da aba são analisadas, inclusive as ocultas pelo filtro. O arquivo original não é alterado. Linhas apenas formatadas e vazias não contam no limite. A leitura tem limite de dois minutos; para arquivos muito complexos, salve somente a aba desejada como CSV. Após confirmar, somente os registros válidos são enviados em lotes ao Supabase. As duplicidades são reavaliadas no servidor para considerar alterações feitas por outros usuários desde a prévia.

### Visualizar e editar pelo calendário

Os cartões do calendário mostram equipe, SE_AL/serviço, data prevista, OSE e conferência. As cores dos pontos representam a prioridade. Role dentro do dia para acessar todos os serviços; clique no cartão para abrir os detalhes e depois em **Editar serviço**. O status **✓ Ok** aparece apenas quando a coerência está marcada como conferida. Os demais serviços exibem **Pendente**, **Incoerente** ou **Improcedente**. A caixa de validação em cada cartão permite salvar a classificação diretamente. As cores originais claras e verdes do sistema são preservadas. Registros antigos continuam aceitos. A lista abaixo do calendário mantém as ações Visualizar, Editar e Excluir.

### Consulta e filtros

Combine busca por equipe/OSE/SE_AL/serviço com os filtros de equipe, SE_AL, prioridade e validação. A busca ignora diferenças de maiúsculas e acentos. Os filtros se aplicam ao mês selecionado, ao calendário, à lista do dia, aos indicadores e ao CSV. **Limpar filtros** restaura todos os resultados do mês. O seletor **Ir para mês** permite saltar diretamente para outra programação.

A visualização **Lista** mostra os serviços do mês, com ordenação por data, prioridade ou equipe e páginas de 50 registros, mantendo Visualizar e Editar. A barra de progresso conta como conferidos os serviços com Ok, Incoerente ou Improcedente; não indica que todos estão Ok. **Exportar resultados CSV** inclui todos os resultados filtrados do mês, não apenas a página visível; esse relatório não substitui o backup JSON completo. Células com prefixos de fórmula são neutralizadas para abertura segura em planilhas.

### Semana por equipe e execução

Selecione **Semana por equipe** para consultar a matriz de segunda a domingo. As setas avançam ou retrocedem uma semana e o campo de data escolhe a semana desejada. Serviços dos dois meses aparecem quando a semana cruza a virada do mês. Os filtros, indicadores e o CSV passam a considerar essa semana. As equipes cadastradas no mês/período aparecem nas linhas; células sem serviços indicam apenas ausência de programação nos filtros, não disponibilidade confirmada.

A **Situação da execução** pode ser Programado, Em execução, Concluído ou Cancelado. Ela é independente da validação de coerência. Edite-a pelo formulário do serviço; o valor aparece no calendário, na matriz semanal, na lista, nos detalhes e no CSV. Registros antigos, backups antigos e novos serviços importados sem esse campo recebem Programado automaticamente, sem apagar outros dados. Cancelar mantém a OSE e o registro no cronograma; use o filtro Execução para incluí-los ou excluí-los da consulta.

## Mural compartilhado da Home (Supabase)

O mural usa a API REST do Supabase; o cronograma continua local ao navegador.

1. No SQL Editor do Supabase existente, execute [`supabase/mural.sql`](supabase/mural.sql).
2. Em Vercel → Settings → Environment Variables, configure para Production:
   - `SUPABASE_URL`: URL HTTPS do projeto Supabase.
   - `SUPABASE_SERVICE_ROLE_KEY`: chave `service_role` do projeto (somente servidor; nunca colocar no HTML ou enviar no chat).
   - `MURAL_ADMIN_TOKEN`: uma senha longa e aleatória escolhida para editar o mural; diferente da chave Supabase. Compartilhe apenas com os responsáveis por publicar/remover.
3. Faça um novo deploy na Vercel. A leitura do mural é pública para visitantes do site, e a API exige a chave de edição para publicar/remover. RLS impede acesso direto com as chaves públicas do Supabase.
4. No navegador onde os conteúdos antigos foram adicionados, abra **Configurações**, aplique a chave de edição e, em **Sincronização do mural**, clique em **Publicar conteúdos locais do mural**. Essa ação é explícita, preserva as cópias locais e pode ser repetida sem duplicar conteúdos idênticos.
5. Abra o site em outro navegador e clique em **Atualizar mural** para verificar. Sem configuração ou em caso de falha, a tela informa a indisponibilidade; cópias locais não são apresentadas como compartilhadas.

A chave é enviada uma vez para autorizar o navegador por até 30 dias. O cookie é HttpOnly, SameSite Strict e Secure na Vercel; trocar `MURAL_ADMIN_TOKEN` invalida as autorizações anteriores. Use **Encerrar acesso** para remover a autorização deste navegador. Prints são reduzidos para até 1600 px e guardados no banco; são carregados individualmente para evitar respostas grandes na Vercel. Cada publicação admite até 1,8 MB de imagem codificada. O mural mostra até 1000 publicações recentes.

### Print do relatório em destaque na Home (fluxo anterior, substituído pelo dashboard)

O painel **Plano de Manutenção · Card de Metas** substitui o resumo local do cronograma. Em **Substituir print do relatório**, informe a mesma chave de edição do mural, selecione uma imagem e clique em **Publicar novo print**. O print é exibido inteiro e pode ser aberto ampliado; a data de publicação aparece no fuso de São Paulo. Não há extração automática dos números da imagem.

Usa a tabela `home_posts` já existente, sem nova migração SQL. Cada atualização insere uma revisão identificada internamente; a Home exibe somente a mais recente e essas revisões não aparecem no mural comum. Falhas no envio preservam o relatório anterior. Os demais usuários veem a atualização ao abrir/recarregar a Home ou clicar em **Atualizar visualização**.

### Dashboard de indicadores (substitui o print em destaque)

A Home apresenta números e gráficos HTML, filtros por regional, ordenação e exportação CSV. Os valores iniciais foram transcritos do print de referência do Plano de Manutenção 2026 e são identificados como tal até serem publicados. As metas são 95%, 88% e 70%. A eficácia PMRD e o consolidado EQTL GO são informados, sem inferir fórmulas ou médias. Valores iguais ou superiores à meta ficam verdes; os demais, em coral. A classificação “Desafio” não foi inferida, pois seus limiares não foram fornecidos.

Aplique a chave uma vez em **Configurações**. Em **Editar e publicar indicadores**, revise os números, informe a referência e publique. Usa a tabela Supabase existente, sem novo SQL. O quadro estruturado tem revisões próprias e não aparece como uma postagem no mural. Os prints anteriores permanecem armazenados. Futuras imagens não são convertidas automaticamente: atualize os números na tabela editável. Publicações são visíveis em outros navegadores ao abrir a Home ou clicar em **Atualizar dados**.


## Configurações centralizadas

A engrenagem ao lado do criador está disponível na Home, no Ofício AMMA e no Cronograma, inclusive no celular. A chave é conferida pelo servidor antes de ser aplicada a mural, dashboard e cronograma. A autorização continua ao trocar de menu, abrir outra aba ou reabrir o navegador, por até 30 dias. Outro navegador ou dispositivo precisa ser autorizado separadamente. **Encerrar acesso** remove a autorização e o responsável deste navegador, sem alterar os dados publicados. O nome informado é lembrado em localStorage; a chave não.

A sincronização dos conteúdos locais do mural e dos serviços locais está neste painel e pode ser executada a partir de qualquer página. A publicação continua explícita: apenas aplicar a chave não envia dados antigos automaticamente.

Temas disponíveis: **Verde original**, **Azul**, **Escuro** e **Acompanhar o dispositivo**. A escolha é persistida no navegador e também atualiza outras abas abertas do mesmo site. Tema não modifica o formato dos ofícios gerados.

Verificação do fluxo: `.venv/bin/python tests/settings_smoke.py` (servidor em `http://127.0.0.1:5001`).


## Histórico, lixeira, alertas e atualização automática do PTP

**Ativação:** depois da configuração inicial `supabase/ptp.sql`, execute [`supabase/ptp_history.sql`](supabase/ptp_history.sql) no SQL Editor e faça o deploy. Não reexecute o script inicial após esta atualização, pois ele contém as funções antigas. O novo script é transacional e pode ser repetido; não apaga serviços. Inclui histórico imutável para os clientes, exclusão lógica, contador transacional de mudanças e restauração com verificação de versão/duplicidade.

Em **Configurações → Responsável pelas alterações**, salve seu nome. Ele é exigido junto da chave de edição para modificar serviços. É um nome autodeclarado, não uma identidade autenticada. O nome acompanha criação, importação, edição, mudança de validação, exclusão e restauração. Registros existentes recebem uma versão inicial atribuída ao sistema. Não é possível reconstruir autores, versões ou exclusões anteriores à ativação.

O cronograma consulta um contador leve a cada 15 segundos e só recarrega os registros quando há mudanças. Pausa em abas ocultas, diálogos abertos, gravações em andamento e durante a rolagem. Uma falha de atualização em segundo plano preserva os dados visíveis. A edição aberta nunca é substituída automaticamente; ao salvar, o servidor rejeita versões desatualizadas.

**Alertas:** atrasado = data anterior ao dia atual de São Paulo e execução ainda ativa; validação pendente = serviço ativo ainda pendente; possível conflito = mesma equipe normalizada em mais de uma SE_AL no mesmo dia. Serviços concluídos/cancelados não entram nesses alertas. O conflito é apenas indicação para revisão, pois não há horários ou duração dos serviços. Contadores seguem os filtros/período; conflitos consideram também pares escondidos por filtros.

Em **Histórico e lixeira**, consulte as alterações (50 por página) e excluídos (100 por página). Os detalhes de um serviço também oferecem **Histórico deste serviço**. Cada entrada mostra responsável, data/hora de São Paulo e dados da versão. Restaurar cria uma nova versão e preserva as anteriores. A recuperação exige chave e responsável e é recusada se o serviço mudou desde a consulta ou se outra OSE/equipe-data ativa já ocupa a chave. Importar dados antigos não restaura registros excluídos silenciosamente.

Testes adicionais: `tests/ptp_activity_smoke.py` usa servidor na porta 5002 e API simulada para testar atualização automática, preservação de formulário, alertas, histórico e recuperação.

Verificação da autorização persistente: `tests/remember_access_smoke.py`, com servidor na porta 5004 e `MURAL_ADMIN_TOKEN=test-browser-key` apenas no ambiente de teste. Verifica cookie real, reabertura, menus, outras abas e logout.

### Indicadores a partir do Excel do BI

Home → **Importar Excel do BI**: envie o `.xlsx` exportado do painel completo (até 3 MB), confira os 44 valores e publique. A tabela de conferência não permite edição manual. Não exige OCR, IA, chaves adicionais ou novo SQL.

Compatível com o modelo do BI que exporta `HTML_Plano_Manutencao_2` em uma célula, incluindo arquivos que declaram dimensão A1 mas contêm dados em A4. A importação lê somente texto do HTML, sem executá-lo, e exige as 10 regionais e o consolidado EQTL GO. Usa os valores exibidos no painel, sem recalcular consolidados nem usar larguras das barras CSS como indicadores. Arquivos incompletos, painéis duplicados e formatos divergentes são rejeitados, preservando os dados publicados.

A conferência assinada vale 30 minutos. Após publicação, todos os usuários recebem os mesmos dados pelo Supabase. Nome do arquivo, aba e SHA-256 são registrados com os indicadores; o arquivo Excel original não é armazenado. Guarde a exportação do BI para consulta. Indicadores e prints de versões anteriores continuam legíveis. O caminho antigo de OCR permanece compatível com abas antigas, mas não é mais usado pela Home.

Testes: `.venv/bin/python -m pytest tests/test_dashboard_excel.py tests/test_dashboard.py -q`. O teste de navegador `tests/dashboard_excel_smoke.py` usa um servidor local e aceita `TEST_BASE_URL` e `BI_EXCEL_FILE` para verificar uma exportação real.
