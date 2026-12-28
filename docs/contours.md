# Comparar contornos de peças lisas

Uma peça preta pode ter poucos pontos de textura e ainda exibir quatro círculos em torno de uma abertura. O REA Vision procura essas formas na região marcada e indica quais têm posições relativas semelhantes em duas fotos. Um círculo pode ser uma cabeça de parafuso, uma sombra, um reflexo ou um furo. A identificação depende da conferência das fotos.

## Teste sem fotos

Na raiz do projeto, com [Vision instalado](../README.md#instalar), use pastas novas.

```sh
python examples/vision-synthetic/contours.py captures/formas
rea3d vision match captures/formas/photos --regions captures/formas/regions.json --detector detail --output artifacts/formas
rea3d vision review captures/formas/photos --report artifacts/formas/match-report.json --output artifacts/formas/revisao.html
```

Abra o HTML local. Marque ou desmarque **Contornos 2D**. Os contornos azuis indicam elipses e os lilases indicam retângulos. Os números iguais sugerem uma associação dentro do par atual. Eles não são IDs permanentes de peças.

| Fotos do exemplo | O que verificar |
| --- | --- |
| 0 e 1 | Quatro formas numeradas após giro de 27°, redução para 84% e mudança de luminosidade. |
| 0 e 2 | Três formas mantêm suas posições relativas. A elipse deslocada deve ficar sem número. |
| 0 e 3 | Restam só duas formas visíveis na segunda foto. Nenhuma associação é proposta. |

O exemplo contém uma figura fora da área marcada. Ela deve ficar sem contorno. O grafo de pontos pode continuar vazio mesmo com quatro sugestões corretas.

## Aplicar às suas fotos

1. No [editor de regiões](adaptive-intake.md), marque a mesma face em cada vista. Exclua mãos, estampas e suportes que escondem a peça. Deixe margem ao redor de detalhes relevantes. Também é possível usar [pixels revisados](segmentation.md).
2. Substitua a pasta de fotos e o caminho de `--regions` no exemplo acima. Sem uma caixa marcada ou uma máscara revisada em cada uma das duas fotos, o par fica sem análise de disposição. Os modos SIFT, ORB e o controle de quadro inteiro do `evaluate` permanecem independentes.
3. Confira cada sugestão nas fotos. Uma estampa dentro da seleção também pode conter formas repetidas. Em fotos de alta resolução, experimente `--max-side 1536` em uma nova saída. Registre divergências. Aumentar a resolução pode tanto recuperar detalhes como introduzir ruído.
4. Preserve os originais e o HTML em [local privado](photography-guide.md#originais-e-compartilhamento). O relatório contém coordenadas e caminhos. O HTML inclui prévias.

## Leitura do relatório

Em `match-report.json`, cada entrada de `images[].contours` contém tipo aproximado, centro, área em pixels quadrados, proporção entre os lados da caixa orientada e polígono simplificado. A origem é o canto superior esquerdo da amostra orientada. O centro é o da elipse ajustada ou da caixa orientada. Em `pairs[].layout.links`, cada dupla aponta para índices a partir de zero nas listas das duas imagens, na ordem do par.

| Estado de `layout` | Interpretação |
| --- | --- |
| Ausente | A comparação de formas não foi executada. Confira o detector, a seleção, o grupo e a janela. |
| `insufficient` | Pelo menos uma imagem tem menos de três formas elegíveis. |
| `inconsistent` | Nenhuma associação atingiu os critérios. |
| `ambiguous` | Mais de uma associação obteve o maior número de formas. O relatório omite a numeração. |
| `similar` | Uma associação obteve mais apoio que as demais. Confira as formas numeradas, inclusive quando o par de pontos foi rejeitado. |

## Critérios experimentais

- A partir da luminância, o algoritmo suaviza a imagem com filtro gaussiano 5 × 5, aplica Canny com limiares 14 e 36 e descarta cinco pixels junto aos limites da seleção. Procura contornos na imagem, sem traçar as bordas desenhadas pelo usuário. Detalhes junto às exclusões podem desaparecer.
- Examina até 256 contornos por ordem de área, com pelo menos 80 px², lado menor de 10 px e até 2.048 vértices compactados. Filtra por convexidade, preenchimento da caixa e ajuste elíptico. Suprime centros quase coincidentes e guarda até dez propostas por foto. Anéis concêntricos podem virar uma única proposta.
- Dois centros separados por pelo menos 24 px em cada foto definem translação, rotação e escala uniforme no plano. As formas precisam ter o mesmo tipo, diferença de proporção de até 0,19 e tamanhos compatíveis. A razão entre a escala prevista e a observada pela raiz da área deve ficar entre 0,76 e 1,32. O algoritmo exige vizinhos recíprocos a até 4% da distância entre as âncoras na segunda foto.
- Exige pelo menos três centros, incluindo um afastado da linha de base em pelo menos 12% de seu comprimento, e pelo menos 60% da menor lista. Se ambas as fotos tiverem mais de três formas, um trio de um único tipo com tamanhos lineares muito parecidos em qualquer das fotos (razão máxima/mínima abaixo de 1,25) é descartado.
- Perspectiva acentuada, oclusões, iluminação desigual e simetrias podem criar associações incorretas ou impedir a comparação. Esses limites são heurísticos. As sugestões não alteram RANSAC, classificação dos pares, grafo ou métricas de sobreposição. Não fornecem pose, dimensão física, profundidade ou probabilidade de acerto.
