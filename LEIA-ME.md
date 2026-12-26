# MW1 Translation Studio PS3 — Manual de Uso

Programa para traduzir para o português (PT-BR) o **Call of Duty 4: Modern Warfare de PlayStation 3**
(campanha). Com ele você extrai os textos do jogo, traduz (à mão, com DeepL ou com o Google), revisa,
gera os arquivos do jogo já traduzidos e monta um **instalador .EXE** para distribuir a tradução.

O projeto já vem com a tradução feita para a versão de PC do CoD4. Ao extrair os textos do PS3, quase
tudo já aparece traduzido. Só faltam os textos que existem apenas no PS3 (por exemplo, os que falam dos
botões do controle).

> Feito por **Caikera** (Discord: `caikera_`).
>
> Agradecimento especial ao **[CoD-FF-Tools](https://github.com/primetime43/CoD-FF-Tools)**, de **primetime43**.
> O código dele foi a referência para entender o formato dos `.ff` do PS3 e fazer o Studio extrair os textos e
> compilá-los de volta nos arquivos. O motor do Studio (`ps3_fastfile.py`) foi escrito do zero, sem copiar
> código de lá.

---

## Sumário

1. [O que vem na pasta](#1-o-que-vem-na-pasta)
2. [Instalação e primeira execução](#2-instalação-e-primeira-execução)
3. [Passo a passo rápido](#3-passo-a-passo-rápido)
4. [Barra superior](#4-barra-superior)
5. [Motor de tradução automática](#5-motor-de-tradução-automática)
6. [Aba 1: Arquivos .FF e Textos](#6-aba-1-arquivos-ff-e-textos)
7. [Aba 2: Legendas de Vídeos](#7-aba-2-legendas-de-vídeos)
8. [Aba 3: Construtor do Instalador](#8-aba-3-construtor-do-instalador)
9. [Ferramentas](#9-ferramentas)
10. [Atalhos de teclado](#10-atalhos-de-teclado)
11. [Códigos especiais do jogo](#11-códigos-especiais-do-jogo)
12. [Como testar no PS3 / RPCS3](#12-como-testar-no-ps3--rpcs3)
13. [Como o programa funciona por dentro](#13-como-o-programa-funciona-por-dentro)
14. [Onde ficam os dados e backups](#14-onde-ficam-os-dados-e-backups)
15. [Problemas comuns](#15-problemas-comuns)

---

## 1. O que vem na pasta

| Item | O que é |
|---|---|
| `MW1 Translation Studio PS3.exe` | O programa já compilado. **Deixe-o nesta pasta**: ele lê os dados que estão ao lado dele. |
| `MW1 TRANSLATION STUDIO PS3.py` | O mesmo programa em código Python (para rodar sem o .exe ou para modificar). |
| `Compilar Studio EXE.bat` | Recompila o `.exe` depois de alterar qualquer arquivo `.py`. |
| `translation\translated\json\` | **O banco de traduções.** É o coração do projeto. Faça cópias de segurança dele. |
| `translation\exported\` | Os textos em inglês extraídos dos `.ff` (gerados pelo programa). |
| `translation\pc_reference\` | Os textos da versão de PC, usados como referência. Não mexa. |
| `translation\backups\` | Backups automáticos do banco (os 10 mais recentes). |
| `translation\translated\bik\` | Vídeos traduzidos do jogo (`legal.bik`, o aviso legal da abertura). Vão junto no pacote do instalador. |
| `FF_Recompilados\` | Onde ficam os `.ff` (e os vídeos) traduzidos gerados pelo botão **Compilar**. |
| `Pacote_Instalador\` | Onde fica o pacote `cod4_ps3_ptbr_payload.dat` usado pelo instalador. |
| `dist\` | Onde aparece o instalador `.EXE` final, pronto para distribuir. |
| `ps3_fastfile.py` | O "motor" que lê e grava os arquivos `.ff` do PS3. |
| `cod4_dicionario.py` | Glossário militar, nomes de personagens e regras da tradução automática. |
| `installer_template.py` | Modelo do instalador (o programa o preenche ao gerar o `.EXE`). |
| `legendas_MWR_PTBR.txt` | Tradução oficial do *Modern Warfare Remastered* (fonte para o porte). |
| `cod4_ps3_studio_config.json` | Configurações (pastas, chave do DeepL, dados do instalador). |
| `mw.ico` | Ícone do programa e do instalador. |
| `lateral.jpg` | Arte da faixa lateral do instalador. |
| `delete\` | Sobras da faxina do projeto (não usadas pelo programa). Pode ser apagada. |
| `tests\` | Testes automáticos do motor (`python -m unittest discover -s tests`). |

---

## 2. Instalação e primeira execução

**Para usar o `.exe`:** você não precisa instalar nada. Dê dois cliques em `MW1 Translation Studio PS3.exe`.

**Para rodar o `.py`, compilar o `.exe` ou gerar o instalador** você precisa do
**Python 3** instalado (marque "Add Python to PATH" ao instalar). Os pacotes `pyinstaller`, `pillow`
e `deep-translator` são instalados sozinhos pelo `.bat` ou pela Aba 3, se faltarem.

**Você também precisa dos arquivos `.ff` do jogo de PS3**, em inglês e originais:

- **Disco ou ISO extraída:** pasta `PS3_GAME\USRDIR`.
- **RPCS3 / jogo instalado no HDD:** pasta `dev_hdd0\game\<ID do jogo>\USRDIR` (ID americano: `BLUS30072`).
- **Ou uma pasta qualquer só com os `.ff`.** O projeto usa `Arquivos .ff do ps3`, ao lado da pasta do
  Studio, e o programa a encontra sozinho.

> ⚠️ Os `.ff` precisam ser os **originais em inglês**. Se você apontar para arquivos já traduzidos, o
> programa avisa e não extrai, porque o "inglês" extraído seria português.

**Na primeira vez em outro computador:**

1. Abra o Studio.
2. Na barra superior, em **Pasta dos .ff do PS3**, clique em **Procurar...** e escolha a pasta dos `.ff`.
   Ou clique em **🔍 Detectar**.
3. Se for usar o DeepL, cole a sua chave em **DeepL API Key** e clique em **💾 Salvar Key**.
4. Se o projeto estiver numa pasta diferente da de quem usou antes, confira na **Aba 3** os caminhos do
   pacote `.DAT`, da imagem lateral (`lateral.jpg`) e do ícone (`mw.ico`). As configurações guardam
   caminhos completos; os arquivos estão todos dentro da pasta do projeto, basta reapontar.

---

## 3. Passo a passo rápido

1. **Aponte a pasta dos `.ff`** na barra superior.
2. **Aba 1:** clique em **☑ Todos** e depois em **2. 📥 Extrair Textos dos .FF Marcados**.
3. **Dê dois cliques num `.ff`** da lista para abrir os textos dele na tabela.
4. **Traduza ou revise** no editor de baixo. Use **⚡ Traduzir Visíveis** com o filtro **Só não traduzidos**
   para traduzir de uma vez o que falta.
5. **Ctrl+S** salva o banco de traduções. Ele também salva sozinho enquanto você trabalha.
6. Abra o **🛡️ Sanity Check** e corrija os erros críticos.
7. Clique em **5. 🚀 Compilar Todos os .FF Traduzidos** e **teste no RPCS3** (seção 12).
8. **Aba 3:** clique em **🔄 1. Atualizar Pacote .DAT** e depois em
   **🔨 3. Compilar Instalador Único (.EXE)**. O instalador aparece na pasta `dist`.

---

## 4. Barra superior

Fica sempre visível no topo da janela.

| Botão / campo | Função |
|---|---|
| **Pasta dos .ff do PS3** | Pasta com os `.ff` originais do jogo. Pode ser a `USRDIR`, a pasta `PS3_GAME`, a raiz do disco ou uma pasta solta com os `.ff`. |
| **Procurar...** | Escolhe essa pasta. |
| **🔍 Detectar** | Procura a pasta sozinho: `Arquivos .ff do ps3` ao lado do projeto, o jogo extraído (`<jogo>\PS3_GAME\USRDIR`) até duas pastas acima do Studio e as pastas do RPCS3. |
| **Modo compacto** | Desmarcado (padrão, recomendado): grava rápido e deixa as texturas do arquivo intactas, mas usa 64 KB a mais de memória por `.ff`. Marcado: não usa esses 64 KB, mas recomprime o arquivo inteiro (mais lento). Só marque se o jogo der erro de memória. |
| **📏 Espaço** | Simula a gravação de todos os `.ff` sem gravar nada e mostra quantos textos cabem no lugar do inglês, quantos vão para o espaço extra e quantos ficam em inglês por segurança (seção 13). |
| **🔄 Atualizar Lista .FF** | Relê a lista de arquivos da pasta. |
| **📂 Abrir 'FF_Recompilados'** | Abre a pasta com os `.ff` traduzidos. |
| **🛠️ Compilar .FF Selecionado** | Gera o `.ff` traduzido só do arquivo selecionado na lista. |
| **🚀 Compilar Todos os .FF (Teste Local)** | Gera todos os `.ff` traduzidos em `FF_Recompilados`. |
| **📦 Exportar Pacote p/ Instalador (.DAT)** | Gera o pacote de traduções que vai dentro do instalador. |
| **🔨 Ir para Gerador de .EXE (Aba 3)** | Atalho para a Aba 3. |
| **📊 Relatório da Campanha** | Mostra o progresso: textos traduzidos por `.ff`, palavras, porcentagem. Dá para copiar ou salvar em `.txt`. |
| **🔍 Auto-Detectar Tudo** | Faz a detecção automática da pasta dos `.ff`. |

---

## 5. Motor de tradução automática

Faixa logo abaixo da barra superior.

| Botão / campo | Função |
|---|---|
| **Provedor de Tradução** | **DeepL API (PT-BR)** é a melhor qualidade e precisa de chave (a conta gratuita do DeepL dá 500 mil caracteres por mês). **Google Tradutor** é gratuito e não precisa de chave, com qualidade menor. |
| **DeepL API Key** | Sua chave do DeepL. Fica salva só neste computador. |
| **👁 Mostrar** | Mostra ou esconde a chave. |
| **💾 Salvar Key** | Salva a chave e confere se ela funciona. |
| **📊 Ver Cota DeepL** | Mostra quanto da cota do mês já foi usado. |
| **Usar glossário DeepL** | Envia o glossário para o DeepL manter os termos padronizados (nomes, patentes, armas). |
| **📝 Editar Glossário** | Abre o `glossario_deepl.tsv` no Bloco de Notas. Uma linha por termo: `inglês<TAB>português`. |

A tradução automática **protege os códigos do jogo** (`^3`, `[{+attack}]`, `&&1`, `\n`...). Ela também
usa as falas vizinhas como contexto e respeita os nomes do glossário. Mesmo assim, **sempre revise**.

---

## 6. Aba 1: Arquivos .FF e Textos

É onde se faz a maior parte do trabalho. Ela tem três partes: a lista de arquivos (esquerda), a tabela de
textos (direita, em cima) e o editor (direita, embaixo).

### 6.1 Lista de arquivos .FF (esquerda)

Cada linha é um `.ff` do jogo. Colunas:

- **☑**: clique para marcar ou desmarcar o arquivo (usado nas ações em lote).
- **Conteúdo Compilado**: "Textos" ou "⭐ Textos + Legendas" (só o `code_post_gfx`, que também tem as
  legendas dos vídeos).
- **Status**: *Não extraído*, *📂 Extraído* ou *✅ Compilado* (já existe em `FF_Recompilados`).

Dê **dois cliques** num arquivo para abrir os textos dele.

| Botão | Função |
|---|---|
| **☑ Todos** | Marca todos os arquivos. |
| **☐ Limpar** | Desmarca todos. |
| **☑ Marcar Shift** | Marca os arquivos destacados com Shift/Ctrl+clique. |
| **1. 📂 Abrir / Extrair Textos do .FF Selecionado** | Abre os textos do arquivo. Se já foram extraídos, pergunta se quer só abrir (**Não**) ou ler o `.ff` de novo (**Sim**). |
| **2. 📥 Extrair Textos dos .FF Marcados (Em Lote)** | Extrai os textos de todos os arquivos marcados. Na primeira vez, use com **☑ Todos**. Leva cerca de 25 segundos para os 25 arquivos. |
| **3. 💾 Salvar Traduções no Banco JSON** | Salva o banco de traduções (o mesmo que Ctrl+S). |
| **4. 🛠️ Compilar Somente Este .FF** | Gera o `.ff` traduzido do arquivo selecionado em `FF_Recompilados`. |
| **5. 🚀 Compilar Todos os .FF Traduzidos** | Gera todos os `.ff` que têm textos extraídos. Antes, confere erros de códigos que podem travar o jogo. |
| **6. 📦 Exportar Pacote p/ Instalador (.DAT)** | Gera o pacote para o instalador (o mesmo botão da Aba 3). |
| **7. 📥 Portar Tradução Oficial do MW Remastered** | Assistente que traz a tradução oficial do *Modern Warfare Remastered* para os textos equivalentes (seção 9.5). |
| **🛡️ Sanity Check** | Procura erros na tradução antes de compilar (seção 9.1). |
| **💾 Snapshot do Projeto (.ZIP)** | Salva um `.zip` com todo o banco de traduções na pasta `backups` (Ctrl+Shift+B). |
| **📖 Glossário Militar CoD4** | Abre o glossário de termos com busca (seção 9.4). |

### 6.2 Tabela de textos (direita, em cima)

Cada linha é um texto do jogo:

- **ID (REFERENCE)**: a chave interna do texto (ex.: `KILLHOUSE_HINT_ATTACK`). Não muda.
- **Texto Original (LANG_ENGLISH)**: o inglês do jogo.
- **Tradução (Português - BR)**: a sua tradução.

**Cores das linhas** (de onde veio a tradução):

| Cor | Significado |
|---|---|
| 🟢 Verde | Tradução oficial (MW Remastered) |
| 🟠 Laranja | Tradução automática (DeepL/Google), ainda não revisada |
| 🔵 Azul | Editada à mão |
| 🟣 Roxo em negrito | Marcada como **revisada** |
| ⚪ Cinza | Sem tradução (o jogo mostra o inglês) |

**Filtros e controles:**

| Controle | Função |
|---|---|
| **Arquivo (.str)** | Filtra pelo arquivo de texto (cada `.ff` tem um). |
| **Buscar** | Filtra por texto em inglês, em português ou pela chave. |
| **Só não traduzidos** | Mostra só o que falta traduzir. |
| **⚠️ Erros de Tags** | Mostra só as linhas traduzidas com problema (o motivo aparece em vermelho acima do editor): **ícone de botão do PS3 faltando ou trocado** (o "quadradinho" do inglês, ex.: `△ Leave Party` traduzido como `▢ Sair do Grupo`), ícone a mais, `&&N`/`%s` faltando ou sobrando, `[{comando}]` faltando ou a mais, `[{ }]` aberto, cor `^N` faltando ou malformada, **nome de tecla/mouse do PC** (`Left Mouse`, `F1`, `ESC`, "Clique"...), `\n` que o inglês tem e a tradução não, `\` ou `"` soltos e caracteres que o jogo mostra como `?`. |
| **Filtro de origem** | *Todas as origens*, *Oficial MWR*, *Automática*, *Manual*, *Revisada*, *Não revisada*, *Origem desconhecida*. |
| **⚡ Traduzir Selecionadas (N)** | Traduz automaticamente as linhas selecionadas (Shift/Ctrl+clique; Ctrl+A seleciona todas). |
| **⚡ Traduzir Visíveis** | Traduz todas as linhas que aparecem na tabela com os filtros atuais. Ex.: filtro **Só não traduzidos** + este botão = traduz tudo o que falta. |
| **⏹ Parar** | Interrompe a tradução em lote. O que já foi traduzido fica salvo. |

No topo da tabela aparecem o `.ff` aberto e o progresso (traduzidas / total e %).

> Traduções oficiais, manuais e revisadas são **protegidas**: a tradução em lote pergunta antes de
> sobrescrevê-las.

### 6.3 Editor (direita, embaixo)

Selecione uma linha da tabela para editá-la. Aparecem o **Original (Inglês)** e a caixa **Tradução (PT-BR)**.
O texto é salvo na memória enquanto você digita.

Avisos que aparecem acima da caixa:
- **Origem** da tradução (MWR, DeepL, manual...).
- **⚠️ em vermelho**: códigos do jogo faltando ou sobrando em relação ao inglês.
- **💡 em azul**: um termo do glossário foi encontrado no inglês, com a tradução recomendada.

| Botão | Função |
|---|---|
| **🔠 MAIÚSCULAS** | Converte a tradução para maiúsculas, sem estragar os códigos (`^3`, `[{...}]`). Funciona em várias linhas selecionadas. |
| **🔤 Primeira Maiúscula** | Põe a primeira letra de cada palavra em maiúscula, exceto artigos e preposições no meio ("Ponto de Encontro"). Para títulos de missão e menus. |
| **📊 Total: chars / linhas / maior linha** | Contador. A "maior linha" alerta quando uma linha passa de 75 caracteres (pode estourar a tela). |
| **➕ Inserir Termo** | Insere no texto a tradução do termo de glossário detectado. |
| **↩️ Desfazer Ação em Lote** | Desfaz a última ação em massa: tradução em lote, substituir todos, maiúsculas em várias linhas (Ctrl+Shift+Z). |
| **🔍 Localizar & Substituir** | Abre a busca e substituição (Ctrl+H; seção 9.2). |
| **Copiar Inglês** | Copia o texto em inglês para a caixa de tradução (útil para nomes e números). |
| **⚡ Auto-Traduzir Linha Atual** | Traduz só esta linha (Ctrl+T). |
| **⚡ Auto-Traduzir Selecionadas** | Traduz as linhas selecionadas na tabela. |
| **✔ Marcar Revisada / ✖ Desmarcar** | Marca as linhas selecionadas como revisadas (ficam roxas) ou tira a marca. |
| **✅ Salvar Linha e Avançar** | Confirma e pula para a próxima linha (Ctrl+Enter). |
| **💾 Salvar Agora no JSON** | Grava o banco no disco agora. |

> Para **apagar uma tradução** e voltar ao inglês, deixe a caixa vazia e avance.

---

## 7. Aba 2: Legendas de Vídeos

São as legendas dos vídeos de carregamento das missões (ex.: o briefing antes de cada fase). No PS3
elas são textos com chaves `VIDSUBTITLES_*` dentro do `code_post_gfx.ff`. Esta aba mostra esses textos
na ordem e no tempo em que aparecem em cada vídeo.

> Uma legenda traduzida aqui é o mesmo texto que aparece na Aba 1 (chave `VIDSUBTITLES_...`), e vice-versa.

| Botão / controle | Função |
|---|---|
| **1. 🔄 Ler Legendas do code_post_gfx.ff do PS3** | Lê a tabela de legendas do jogo (normalmente já foi lida na extração em lote). |
| **📂 Importar subtitles.csv do Disco...** | Carrega uma tabela `subtitles.csv` de um arquivo (raramente necessário). |
| **🔗 Sincronizar Tudo com Banco JSON** | Garante que as legendas e os textos `VIDSUBTITLES_` da Aba 1 estão iguais. |
| **⚡ Auto-Traduzir Selecionadas / Faltantes** | Traduz automaticamente as legendas selecionadas ou, sem seleção, as que faltam. |
| **🛠️ Salvar Legendas e Compilar code_post_gfx.ff Agora** | Salva e já gera o `code_post_gfx.ff` traduzido. |
| **💾 Salvar Tabela CSV** | Salva as legendas. |
| **Filtrar por Vídeo (Map)** | Mostra só as legendas de um vídeo. |
| **Buscar Texto / ID** | Busca nas legendas. |
| **Apenas não traduzidas / ⚠️ Erros de Tags** | Filtros como os da Aba 1. |

O editor embaixo funciona igual ao da Aba 1 (MAIÚSCULAS, Primeira Maiúscula, Copiar Inglês,
Auto-Traduzir, Ctrl+Enter para salvar e avançar).

Nas legendas, o começo `^2Nome: ^7` é o nome de quem fala (em verde) seguido da fala (em branco).
Mantenha esse formato.

---

## 8. Aba 3: Construtor do Instalador

Gera o **instalador `.EXE`** que você distribui para os jogadores. Ele **não contém nenhum arquivo do
jogo**, só as traduções (cerca de 400 KB de dados). Quando o jogador roda o instalador, ele aplica a
tradução nos `.ff` do próprio jogo do jogador.

### 8.1 Identidade visual (esquerda)

| Campo | Função |
|---|---|
| **Nome do .EXE Final** | Nome do arquivo do instalador (ex.: `Instalador_Traducao_CoD4_PS3_PTBR`). |
| **Título da Janela** | Título que aparece na janela do instalador. |
| **Cabeçalho Boas-Vindas** | Frase de boas-vindas da primeira tela. |
| **Versão / Autor** | Versão da tradução e nome do autor (aparecem nos créditos). |
| **Discord (Texto / Link)** | Texto e link clicável de contato. |
| **Pacote (.DAT)** | O pacote de traduções (`Pacote_Instalador\cod4_ps3_ptbr_payload.dat`). |
| **Imagem Lateral (JPG/PNG)** | Arte da faixa lateral do instalador (tamanho de exibição 168×325). |
| **Ícone do .EXE (.ICO)** | Ícone do instalador. |
| **Preview Lateral** | Mostra como a imagem lateral vai ficar. |

### 8.2 Ações (meio)

| Botão | Função |
|---|---|
| **🔄 1. Atualizar Pacote .DAT Agora** | Gera o pacote com as traduções atuais de cada `.ff`. Ao gerar, ele já **testa a aplicação em cada arquivo**: um arquivo com problema é avisado e fica de fora. **Rode sempre antes de gerar o `.EXE`.** |
| **👁️ 2. Testar Instalador na Tela** | Abre o instalador para você ver como ficou, sem compilar o `.EXE`. |
| **🔨 3. Compilar Instalador Único (.EXE)** | Gera o `.EXE` final na pasta `dist` (cerca de 1 minuto). |
| **📂 Abrir Pasta 'dist'** | Abre a pasta com o instalador pronto. |
| **📂 Abrir 'Pacote_Instalador'** | Abre a pasta do pacote `.DAT`. |

O **console** à direita mostra o andamento da compilação.

### 8.3 Como o jogador usa o instalador

1. Abre o `.EXE` e clica em **Próximo**.
2. Escolhe a pasta **USRDIR** do jogo: `PS3_GAME\USRDIR` do disco/ISO extraída, ou
   `dev_hdd0\game\BLUS30072\USRDIR` no RPCS3. Se escolher a pasta acima (`PS3_GAME` ou a raiz do disco),
   o instalador encontra a USRDIR sozinho.
3. O diagnóstico mostra quantos `.ff` achou e se a versão do jogo é a esperada.
4. Escolhe **Instalar / Atualizar Tradução** ou **Restaurar Idioma Inglês Original**.
5. Deixa marcado **Guardar cópia dos .FF originais** (recomendado). Os originais vão para a subpasta
   `_backup_original_cod4_ps3_ptbr`, dentro da USRDIR.
6. Clica em **Instalar** e aguarda.

Detalhes:
- **Restaurar** com a cópia devolve os arquivos **exatamente** como eram. Sem a cópia, o instalador
  regrava os textos em inglês.
- **Reinstalar ou atualizar** sempre parte do original guardado, então as alterações não se acumulam.
- **Vídeo do aviso legal (`legal.bik`):** o instalador troca pelo traduzido e sempre guarda o original, mesmo com a
  cópia dos `.ff` desmarcada. **Restaurar** devolve o original.
- **PS3 de verdade:** o jogador instala numa pasta no PC e depois copia os `.ff` e o `legal.bik` para a USRDIR do
  console (FTP ou HDD externo).
- O instalador avisa se o RPCS3 estiver aberto.

---

## 9. Ferramentas

### 9.1 🛡️ Sanity Check

Verifica a tradução inteira antes de compilar e mostra os problemas em lista:

- **🚨 Crítico** (pode travar o jogo ou quebrar o texto): parâmetro `&&1` / `%s` / `%d` faltando ou
  sobrando, `[{` sem fechar, ícone de botão que o CoD4 não tem (vindo do MWR).
- **⚠️ Aviso**: caractere que o jogo mostra como `?`, linha longa demais para a tela.

**Dois cliques** numa linha abrem o texto direto no editor. Também tem **🔄 Executar Nova Varredura** e
**🔤 Copiar Linha de Teste de Acentos** (uma frase com todos os acentos para conferir no jogo).

### 9.2 🔍 Localizar & Substituir (Ctrl+H)

Busca e troca termos na tradução. **Escopo:** arquivo atual, todos os textos do `.ff` atual, todos os
`.ff`, só as legendas de vídeo, ou tudo. Opções: diferenciar maiúsculas e minúsculas, apenas palavras
inteiras. Botões: **Localizar Próximo**, **Substituir Atual**, **Substituir Todos**. *Substituir Todos*
pode ser desfeito com **↩️ Desfazer Ação em Lote**.

### 9.3 📊 Relatório da Campanha

Mostra o progresso por `.ff` e o total (linhas, palavras, porcentagem), além das legendas de vídeo.
Botões **📋 Copiar** e **💾 Salvar (.txt)**.

### 9.4 📖 Glossário Militar CoD4

Lista de termos (patentes, armas, unidades, nomes) com a tradução recomendada e a categoria. Tem busca,
**📋 Copiar Tradução** e **➕ Inserir no Campo de Texto**. Os termos ficam no `cod4_dicionario.py`. Se
você editar esse arquivo e usar o `.exe`, rode o `Compilar Studio EXE.bat` de novo.

### 9.5 📥 Portar Tradução Oficial do MW Remastered

Traz a tradução oficial em português do *Modern Warfare Remastered* (2016) para os textos do CoD4.

1. **Fonte em português:** a pasta com os `.ff` de idioma do MWR (`por_*.ff`) ou um arquivo de texto
   StringEd (o projeto já tem o `legendas_MWR_PTBR.txt`).
2. **(Opcional) Inglês do MWR:** deixa a comparação mais precisa.
3. **Opções:** esconder o que já foi importado, usar chaves com outro número no fim, sugerir textos
   parecidos etc.
4. **🔍 Analisar e Revisar...** abre a revisão no formato **Antes ➔ Depois**. Marque o que quer aplicar e
   clique em **✅ Aplicar**. **🙈 Não Mostrar Mais** esconde sugestões que você recusou.
   **📊 Cobertura por .FF** mostra quanto cada arquivo ganhou.

### 9.6 Backups e Snapshot

- O banco é salvo sozinho alguns segundos depois de cada edição. Os **10 backups mais recentes** de cada
  banco ficam em `translation\backups`.
- **💾 Snapshot do Projeto (.ZIP)** (Ctrl+Shift+B) cria um `.zip` com tudo em `backups\` na pasta do
  projeto. Faça um antes de mudanças grandes.
- Se o banco for corrompido, o programa guarda uma cópia `.corrompido_<data>.json` e carrega o backup
  mais recente sozinho.

---

## 10. Atalhos de teclado

| Atalho | Ação |
|---|---|
| **Ctrl+S** | Salvar o banco de traduções |
| **Ctrl+Enter** | Salvar a linha e ir para a próxima |
| **Alt+↓ / Alt+↑** | Próxima / linha anterior (sem sair da caixa de texto) |
| **Ctrl+T** | Auto-traduzir a linha atual |
| **Ctrl+H** | Localizar & Substituir |
| **Ctrl+A** (na tabela) | Selecionar todas as linhas visíveis |
| **Ctrl+Shift+Z** | Desfazer a última ação em lote |
| **Ctrl+Shift+B** | Snapshot (.ZIP) do projeto |
| **Shift/Ctrl+clique** | Selecionar várias linhas |

---

## 11. Códigos especiais do jogo

A tradução **precisa manter** estes códigos iguais aos do inglês. O Studio avisa em vermelho quando
algum falta.

| Código | Significado | Exemplo |
|---|---|---|
| `^0` a `^9` | Cor do texto (`^3` amarelo, `^7` branco, `^2` verde...) | `Puxe ^3[{+attack}]^7 para atirar.` |
| `[{+attack}]`, `[{+speed_throw}]`... | Botão do controle (o jogo troca pelo ícone) | `Aperte ^3[{+activate}]^7 para pegar.` |
| `&&1`, `&&2` | Valor inserido pelo jogo (número, nome...) | `Aliados: &&1` |
| `%s`, `%d` | Idem (formato antigo) | |
| `\n` | Quebra de linha | `Linha 1\nLinha 2` |
| `^2Nome: ^7` | Nome de quem fala nas legendas | `^2Price: ^7Vamos.` |

> Não use **travessão** (—) nem aspas curvas (“ ”). A fonte do jogo não tem esses caracteres, e o Studio
> já os troca por hífen e aspas retas ao compilar. Acentos comuns do português funcionam.

---

### Trocar o vídeo do aviso legal

O `legal.bik` precisa ser **Bink 1** (`BIKi`), 1280x720, 29,97 quadros por segundo. No RAD Video Tools, a linha é:

`radvideo64.exe Binkc entrada.avi legal.bik /Bink1Old /DataRate900000 /KeyFrameEvery15 /Overwrite /AutoClose`

Coloque o arquivo em `translation\translated\bik\` e exporte o pacote de novo.

---

## 12. Como testar no PS3 / RPCS3

1. Compile com **5. 🚀 Compilar Todos os .FF Traduzidos**.
2. **Faça uma cópia dos `.ff` e do `legal.bik` originais do jogo.**
3. Copie os arquivos de `FF_Recompilados` por cima dos originais na **USRDIR** do jogo
   (RPCS3: `dev_hdd0\game\BLUS30072\USRDIR`, ou `PS3_GAME\USRDIR` da ISO extraída).
4. Abra o jogo e confira menus, dicas, legendas e os vídeos de carregamento.
5. Para voltar ao inglês, devolva os originais.

Se o jogo travar ao carregar um mapa, compile de novo com **Modo compacto** marcado e teste outra vez.

---

## 13. Como o programa funciona por dentro

Esta seção é para quem quer entender ou modificar o programa.

**Os arquivos `.ff` do PS3** são pacotes comprimidos (cabeçalho `IWffu100`, blocos zlib de 64 KB). Dentro
de cada um existe uma "zone" com todos os recursos de uma fase: modelos, texturas, sons, scripts e os
**textos** (chamados de *localize*: uma chave e um texto).

**Extração:** o Studio descomprime o `.ff`, encontra os grupos de textos e salva os textos em inglês em
`translation\exported\str\<arquivo>\<arquivo>.str`. É o mesmo formato da versão de PC, por isso o editor
e as ferramentas são os mesmos.

**Compilação:** a zone tem muitos ponteiros internos. Se um texto maior simplesmente empurrasse o resto
do arquivo, o jogo travaria. Por isso o Studio:

1. Mantém cada grupo de textos ocupando **exatamente os mesmos bytes** de antes. Nenhum outro recurso
   muda de lugar.
2. Coloca **no lugar do inglês** as traduções que cabem no espaço dele.
3. Manda as traduções **maiores** para um **espaço extra** no último recurso da zone. O texto passa a
   apontar para lá, então não há limite de tamanho.
4. Preenche a sobra de bytes de um grupo com `^7`, que não aparece na tela.
5. Deixa **em inglês** os textos que outros recursos do jogo também usam (são poucos; o
   **📏 Espaço** mostra quais).
6. Reabre o arquivo gerado e **confere chave por chave** antes de gravar.

As texturas, que são quase todo o tamanho do arquivo, ficam idênticas às originais. Por isso o `.ff`
traduzido sai praticamente do mesmo tamanho e a compilação é rápida.

**Módulos do código** (para quem for modificar):

| Arquivo | Responsável por |
|---|---|
| `MW1 TRANSLATION STUDIO PS3.py` | Ponto de entrada; monta a janela. |
| `ps3_fastfile.py` | Leitura e gravação dos `.ff` do PS3 (motor). |
| `studio_build.py` | Extrair, compilar, relatório de espaço, pacote `.DAT`. |
| `studio_ui.py` | Montagem da interface. |
| `studio_strings.py` | Aba 1: lista, tabela, editor, tradução em lote. |
| `studio_csv.py` | Aba 2: legendas de vídeo. |
| `studio_installer.py` + `installer_template.py` | Aba 3 e o instalador. |
| `studio_translate.py` | DeepL e Google, proteção dos códigos do jogo. |
| `studio_tools.py` | Glossário, Sanity Check, Localizar/Substituir, desfazer, relatório. |
| `studio_port.py` + `mwr_fastfile.py` | Porte da tradução do MW Remastered. |
| `studio_meta.py` | Origem das traduções e marca de revisada. |
| `studio_persistence.py` | Configurações, salvamento e backups. |
| `cod4_dicionario.py` | Glossário e regras de tradução. |

Depois de alterar qualquer `.py`, rode o **`Compilar Studio EXE.bat`** para atualizar o `.exe`.

---

## 14. Onde ficam os dados e backups

| O quê | Onde |
|---|---|
| Traduções (o principal) | `translation\translated\json\all_strings_ptbr.json` |
| Origem / revisão de cada linha | `translation\translated\json\all_strings_meta.json` |
| Legendas de vídeo | `translation\translated\json\video_subtitles_ptbr.json` |
| Backups automáticos | `translation\backups\` |
| Snapshots (.zip) | `backups\` |
| Configurações e chave do DeepL | `cod4_ps3_studio_config.json` |
| Log de erros do programa | `studio_crash_report.log` |

> **Ao passar o projeto para outra pessoa,** apague a chave do DeepL do `cod4_ps3_studio_config.json`
> (ou deixe o campo em branco no programa). A chave é pessoal.

---

## 15. Problemas comuns

| Problema | Solução |
|---|---|
| A lista de `.ff` está vazia | Confira a **Pasta dos .ff do PS3** e clique em **🔄 Atualizar Lista .FF**. A pasta precisa ter o `code_post_gfx.ff`. |
| "Não é seguro extrair: a tradução está instalada" | A pasta tem `.ff` já traduzidos. Aponte para os originais em inglês. |
| A tradução automática não funciona | DeepL: confira a chave e a cota (**📊 Ver Cota DeepL**). Ou troque para o Google. |
| O texto aparece em inglês no jogo | A linha não tem tradução, ou é um dos poucos textos mantidos em inglês por segurança (veja **📏 Espaço**). Confira também se compilou e copiou o `.ff` certo. |
| Aparece `?` no lugar de uma letra | O caractere não existe na fonte do jogo. Veja o **Sanity Check**. |
| O jogo trava ao carregar uma fase | Compile de novo com **Modo compacto** marcado. Se continuar, rode o **Sanity Check** (parâmetros `&&1` / `%s` errados) e teste o `.ff` daquela fase sozinho. |
| O `.bat` diz que o `.exe` está aberto | Feche o Studio e rode o `.bat` de novo. |
| O instalador não acha os arquivos | Escolha a pasta **USRDIR** (a que tem os `.ff` soltos). |
| Algo deu erro e fechou | Veja o `studio_crash_report.log` (programa) ou o `install_crash.log` (instalador, ao lado dele). |
