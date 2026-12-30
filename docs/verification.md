# Verificação entre vistas

Use `rea3d vision verify` para investigar duas perguntas. Os mesmos pontos aparecem quando a resolução muda? Se um detalhe vai da foto A para B e de B para C, ele chega ao mesmo lugar que o caminho direto de A para C?

O comando executa [`detail`](detail.md) em cada tamanho e compara as execuções duas a duas. Com duas fotos, há apenas a comparação de resoluções. Com três ou mais, cada trio precisa de três pares com pontos repetidos para entrar no teste de ciclo.

## Exemplo reproduzível

Com [Vision instalado](../README.md#instalar), execute na raiz do repositório. Use diretórios novos.

```sh
python examples/vision-synthetic/verify.py captures/ensaio-verificacao
rea3d vision verify captures/ensaio-verificacao/photos --regions captures/ensaio-verificacao/regions.json --labels captures/ensaio-verificacao/pairs.json --output artifacts/ensaio-verificacao
```

Abra `artifacts/ensaio-verificacao/verification.html`. O gerador cria três vistas de uma superfície plana com textura, varia a perspectiva e escurece a terceira. Uma caixa exclui a área que ficou coberta. A quarta foto contém ruído independente. As três primeiras devem formar um ciclo nas combinações de 640, 800 e 960 px. A quarta deve ficar sem par repetido. Os seis pares são os mesmos em cada execução. Esse ensaio controlado não mede o desempenho em objetos reais.

## Usar fotos próprias

1. No [editor de regiões](adaptive-intake.md), marque a peça em cada vista e exclua as partes encobertas por mãos, suportes ou outros objetos. Se precisar de limites mais precisos, use [pixels revisados](segmentation.md). A ferramenta não identifica automaticamente a causa de uma oclusão nem preenche o que ficou escondido.
2. Agrupe fotos da mesma configuração. Se um braço articulado mudou de posição, compare a mesma peça rígida ou separe as configurações. Não marque como região comum uma face que ficou totalmente escondida.
3. Separe de 2 a 16 arquivos por lote. Execute em duas ou três resoluções crescentes entre 64 e 2048 px. A pasta de saída deve ser nova e ficar fora das fotos.

```sh
rea3d vision verify captures/peca --regions artifacts/recorte/pixels-reviewed.json --sizes 1024 1280 1536 --output artifacts/conferencia
rea3d vision review captures/peca --report artifacts/conferencia/1536/match-report.json --output artifacts/conferencia/revisao-1536.html
```

Sem `--sizes`, o programa calcula o menor lado maior do lote, limitado ao intervalo de 96 a 1536 px. Usa dois terços, cinco sextos e o total desse valor, arredondados. Uma miniatura no lote pode reduzir a resolução das demais. Confira as dimensões efetivas no HTML. As fotos nunca são ampliadas. Se uma das vistas repetir o mesmo tamanho nos dois limites, o par fica sem comparação de resolução.

Com `--window 2`, cada vista válida e única é comparada às duas anteriores na ordem dos nomes, desde que pertençam ao mesmo grupo. Uma janela de 1 impede ciclos de três vistas. Duplicatas exatas não são novas observações. O teto é de 120 pares por resolução e 560 trios por combinação de resoluções. Confira os [limites de entrada](vision.md#limites-de-lote).

## Como ler

| Resultado | Interpretação e ação |
| --- | --- |
| `repeated` | Pontos com suporte geométrico se repetiram nas duas resoluções. Confira se pertencem à peça. |
| `weak` | O mesmo modelo apareceu, mas poucos pontos se repetiram ou ficaram concentrados demais. |
| `one_scale` ou `model_change` | Só um tamanho gerou candidato ou as duas execuções escolheram modelos diferentes. Revise ambas. |
| `rejected` | Nenhuma das execuções gerou candidato geométrico. Verifique separadamente as formas. |
| `same_resolution`, `empty_region` ou `error` | Comparação indisponível. Confira os tamanhos, o recorte e os relatórios por resolução. |
| `consistent` | Um conjunto distribuído de caminhos chegou aos mesmos pontos nas três fotos. |
| `conflict` ou `insufficient` | Os caminhos divergiram ou faltou apoio para avaliar o ciclo. Um trio ausente não foi testado. |

As colunas de formas contam associações entre duas fotos em cada tamanho e quantas se repetiram com o mesmo tipo e posição nas duas execuções. Cinco formas comuns ainda podem coexistir com zero pontos geométricos. Uma associação de contornos não cria uma ligação no grafo.

## Critérios e rastreabilidade

- Para cada par com o mesmo modelo, use apenas os pontos aceitos pelo [RANSAC de cada execução](vision.md#critérios-experimentais). Transforme as coordenadas de cada eixo pela relação entre tamanhos efetivos, usando `(x + 0,5) × menor / maior − 0,5`. Compare os quatro valores das duas extremidades por distância euclidiana. Exija vizinhos recíprocos e distância inferior a 80% da segunda opção em cada sentido quando ela existir.
- Cada extremo deve estar a até 2,5 px na resolução menor. Exija 12 pontos comuns para homografia ou 20 para matriz fundamental, no mínimo 15% da menor contagem de pontos aceitos e área do fecho convexo de pelo menos 2% de cada quadro em ambas as resoluções. Os [contornos](contours.md) usam centros com tolerância de 4 px, em uma análise separada.
- Para cada trio elegível, conte os caminhos A→B→C que também têm um destino direto A→C. O ciclo fecha se o destino for exatamente o mesmo ponto nas duas resoluções. Exija ao menos 12 caminhos fechados, 80% de fechamento e cobertura de 2% por quadro nos seis quadros analisados. Com menos de 12 caminhos testáveis, o resultado é insuficiente. Uma taxa abaixo de 80% em 12 ou mais caminhos indica conflito.
- Os limiares são experimentais. Repetições do fundo ou padrões da própria peça podem sustentar ciclos incorretos. Não há calibração, estimativa de pose, profundidade, malha ou probabilidade de acerto.
- Use `--labels` apenas com [anotações independentes de sobreposição](evaluation.md). A previsão positiva exige `repeated`. Pares fora da janela, de outros grupos, com erro, região vazia ou resolução repetida ficam fora das métricas. Sem rótulos, precisão, revocação e F1 ficam nulas. A avaliação mede sobreposição dos pares, sem certificar os pontos individuais.

O resumo `verification.json` guarda os hashes das regiões e dos rótulos quando presentes, tamanhos, cobertura, estados, métricas e ciclos. Em `comparisons[].pairs[].shapes`, os dois índices começam em zero e apontam para as posições em `layout.links` do par nos dois relatórios de pontos. Cada pasta numérica preserva o `match-report.json`, com nomes relativos, hashes das fotos e pontos. O resumo HTML omite nomes de fotos e prévias. A revisão gerada com `vision review` contém prévias privadas. [Proteja os originais e os resultados](photography-guide.md#originais-e-compartilhamento).

A CLI retorna 1 em caso de erro ou quando nenhuma comparação é utilizável. Uma execução utilizável sem pontos repetidos pode retornar 0. Se as fotos ou seleções mudarem durante a leitura, descarte os resultados parciais e escolha outra saída.
