# GRIN × Premiere Pro

## Português

### Painel GRIN dentro do Premiere Pro 2022

**Experimental e sem assinatura.** O painel usa CEP 11 para o Premiere 22.x. Uma instalação comum do Premiere pode recusar extensões sem assinatura. É preciso um ambiente de desenvolvimento CEP que já aceite esse tipo de painel ou uma futura distribuição assinada. O GRIN não muda o Registro nem as configurações de segurança. A cópia dos arquivos não comprova que o painel abriu. Os testes usaram um editor simulado.

1. Na área de painéis do GRIN, escolha **Premiere Pro** e confirme a cópia. O painel usa o idioma do GRIN no momento da cópia. Reinicie o Premiere e procure **Janela → Extensões → GRIN**. Se o menu não aparecer, use o XML ou o método JSX abaixo.
2. Abra uma cópia da sequência. No painel, escolha **Abrir review.json** e selecione o arquivo da revisão salva pelo GRIN. Se você salvar novas notas, escolha o arquivo novamente. O painel lê a cópia escolhida, sem sincronização automática.
3. Confira o vídeo, o projeto e a sequência indicados. Clique numa nota para ir ao ponto correspondente. Ao mudar de timeline, use **Usar sequência ativa** para atualizar o destino. O GRIN verifica o identificador do projeto e da sequência, a duração e a taxa de quadros. Ele não reconhece alterações da montagem com a mesma duração.
4. Clique em **Importar marcadores** e confira a janela de confirmação do Premiere. A importação inclui todas as notas daquele arquivo e usa as regras de tempo descritas abaixo. O painel não salva o projeto. Confira a timeline antes de salvar.

Para desinstalar ou substituir uma versão anterior, feche o Premiere e mova a pasta `org.grinbuddy.premiere` para fora de `%APPDATA%\Adobe\CEP\extensions` no Windows ou `~/Library/Application Support/Adobe/CEP/extensions` no macOS. O instalador não substitui pastas existentes.

### Alternativa com script avulso

**Experimental.** O script JSX mira o Premiere Pro 2022 no Windows. A API foi simulada nos testes. Ainda falta validar o script no Premiere real. O XML continua disponível para quem prefere importar uma sequência separada.

1. Revise um vídeo exportado desde o primeiro quadro da sequência inteira. Salve a revisão. Com o mesmo cartucho ativo, escolha `/export` → **Premiere Pro** no GRIN. Sem cartucho, o GRIN usa a última revisão avulsa. Cada exportação gera um arquivo `GRIN-Premiere-….jsx` novo com os textos e tempos de todas as notas da última revisão, inclusive as resolvidas.
2. No Premiere, abra uma cópia da sequência e deixe a timeline certa ativa. O script não verifica se a montagem corresponde ao vídeo.
3. Se o painel gratuito [JSX Launcher](https://exchange.adobe.com/apps/cc/12096) estiver disponível para sua versão, instale-o pelo Adobe Exchange. Em **Janela → Extensões → JSX Launcher**, abra o menu do painel, escolha **Select Folder...** e selecione a pasta da revisão. Clique no botão do arquivo gerado. Execute apenas scripts de origem confiável.
4. Confira nome da sequência, taxa de quadros, prévia da primeira nota e quantidade de marcadores. Cancele se algo estiver errado. Ao confirmar, o script adiciona marcadores à sequência ativa e oferece pular para o primeiro. Confira o resultado antes de salvar o projeto manualmente.

Outra opção é abrir o JSX no VS Code com o [ExtendScript Debugger da Adobe](https://marketplace.visualstudio.com/items?itemName=Adobe.extendscript-debug), escolher **Evaluate Script in Host...** na paleta de comandos e selecionar o Premiere Pro aberto.

Os tempos são relativos ao começo da sequência, independentemente do timecode de exibição. O GRIN arredonda ao quadro mais próximo, reúne notas do mesmo quadro e ignora quadros fora da sequência ou com um marcador já iniciado ali. Repetir a importação não atualiza marcadores. Se o Premiere interromper a execução, pode haver marcadores parciais.

## English

### GRIN panel inside Premiere Pro 2022

**Experimental and unsigned.** This panel targets CEP 11 in Premiere 22.x. A standard Premiere installation may reject unsigned extensions. Use an existing CEP development environment that accepts unsigned panels or wait for signed distribution. GRIN leaves the registry and security settings untouched. Copying files does not confirm the panel loads. Tests used a simulated host.

1. From GRIN's panels screen, select **Premiere Pro** and confirm the copy. The panel uses the GRIN language selected at installation. Restart Premiere and look under **Window → Extensions → GRIN**. If absent, use XML or the standalone method below.
2. Activate a copy of your sequence. In the panel, click **Open review.json** and pick the saved GRIN review. Pick the file again after saving new notes. The panel loads a snapshot without automatic synchronization.
3. Check the video, project and sequence displayed. Click a note to jump to its time. After switching timelines, click **Use active sequence** to refresh the destination. GRIN checks project and sequence IDs, duration and frame rate. It cannot detect changes to a cut of the same duration.
4. Select **Import markers** and review the confirmation dialog in Premiere. The import uses all notes in the file and the timing rules described below. The panel leaves saving to you. Verify the timeline first.

To uninstall or replace an earlier version, close Premiere and move the `org.grinbuddy.premiere` folder out of `%APPDATA%\Adobe\CEP\extensions` on Windows or `~/Library/Application Support/Adobe/CEP/extensions` on macOS. The installer refuses to overwrite an existing folder.

### Standalone script alternative

**Experimental.** The JSX targets Premiere Pro 2022 on Windows. Tests use a simulated host. The script still needs a real Premiere test. XML remains available for importing a separate sequence.

1. Review a full sequence export starting at its first frame. Save the review. With the same cartridge active, choose `/export` → **Premiere Pro** in GRIN. Without a cartridge, GRIN uses the latest standalone review. Each export creates a new `GRIN-Premiere-….jsx` file containing text and times for all notes from the latest review, including resolved ones.
2. Activate a copy of the intended sequence in Premiere. The script cannot verify the cut matches the video.
3. If the free [JSX Launcher](https://exchange.adobe.com/apps/cc/12096) panel is available for your version, install it through Adobe Exchange. In **Window → Extensions → JSX Launcher**, open the panel menu, choose **Select Folder...**, select the review folder and click the generated script's button. Only run trusted scripts.
4. Check sequence name, frame rate, first note preview and marker count. Cancel if anything looks wrong. Confirm to add sequence markers, then optionally jump to the first one. Verify before saving your project manually.

Alternatively, open the JSX in VS Code with the [Adobe ExtendScript Debugger](https://marketplace.visualstudio.com/items?itemName=Adobe.extendscript-debug). Select **Evaluate Script in Host...** in the command palette and choose the running Premiere Pro host.

Times are relative to the beginning of the sequence regardless of displayed timecode. The script rounds to the nearest frame, groups notes on the same frame, and skips frames outside the sequence or where a marker already starts. Repeating the import does not update markers. Interrupted imports may leave partial markers.

See the [Premiere sequence API](https://ppro-scripting.docsforadobe.dev/sequence/sequence/) and [marker collection API](https://ppro-scripting.docsforadobe.dev/collection/markercollection/).
