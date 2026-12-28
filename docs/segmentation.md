# Recortar a parte visível de uma peça

Use `vision segment` quando uma caixa incluir dedos, apoio ou fundo entre partes da peça. Trabalhe na máquina local com o [Vision instalado](../README.md#instalar). A imagem original permanece intacta.

## Das caixas aos pixels

1. Execute `rea3d vision adapt captures/peca --output artifacts/plano`. Abra `artifacts/plano/regions.html`. Marque uma caixa verde por foto única. Deixe uma pequena margem ao redor da peça. Exclua em vermelho só regiões que com certeza estão fora do alvo. Uma caixa de mão que cruza um encaixe pode cortar o encaixe. Nesse caso, prefira o pincel na próxima etapa.
2. Salve o arquivo baixado como `artifacts/plano/regions-edited.json`. Use uma pasta de saída nova fora das fotos.

```sh
rea3d vision segment captures/peca --regions artifacts/plano/regions-edited.json --output artifacts/recorte
```

3. Abra `artifacts/recorte/pixels.html` offline. A área verde é a seleção. Alterne **Máscara** para comparar com a foto. Apague fundo e obstruções, inclua bordas visíveis e confira aberturas. Uma superfície escura dentro de um furo pode pertencer à peça. Não pinte superfícies ocultas.
4. Sem proposta, desenhe com **Incluir** ou use **Preencher área** e depois **Apagar**. A área escurecida fica bloqueada. Se a caixa estiver errada, volte à primeira etapa. **Desfazer** vale para os últimos 15 passos na foto atual. Cada alteração cancela a confirmação dessa foto.
5. Confirme **Revisei esta foto** em todas as vistas únicas. O botão **Salvar máscaras** baixa `pixels-reviewed.json`. Guarde o arquivo na pasta do recorte. Fechar a página apaga as edições da sessão. Guarde também as caixas originais.

Com pelo menos duas vistas únicas, compare os pontos ou faça um [ensaio de avaliação](evaluation.md).

```sh
rea3d vision match captures/peca --regions artifacts/recorte/pixels-reviewed.json --output artifacts/pontos
rea3d vision evaluate captures/peca --regions artifacts/recorte/pixels-reviewed.json --output artifacts/ensaio
```

## Como interpretar o resultado

O GrabCut usa a foto orientada com até 1.024 pixels no maior lado, três iterações e uma faixa de contexto de 18% do maior lado da área útil, com pelo menos 10 pixels quando disponíveis. A área fora da caixa e as exclusões são fundo fixo. A área restante começa como primeiro plano provável. Não há identificação automática de classes nesta etapa.

`segment-report.json` registra uma linha por arquivo. Os PNGs binários guardam somente propostas iniciais. As edições ficam no JSON revisado. Arquivos com os mesmos bytes contam uma vez.

| Sinal | Ação |
| --- | --- |
| `review` | Inspecione a proposta, inclusive as bordas internas. |
| `check_box` | A seleção ocupa quase toda a área ou alcança boa parte de uma borda. Confira se houve vazamento para o cenário. |
| `low_contrast`, `insufficient_samples`, `insufficient_foreground`, `grabcut_failed` | A foto exige seleção manual. O programa não presume que toda a caixa seja peça. |

As regras são heurísticas. Uma proposta pode incluir fundo ou perder material mesmo sem aviso. A fração selecionada não mede acurácia. Os testes sintéticos verificam um anel com fundo estampado em duas condições de luz. Eles não estabelecem desempenho para objetos reais.

## Compatibilidade e privacidade

A entrada aceita regiões v1 e v2 com caixas. A saída v3 guarda os pixels revisados, as caixas, exclusões, grupo, contraste e hash da captura. O formato usa bits em ordem de linha, do bit mais significativo ao menos significativo. `match` e `evaluate` verificam o vínculo com a foto e reaplicam os limites após redimensionar pelo vizinho mais próximo. SIFT e ORB restringem o centro do ponto, e a vizinhança do descritor pode incluir fundo. O [modo detail](detail.md) também filtra pontos próximos à borda e compara as silhuetas.

Até 128 arquivos, 32 MiB de regiões e 48 MiB de prévias codificadas. Use lotes menores se necessário. Uma falha pode deixar uma saída parcial. Não reutilize essa pasta. O HTML inclui imagens e nomes. Preserve-o em local privado, inclusive na pasta de downloads. Veja o [guia de compartilhamento](photography-guide.md#originais-e-compartilhamento).
