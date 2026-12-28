# Comparar peças com pouco contraste

Use `detail` quando a peça tiver marcas fracas, por exemplo, ranhuras em plástico escuro ou uma inscrição quase da cor da superfície. Verifique se as fotos mostram a mesma face. Se a peça estiver lisa, desfocada ou com reflexos fortes, o resultado pode continuar sem ligações. Preserve essas fotos para inspeção.

## Com fotos reais

Comece com as [caixas revisadas](adaptive-intake.md) ou com os [pixels revisados](segmentation.md). Na raiz do repositório, ajuste os caminhos e escolha saídas novas.

```sh
rea3d vision match captures/peca --regions artifacts/recorte/pixels-reviewed.json --detector detail --output artifacts/detalhes
rea3d vision review captures/peca --report artifacts/detalhes/match-report.json --output artifacts/detalhes/revisao.html
```

O HTML é privado. Revise as pontas das linhas nas fotos originais. Observe se seguem a peça ou uma interferência, como estampa, reflexo ou sombra. Em fundos variados, prefira delimitar a peça. Sem `--regions`, a análise inclui o cenário inteiro.

## Exemplo sem fotografias particulares

```sh
python examples/vision-synthetic/detail.py captures/baixo-contraste
rea3d vision evaluate captures/baixo-contraste/photos --regions captures/baixo-contraste/regions.json --labels captures/baixo-contraste/pairs.json --detector all --output artifacts/ensaio-detalhes
rea3d vision review captures/baixo-contraste/photos --report artifacts/ensaio-detalhes/detail-marked/match-report.json --compare artifacts/ensaio-detalhes/sift-marked/match-report.json --output artifacts/ensaio-detalhes/revisao.html
```

As quatro vistas têm o mesmo fundo estampado. O par 0–1 compartilha uma textura fraca deslocada 21 px para a direita e 13 px para baixo, com alteração de luminosidade. A vista 2 tem outra textura e a 3 tem apenas um gradiente de luz. Entre seis pares, espera-se que apenas 0–1 tenha uma ligação com suporte na superfície. Veja `detectors.detail` em `evaluation-report.json` e compare `full` e `marked`. O quadro inteiro pode ligar até fotos sem peça em comum. Esse é um teste controlado. Não estime a acurácia em fotografias reais a partir dele.

## Formas internas

Nas caixas marcadas ou máscaras revisadas, confira também os [contornos 2D](contours.md). Essa análise procura formas na foto e funciona mesmo em uma caixa retangular sem silhueta útil.

## Como funciona o realce

O modo usa SIFT após normalização local. Na amostra orientada, para cada pixel ativo, o programa mede a média e a variância da luminância em uma janela de 25 × 25 px. Exclui os pixels fora da seleção desse cálculo. Subtrai a média, multiplica por `40 / sqrt(variância + 25)` e soma 128. O ganho máximo é 8. Valores são limitados a 0–255 e o exterior recebe 128. A redução de resolução anterior a essa etapa pode misturar cores na borda. O ajuste CLAHE do editor fica desativado em ambas as execuções de `detail`.

O SIFT procura até 3.000 pontos com limiar de contraste de 0,02. Descarta centros próximos ao limite da máscara ou do quadro, com margem mínima de 10 px ou 5,5 vezes o tamanho do ponto, o maior desses dois valores. Mantém até 1.500 descritores. A filtragem pode excluir detalhes de peças finas. Os [critérios geométricos](vision.md#critérios-experimentais) continuam iguais aos dos outros modos.

Em `images[].detail`, confira `border_filtered` e `status`.

| Estado | Interpretação |
| --- | --- |
| `no_interior` | Imagem pequena, área vazia ou estreita para a margem. Verifique o recorte e teste o SIFT padrão. |
| `no_detail` | Nenhum ponto sobreviveu à seleção. Procure uma vista com inscrições ou detalhes visíveis. |
| `sparse` | Menos de 12 pontos. Insuficiente para o critério atual de homografia. |
| `extracted` | Pelo menos 12 pontos na foto. Confira quantos correspondem de fato entre as vistas. |

## Quando só existe a forma

Com máscaras v3 revisadas, `detail` calcula uma comparação auxiliar para cada par tentado na área marcada. Recorta a caixa mínima de cada máscara, conserva a proporção e centraliza em uma grade de 128 × 128. Gira a segunda máscara em 0°, 90°, 180° e 270° no sentido anti-horário. O campo `pairs[].silhouette.iou_by_quarter_turn` registra a interseção dividida pela união a cada giro. O maior valor fica em `best_iou`. A revisão HTML mostra os quatro valores, inclusive em pares rejeitados.

Uma silhueta vazia, retangular totalmente preenchida, com menos de 64 pixels ativos ou com lado menor que 8 px fica sem pontuação. A grade pode perder furos finos. Com caixas v1/v2 ou análise do quadro inteiro essa comparação está ausente.

Duas peças diferentes podem ter o mesmo perfil. Enquadramento, mãos, perspectiva e pose também mudam a silhueta. A pontuação descreve duas seleções humanas em 2D. Ela não identifica o objeto, não determina a rotação física, não cria pontos nem altera o grafo. A IoU com máscaras de referência independentes em [avaliação](evaluation.md) mede outra coisa, a qualidade do recorte.
