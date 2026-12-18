# DaVinci Resolve • Lua

## Português

### Painel experimental

Em **Mais ações → Painéis de edição → DaVinci Resolve**, confirme a instalação apenas se quiser copiar um script para o Resolve. O script inclui uma cópia das notas disponíveis na hora da instalação. Depois de reiniciar o editor, procure **Workspace → Scripts → GRIN Review**. A disponibilidade da janela depende da edição do Resolve e ainda precisa de teste no editor.

Para trocar de revisão, escolha **Copiar últimas notas para o Resolve** no mesmo menu do GRIN. Isso substitui o conteúdo da área de transferência pelo nome do vídeo, data e notas codificados como texto. Cole no painel, selecione **Prévia na timeline ativa**, confira o corte e confirme apenas se quiser adicionar os marcadores. A cópia inicial permanece no script instalado. Para desinstalar, remova o arquivo `GRIN Review.lua` no caminho informado ao instalar.

### Alternativa pelo Console

O arquivo `GRIN_….lua` contém as notas da revisão. Use apenas o arquivo que você acabou de gerar no GRIN. Ele é código executável e inclui os textos completos, mesmo que eles apareçam como números. Trate o arquivo e a saída do Console como material privado.

1. Abra uma cópia da timeline que gerou o vídeo da revisão. O primeiro quadro do vídeo deve coincidir com o primeiro quadro da timeline.
2. Abra o arquivo em um editor de texto. Copie a única linha inteira. No Resolve, abra **Workspace → Console**, selecione **Lua**, cole e pressione Enter.
3. Confira o projeto, a timeline, o timecode inicial, a taxa de quadros e as notas. A prévia não cria marcadores. Se for o corte errado, pare aqui.
4. Para levar o cursor até uma nota, use o comando terminado em `.seek(1)` que o Console mostrar. Troque o número pelo índice da lista. A navegação move o cursor de reprodução.
5. Para adicionar os marcadores amarelos, execute o comando terminado em `.apply()` mostrado na prévia. Use o identificador exato da sua revisão. Confira o resultado e os erros antes de salvar o projeto.

O script lê a taxa da timeline atual e arredonda os segundos para o quadro mais próximo. Agrupa notas que caem no mesmo quadro com ` / `. Não substitui nem desloca marcadores existentes. Ignora notas fora da timeline. Caso o projeto, a timeline, os tempos de início ou duração, a taxa ou os quadros disponíveis mudem, refaça a prévia. Uma mudança de montagem sem mudança na duração pode passar despercebida.

**Experimental.** Testado com o interpretador Lua 5.1 do Resolve e uma timeline simulada, sem abrir um projeto real. Não requer leitura de arquivos pelo Lua. A navegação entende timecodes sem drop-frame e drop-frame com ponto e vírgula a 29,97 ou 59,94 fps. Se o Console truncar uma revisão longa, perder o comando de confirmação ou bloquear scripts, use `markers-resolve.edl` pelo menu de importação de marcadores da timeline.

## English

### Experimental panel

Choose **More actions → Editor panels → DaVinci Resolve** and confirm to install a user script. It includes a snapshot of any available notes at installation time. Restart the editor and look for **Workspace → Scripts → GRIN Review**. Window support depends on the Resolve edition and still needs testing in the editor.

To change reviews, click **Copy latest notes for Resolve** in the same GRIN menu. This replaces clipboard contents with the video name, date and notes encoded as text. Paste into the panel, click **Preview on active timeline**, check the cut and confirm only if you want to add markers. The initial snapshot remains in the installed script. To uninstall, remove `GRIN Review.lua` at the path shown during installation.

### Console alternative

The generated `GRIN_….lua` file contains executable code and your complete review notes, even though the text appears as numbers. Only run the file you generated yourself. Keep the script and Console output private.

1. Open a copy of the timeline that produced the reviewed cut. The video must start on its first frame.
2. Open the script in a text editor and copy the entire line. In **Workspace → Console**, select **Lua**, paste and press Enter.
3. Verify the project, timeline, starting timecode, frame rate and notes. Preview creates no markers. Stop here if the cut is wrong.
4. To move the playhead to a note, run the displayed command ending in `.seek(1)` with the desired list index.
5. To add yellow markers, run the displayed command ending in `.apply()`. Use the exact identifier printed for that review. Check the result and any failures before saving the project.

The script uses the active timeline's rate, rounds to the nearest frame and joins same-frame notes with ` / `. It skips occupied frames and out-of-range notes. Preview again if the active project, timeline, start, duration, rate or available frames change. Edits that preserve duration may go undetected.

**Experimental.** Tested with Resolve's Lua 5.1 interpreter and a simulated timeline. Live project behavior remains unverified. Lua file access is unnecessary. Navigation handles non-drop timecode and semicolon-delimited drop-frame at 29.97 or 59.94 fps. If the Console truncates a long review, loses the confirmation command or blocks scripts, import `markers-resolve.edl` via the timeline's marker import menu.
