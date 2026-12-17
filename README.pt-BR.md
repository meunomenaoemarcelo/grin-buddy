# GRIN

```
  (o)_(o)
 (  \_/  )     o sapinho que ajuda
 /|     |\     quem edita vídeo e as suas IAs
(_/'---'\_)
```

[English](README.md) · [Site](https://meunomenaoemarcelo.github.io/grin-buddy/pt.html) · [Ver o vídeo (1 min)](https://meunomenaoemarcelo.github.io/grin-buddy/media/grin-pt.mp4)

O GRIN é um sapinho que fica no canto da tela. Ele faz quatro coisas:

- **Vigia os seus exports.** Mostra o andamento e avisa quando o vídeo acaba ou dá erro.
- **Lembra dos seus projetos.** Solte a pasta do projeto no sapo e ela vira um *cartucho*. Quando você ejeta, ele pergunta onde você parou. Na próxima vez, ele te conta.
- **Transforma a sua fala em marcador.** Assista ao corte, diga "esse plano tá longo" e exporte as notas com os tempos em EDL, XML ou CSV.
- **Dá à sua IA um lugar para falar com você.** Claude Code, Codex ou outro agente pode mostrar o que está fazendo, perguntar antes de continuar e ler as suas notas.

Ele roda no seu computador. Não tem conta, telemetria nem chave de API.

![O GRIN com dois trabalhos, um projeto, a aba de revisão e uma pergunta de um agente](docs/media/window.png)

![Falar "esse plano está longo" enquanto assiste o corte põe um marcador na timeline](docs/media/grin-markers.gif)

## Instalar

**Windows, sem Python.** Baixe o `GRIN-windows.zip` da [última versão](https://github.com/meunomenaoemarcelo/grin-buddy/releases/latest), descompacte onde quiser e abra o `grin.exe`. As notas de voz já vêm junto. Para agentes e linha de comando, use o caminho completo do `grin.exe` onde esta página diz `grin`.

**Com Python.** Você precisa do [Python 3.10 ou mais novo](https://www.python.org/downloads/). No terminal:

```
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.1.2.zip"
grin
```

O `[voice]` instala o reconhecimento de fala, [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Tire se você só quer digitar as notas. O modelo de voz é baixado no primeiro uso e depois funciona sem internet.

Se o terminal não achar o `grin`, use `python -m grin`.

O [ffmpeg](https://ffmpeg.org/download.html) é opcional. Com ele, o GRIN sabe o FPS do vídeo e guarda uma imagem de cada nota.

## O que funciona hoje

Esta é a versão 0.1. Prefiro dizer o que falta a deixar você descobrir.

| | Situação |
|---|---|
| Windows 11 | Feito e testado aqui |
| macOS e Linux | Escrito para funcionar lá, mas ninguém testou ainda. Sem atalho, arrastar ou notificação |
| ffmpeg, Blender e scripts, com `grin run` | Andamento em % |
| Render no Resolve Free 21.1.1 | A pasta vigiada indicou andamento e conclusão de um MP4. O GRIN Watch Renders não conseguiu gravar a porcentagem |
| Exportação no Premiere Pro 2022 | A pasta vigiada indicou andamento e conclusão de um AVI, sem porcentagem. Media Encoder ainda não testado |
| Marcadores no Resolve Free 21.1.1 | O EDL importou os dois textos nos quadros 60 e 246 a 24 fps. O GRIN Import Markers não conseguiu ler a revisão |
| Marcadores no Premiere Pro 2022 | O XML criou uma sequência com os dois textos nos quadros 60 e 246 a 24 fps |

Se você testar algo da tabela que diz "ainda não", [abra uma issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) e conte como foi.

## Adaptadores opcionais no branch `adaptativo`

Na pasta deste branch, use `python -m grin`. O pacote da versão 0.1.2 publicada não contém este MVP.

| Ensaio no Windows | Resultado |
|---|---|
| Audacity 3.7.9 | Importação e reexportação de dois pontos em 1,250 s e 3,750 s com acentos |
| HandBrakeCLI 1.11.2 | Vídeo de 8 s, duas passagens, erro de entrada e cancelamento por Ctrl+C |
| Blender 5.2.3 LTS | Eventos em segundo plano para quadro, animação (1, 3 e 5) e Ctrl+C. Nenhum evento após desativar |

No sapo, abra `/apps`. Procure aplicativos ou escolha à mão, marque as funções desejadas e clique em **Ativar selecionados**. Use **Desativar** na mesma tela para interromper os avisos. Os trabalhos em andamento continuam no programa. A busca consulta nomes locais, pastas convencionais e PATH. `python -m grin apps` só lista pistas, sem guardar o inventário nem executar programas.

- **Audacity** — Salve uma revisão nova. Em *File > Import > Labels*, abra `labels-audacity.txt` com o áudio alinhado ao início do vídeo. Não precisa de mod-script-pipe.
- **HandBrakeCLI** — Instale a CLI separadamente e informe o caminho completo se estiver fora do PATH. Confira entrada, opções e saída nova antes de executar. O GRIN pede JSON e estima o percentual dando o mesmo peso a cada passagem. A fila gráfica não é monitorada.
- **Blender** — O script opcional `grin/blender_bridge.py` lê eventos de render e grava o progresso local sem nomes de cenas. Carregue-o com `-P` só na sessão desejada. Para remover, reinicie sem `-P`. Use uma saída nova e evite combinar a ponte com `grin run` para o mesmo render.

Exemplos em PowerShell, com os executáveis no PATH e arquivos de entrada próprios.

```powershell
python -m grin run -- HandBrakeCLI -i input.mp4 -o new.mp4 -e x264 -b 700 --multi-pass
$bridge = python -m grin apps --blender
blender -b scene.blend -P "$bridge" -o "//new-render/frame_####" -f 1
```

## Usar

**O sapo.** `Win+Shift+G` chama o GRIN. Digite `/` para ver os comandos. Arraste para onde quiser. Para trocar o atalho, use `grin set hotkey ctrl+alt+g` e abra o GRIN de novo.

**Exports.** Na primeira vez, o GRIN pergunta em que pasta eles caem. Para ver a porcentagem, rode o comando por ele:

```
grin run -- ffmpeg -i corte.mov -c:v libx264 corte.mp4
grin run --name "Render do título" -- blender -b titulo.blend -s 1 -e 240 -a
```

**DaVinci Resolve.** Use `/watch` antes de exportar. No Resolve Free 21.1.1, os scripts instalados por `/resolve` não têm acesso a arquivos via Lua. Para os marcadores, use o EDL.

**Modo Visão.** Digite `/review` e escolha um mp4. Fale enquanto assiste. Pode pausar, voltar e mudar a velocidade: cada nota fica no tempo certo. Confira o texto e salve. Você recebe:

| Arquivo | Para |
|---|---|
| `markers-premiere.xml` | Inclui o caminho local do vídeo. Confira antes de compartilhar. Premiere: *Arquivo > Importar* |
| `markers-resolve.edl` | No Media Pool, clique com o botão direito na timeline e escolha *Timelines > Import > Timeline Markers from EDL* |
| `markers.csv` | Planilhas e outros editores |
| `notes.md`, `review.json`, `frames/` | Você e a sua IA |

O tempo conta do primeiro quadro do vídeo. Por isso, exporte a timeline inteira.

## Para as IAs

O GRIN é um servidor [MCP](https://modelcontextprotocol.io):

```
claude mcp add grin -- grin mcp
codex mcp add grin -- grin mcp
```

| Ferramenta | O que faz |
|---|---|
| `grin_state` | Trabalhos rodando, projeto, onde você parou, decisões |
| `grin_notes` | A última revisão, com tempos e imagens |
| `grin_progress` | Mostra uma tarefa na tela |
| `grin_ask`, `grin_answer` | Faz uma pergunta com botões |

Experimente: *"Leia as minhas notas do GRIN e faça uma lista de cortes."* Agentes sem MCP usam a linha de comando. Veja o [AGENTS.md](AGENTS.md).

## O que o GRIN não faz

- Não apaga, move nem renomeia os seus arquivos.
- Não muda os seus projetos. Os marcadores vão para arquivos novos, ou para o Resolve quando você roda o script.
- Não envia nada para lugar nenhum. Só o modelo de voz é baixado, uma vez. Um agente que você conectar consegue ler as suas notas e pode enviá-las para a empresa dele.
- Nada pisca.

Os arquivos do GRIN ficam em `%LOCALAPPDATA%\GRIN` (Windows), `~/Library/Application Support/GRIN` (macOS) ou `~/.local/share/grin` (Linux). Apague a pasta e ele esquece tudo.

## Ajudar

As [issues](https://github.com/meunomenaoemarcelo/grin-buddy/issues) têm boas primeiras contribuições. O [CONTRIBUTING.md](CONTRIBUTING.md) explica como rodar os testes. Pode escrever em português.

Feito por [meunomenaoemarcelo](https://github.com/meunomenaoemarcelo) com Claude e Codex. [Licença MIT](LICENSE). Sem vínculo com Adobe, Blackmagic Design, Anthropic ou OpenAI.
