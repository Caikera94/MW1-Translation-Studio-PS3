# MW1 Translation Studio PS3

Ferramenta para traduzir para o português (PT-BR) o **Call of Duty 4: Modern Warfare (2007) de PlayStation 3**.
Com ela você extrai os textos dos arquivos `.ff` do jogo, traduz (à mão, com DeepL ou com o Google), revisa,
gera os `.ff` traduzidos e monta um **instalador .EXE** para distribuir a tradução.

Ela lê e grava os FastFiles do PS3 (formato `IWffu100`) por conta própria, sem precisar do OpenAssetTools. Os
textos traduzidos são reescritos dentro do `.ff` original sem mudar nenhum outro recurso do jogo.

## Só quer jogar em português?

A tradução **PT-BR pronta** do CoD4 de PS3 (instalador `.exe`) está no Release
**[Tradução PT-BR v1.1](../../releases/tag/traducao-v1.1)**. Abra o instalador, escolha a pasta `USRDIR` do jogo
(RPCS3: `dev_hdd0\game\BLUS30072\USRDIR`; disco/ISO: `PS3_GAME\USRDIR`) e clique em **Instalar**.

## Download do Studio

Baixe o **`MW1_Translation_Studio_PS3.exe`** na página de
[**Releases**](../../releases/latest). Não precisa instalar nada: coloque o `.exe` numa pasta própria e abra.
Ele cria ao lado dele as pastas de trabalho (`translation\`, `FF_Recompilados\`, `Pacote_Instalador\`, `dist\`).

Você também precisa dos **arquivos `.ff` originais (em inglês) do jogo de PS3**, que ficam na pasta `USRDIR`
(`PS3_GAME\USRDIR` no disco/ISO extraído, ou `dev_hdd0\game\BLUS30072\USRDIR` no RPCS3).

> Este repositório tem **só o código** do Studio. Nenhum arquivo do jogo, texto original ou banco de traduções vem junto:
> o Studio extrai os textos em inglês dos `.ff` do seu próprio jogo, e o banco de traduções começa vazio.

## Como usar (resumo)

1. Abra o Studio e, em **Pasta dos .ff do PS3**, escolha a `USRDIR` do jogo.
2. **Aba 1:** clique em **☑ Todos** e depois em **Extrair Textos dos .FF Marcados**.
3. Traduza os textos (editor, tradução em lote com DeepL/Google, glossário, Localizar & Substituir).
4. Rode o **🛡️ Sanity Check** e clique em **Compilar Todos os .FF Traduzidos**. Para testar, copie os arquivos de
   `FF_Recompilados` para a `USRDIR` do jogo (guarde os originais antes).
5. **Aba 3:** gere o pacote `.DAT` e compile o **instalador .EXE** para distribuir a tradução.

O manual completo, com a função de cada botão, fica no **[LEIA-ME.md](LEIA-ME.md)**.

## Rodar a partir do código

Requer **Python 3** (com Tkinter, que já vem no instalador oficial do Windows).

```bat
python "MW1 TRANSLATION STUDIO PS3.py"
```

Opcionais: `pip install deep-translator pillow` (tradução pelo Google e pré-visualização de imagens).

Para gerar o `.exe`, rode o **`Compilar Studio EXE.bat`**. Ele instala o PyInstaller se faltar e cria o
`.exe` na pasta do projeto. Se houver um `mw.ico` na pasta, ele vira o ícone.

Testes do motor dos FastFiles:

```bat
set PS3_FF_DIR=C:\caminho\para\USRDIR
python -m unittest discover -s tests -v
```

## Estrutura

| Arquivo | Responsável por |
|---|---|
| `MW1 TRANSLATION STUDIO PS3.py` | Ponto de entrada (monta a janela). |
| `ps3_fastfile.py` | Leitura e gravação dos `.ff` do PS3: descompressão, textos (localize) e reinjeção. |
| `studio_build.py` | Extrair, compilar, relatório de espaço e pacote `.DAT` do instalador. |
| `studio_ui.py` | Interface. |
| `studio_strings.py` | Aba 1: lista de `.ff`, tabela de textos, editor e tradução em lote. |
| `studio_csv.py` | Aba 2: legendas dos vídeos (`VIDSUBTITLES_*`). |
| `studio_installer.py`, `installer_template.py` | Aba 3 e o instalador standalone. |
| `studio_translate.py` | Motores DeepL e Google, com proteção dos códigos do jogo. |
| `studio_tools.py` | Glossário, Sanity Check, Localizar/Substituir, desfazer, relatório. |
| `studio_port.py`, `mwr_fastfile.py` | Porte da tradução do *Modern Warfare Remastered*. |
| `studio_meta.py`, `studio_persistence.py`, `studio_common.py` | Metadados, configuração, backups e utilitários. |
| `cod4_dicionario.py` | Glossário militar e regras de tradução. |

## Créditos

Criado por **Caikera** (Discord: `caikera_`).

### Agradecimento especial: CoD-FF-Tools

A leitura e a gravação dos FastFiles do PS3 só foram possíveis graças ao
**[CoD-FF-Tools](https://github.com/primetime43/CoD-FF-Tools)**, de **[primetime43](https://github.com/primetime43)**.
O código-fonte dele foi a nossa referência para entender o formato dos `.ff` do CoD4 de PS3: o cabeçalho
`IWffu100`, a compressão em blocos de 64 KB, a lista de assets e a estrutura das entradas de texto (*localize*).
Foi com esse conhecimento que o Studio passou a extrair os textos dos `.ff` e a compilá-los de volta.

O motor do Studio (`ps3_fastfile.py`) é uma implementação própria em Python, escrita do zero. Nenhum código do
CoD-FF-Tools foi copiado, e ele é distribuído sob a licença dele (GPL-3.0).

Agradecimentos também a quem o primetime43 credita no projeto dele: **BuC-ShoTz**, **aerosoul94**,
**EliteMossy** e **Fixed Username**.

## Licença

Código distribuído sob a **[licença MIT](LICENSE)**: pode ser usado, copiado, modificado e redistribuído
livremente, desde que o aviso de copyright e a licença sejam mantidos.

*Call of Duty* é marca registrada da Activision. Este é um projeto de fãs, sem vínculo com a Activision ou a
Infinity Ward.
