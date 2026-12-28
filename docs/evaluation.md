# Avaliar correspondências em fotografias

O comando `rea3d vision evaluate` ajuda a responder duas perguntas. Os pontos em comum ficam na peça ou no ambiente? Ao restringir a busca à peça, quantos pares com sobreposição deixam de ser encontrados?

O programa executa duas comparações por detector. `full` usa o quadro inteiro e `marked` usa a caixa verde menos as exclusões vermelhas ou os pixels revisados no [editor](segmentation.md). O campo `selection` identifica `boxes` ou `reviewed_pixels`. Resolução, janela e grupos permanecem iguais. O modo `detail` calcula contraste local sobre a área disponível em cada execução. SIFT e ORB preservam o ajuste CLAHE escolhido. Você recebe os relatórios de cada execução e um resumo. Esse é um ensaio de correspondência entre imagens. Ele não certifica identidade do objeto, pose, escala ou medidas.

Por padrão, `--detector both` executa SIFT e ORB. `--detector detail` usa apenas [realce local](detail.md) e `--detector all` executa os três modos, com seis comparações de lote no total. As pontuações auxiliares de silhueta ficam no relatório `detail-marked/match-report.json` para regiões v3. Elas não alteram as métricas de pares.

## Reproduzir sem fotos particulares

Com o [Vision instalado](../README.md#instalar), execute na raiz do projeto.

```sh
python examples/vision-synthetic/evaluation.py captures/estampa
rea3d vision evaluate captures/estampa/photos --regions captures/estampa/regions.json --labels captures/estampa/pairs.json --truth-masks captures/estampa/truth --output artifacts/estampa
python examples/vision-synthetic/evaluation.py captures/liso --plain
rea3d vision evaluate captures/liso/photos --regions captures/liso/regions.json --labels captures/liso/pairs.json --truth-masks captures/liso/truth --output artifacts/liso
```

As duas cenas têm três imagens. A superfície de `0.png` aparece em `1.png` deslocada 25 pixels à direita e 20 abaixo, com menos luz. A imagem `2.png` contém outra textura. Uma pequena região cobre parte do alvo. O gerador conhece a posição do alvo, as partes encobertas e os pares relacionados antes de executar o detector. O fundo fica parado. O modo `--plain` substitui a textura do fundo por uma superfície lisa.

Abra `artifacts/estampa/evaluation-report.json`. Em `detectors.sift.pairs`, compare `full` e `marked` do primeiro par. Em uma execução de referência, houve ligação entre as primeiras vistas nos dois modos. No quadro inteiro, todos os pontos caíram fora do alvo. Com marcações, os pontos passaram a acompanhar o alvo. O rótulo de sobreposição, sozinho, daria crédito aos dois resultados. Confira sempre a localização. Resultados numéricos podem variar com a versão do OpenCV.

Para inspecionar esse par no navegador, gere as duas revisões em arquivos separados.

```sh
rea3d vision review captures/estampa/photos --report artifacts/estampa/sift-full/match-report.json --output artifacts/estampa/quadro.html
rea3d vision review captures/estampa/photos --report artifacts/estampa/sift-marked/match-report.json --output artifacts/estampa/peca.html
```

## Avaliar fotos reais

1. Escolha uma peça e identifique quais faces estão visíveis. Se possível, repita vistas semelhantes com fundos diferentes. Registre variação de luz, reflexos, movimento, mãos e apoios. Se houver apenas um lote espontâneo, informe essa limitação. Separe configurações incompatíveis por grupo.
2. **Antes de ver as previsões**, marque os pares com partes físicas visíveis em comum, usando o formato abaixo. Omita os casos duvidosos. Essa etapa é opcional. Para uma avaliação independente, peça a outra pessoa que confira as anotações sem consultar os resultados.
3. Execute `rea3d vision adapt captures/peca --output artifacts/plano`. Abra `artifacts/plano/regions.html`, desenhe um alvo verde para cada vista única e exclua interferências em vermelho. A caixa envolve a **parte visível** do objeto e pode conter fundo ou furos. Use as mesmas marcações em todos os testes. Salve o JSON exportado como `artifacts/regions-edited.json`.
4. Execute o comando abaixo. Omitir `--labels` permite avaliar a posição dos pontos sem declarar quais pares deveriam se conectar.

```sh
rea3d vision evaluate captures/peca --regions artifacts/regions-edited.json --output artifacts/ensaio-01
```

O detector padrão é `both` (SIFT e ORB). Escolha `--detector sift` ou `--detector orb` para limitar o ensaio. O padrão para o maior lado é 1.024 pixels. Use `--max-side 1536` em outra execução para investigar resolução. A opção `--window 4` restringe comparações às quatro vistas únicas anteriores na ordenação dos arquivos. Cada rodada obedece aos [limites do Vision](vision.md#limites-de-lote). Os dois detectores juntos fazem até quatro rodadas. Reserve espaço para quatro relatórios.

### Rótulos de sobreposição

Crie um JSON como o seguinte, substituindo os caminhos pelos nomes relativos da sua pasta. Use `--labels artifacts/pares.json` se o salvar com esse nome. A ordem das duas fotos é indiferente. Não repita pares. Arquivos idênticos não são vistas independentes.

```json
{
  "version": 1,
  "pairs": [
    {"images": ["frente.jpg", "lateral.jpg"], "overlap": true},
    {"images": ["frente.jpg", "outra-peca.jpg"], "overlap": false}
  ]
}
```

`true` indica que as fotos compartilham uma parte identificável da peça. `false` indica ausência de sobreposição na peça, mesmo que o ambiente seja igual. Guarde a lista junto das regiões correspondentes e revise os nomes se substituir os arquivos. A CLI verifica os hashes das fotografias nas regiões e registra os hashes do JSON de anotações e do JSON de regiões. Ela não verifica quem produziu os rótulos.

### Interpretar os resultados

| Campo | Leitura |
| --- | --- |
| `evaluated_in_both` | Pares processados sem erro nos dois modos do mesmo detector |
| `error_pairs` e `labels_without_comparison` | Pares com erro e rótulos sem comparação concluída. Confira também a janela e os grupos em `coverage` |
| `candidates` e `all_outside` | Pares candidatos e subconjunto em que todas as correspondências têm as duas extremidades fora das regiões marcadas |
| `both_inside`, `one_inside`, `both_outside` | Para cada candidato, contagem de correspondências com duas, uma ou nenhuma extremidade na região |
| `labelled_positive_without_inside_points` | Pares positivos com ligação candidata, mas sem uma única correspondência dentro do alvo nas duas vistas |
| `reasons` | Motivos de rejeição. `too_few_matches` indica poucos pontos em comum após a filtragem |
| `overlap_scores` | Matriz de confusão e métricas de sobreposição somente nos pares rotulados e avaliados nos dois modos |

Uma ligação candidata conta como previsão de sobreposição. Nos pares positivos, uma candidatura soma um verdadeiro positivo (TP) e uma rejeição soma um falso negativo (FN). Nos negativos, uma candidatura soma um falso positivo (FP) e uma rejeição soma um verdadeiro negativo (TN). Precisão = TP / (TP + FP). Recall = TP / (TP + FN). F1 = 2TP / (2TP + FP + FN). Denominadores iguais a zero produzem `null` no JSON ou um travessão no terminal. Pares omitidos, com erro ou sem rótulo ficam fora das métricas.

**Exemplo de interpretação.** Se houver quatro ligações no quadro inteiro, todas fora da peça, e nenhuma após marcar o alvo, a interferência observada desapareceu. A peça continua sem ligação geométrica. Não reduza o critério mínimo só para obter um resultado. Verifique o motivo da rejeição e procure outra vista já disponível com um detalhe comum. Se faltar evidência, registre a lacuna.

### Comparar máscaras de forma independente

`--truth-masks` é opcional. Ele avalia a proposta original do `adapt` preservada nas regiões v2. Com regiões v3 a IoU avalia o recorte após a intervenção humana. Registre essa diferença ao comunicar o resultado. Para cada foto, forneça um PNG desenhado de forma independente, em cinza de 8 bits, com 255 no alvo visível e 0 no restante. Use a orientação e a resolução de análise do `adapt`, inclusive quando o ensaio usar outro `--max-side`. Para `vistas/a.jpg`, o arquivo esperado em uma pasta separada é `vistas/a.jpg.png`. Não use a proposta automática como referência.

A IoU é a área da interseção dividida pela área da união. O resumo `segmentation` informa a média entre as propostas existentes, a quantidade avaliada e as ausências. Uma foto sem proposta recebe `no_proposal`. Confira essa contagem junto com a média. A caixa verde usada no ensaio de pontos não serve como máscara de referência para IoU.

### Limites e privacidade

O arquivo de regiões aceita até 32 MiB, os rótulos até 8 MiB e cada PNG até 8 MiB. Saídas existentes são preservadas. O código 1 indica falha, erro de comparação ou ausência de pares comparáveis. Zero candidaturas em pares avaliados é um resultado válido. Use uma saída nova ao repetir o teste.

Os relatórios incluem nomes, coordenadas e hashes. Os HTML de revisão incorporam prévias. Guarde esse material em local privado. Para compartilhar resultados, siga o [guia de cópias](photography-guide.md#originais-e-compartilhamento). Para medir generalização, use objetos e ambientes diferentes dos usados para ajustar o algoritmo e divulgue cobertura por condição. Não extrapole um teste sintético ou uma peça isolada para todos os usos.
