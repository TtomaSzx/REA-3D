# REA Vision — v0.2.1

Primeira implementação computacional do REA-3D. Este módulo trabalha localmente sobre arquivos de imagem, sem enviar fotografias para serviços externos. Não produz malhas, nuvens de pontos, poses, medidas reais ou probabilidades de sucesso.

## Instalação e execução

Python 3.10+. A CLI de manifestos continua sem dependências externas; Vision usa o extra opcional com Pillow, NumPy e OpenCV.

```sh
python -m pip install -e ".[vision]"
rea3d vision scan captures/ --output artifacts/vision-01
rea3d vision scan captures/ --output artifacts/vision-02 --mask border
```

Aceita um arquivo ou uma pasta (busca recursiva, extensões JPEG, PNG, WebP, TIFF e BMP). A pasta de saída deve ser nova e ficar fora da pasta de entrada. Não altera fotos nem sobrescreve resultados. Os diretórios convencionais `captures/` e `artifacts/` são ignorados pelo Git. Revise outros caminhos e arquivos antes de publicar.

| Opção | Função |
| --- | --- |
| `--mask none` | Padrão; somente inventário e métricas |
| `--mask border` | Candidata por diferença de cor em relação ao fundo da borda |
| `--mask alpha` | Candidata a partir da transparência já existente |
| `--threshold 35` | Diferença máxima por canal RGB, de 1 a 255 |
| `--max-side 1024` | Maior lado da amostra, de 64 a 2048 px, sem ampliar a imagem |

Limites de entrada: 100 MiB e 50 milhões de pixels por arquivo; imagens com múltiplos quadros são rejeitadas. O relatório mantém os erros por imagem e continua nos demais arquivos. Código de saída 0 quando todos foram processados; 1 se alguma imagem falhou ou a configuração é inválida. Máscara rejeitada não é falha de leitura: significa que a heurística não produziu candidata.

## Pipeline

1. Inventariar caminhos relativos e calcular SHA-256 do arquivo original.
2. Decodificar com Pillow; aplicar orientação EXIF e registrar dimensões antes e depois.
3. Ler somente valores ópticos presentes: exposição, abertura, ISO e distância focal.
4. Reduzir a imagem para a resolução de análise; transparência é composta sobre branco para métricas.
5. Calcular estatísticas de luminância e variância do Laplaciano com NumPy.
6. Se solicitada, testar uma máscara candidata e salvar PNG binário.
7. Emitir `vision-report.json` com versões de software, parâmetros, resultados, limitações e duplicatas exatas.

## Métricas e interpretação

| Métrica | Interpretação |
| --- | --- |
| Média e desvio padrão de luminância | Distribuição tonal da amostra de 0 a 255 |
| Frações de pixels escuros (≤5) e claros (≥250) | Indicadores descritivos, não prova de exposição inadequada |
| Variância do Laplaciano | Indicador de conteúdo de altas frequências; pode ajudar a comparar fotos da mesma cena em resolução semelhante |
| SHA-256 | Identidade dos bytes; duplicatas exatas são marcadas, não tratadas como observações independentes |

A variância do Laplaciano também depende da textura, ruído, iluminação e redimensionamento. Não há limiar universal de nitidez, classificação automática de foto adequada ou percentual de precisão. Valores EXIF são declarações da câmera/arquivo, não uma calibração validada.

## Segmentação candidata

O modo `border` supõe fundo aproximadamente uniforme e objeto separado das bordas. Usa a mediana RGB da faixa periférica como fundo e a distância máxima por canal para distinguir pixels. Verifica dispersão na borda, proporção de borda classificada como primeiro plano e área estimada de primeiro plano. Essas regras são heurísticas, não testes de verdade geométrica.

O modo `alpha` utiliza canal alfa acima de 127, quando existe transparência. Não identifica semanticamente o objeto.

As máscaras resultantes têm a resolução da amostra orientada, não a resolução original, e são PNG em escala de cinza (0 fundo, 255 candidato). Estados: `not_requested`, `candidate`, `rejected`. Uma candidata precisa de revisão visual. Fundos complexos, sombras, superfícies reflexivas e objetos da cor do fundo podem produzir erros ou rejeições. O sistema ainda não inclui segmentação por IA, classificação de vistas ou calibração de câmera.

## Contrato de saída e privacidade

`vision-report.json` é um relatório distinto do manifesto de projeto. Contém `report_version`, `pipeline`, `software`, `settings`, `limitations`, `images` e `summary`. Cada imagem recebe um ID local de inventário, caminho relativo, hash, dimensões, métricas, metadados ópticos e estado da máscara quando processada. IDs são determinísticos para a ordenação de uma execução, mas podem mudar se arquivos forem adicionados; use o hash para rastrear arquivos idênticos.

O relatório não contém imagens originais, EXIF bruto, GPS, data de captura ou identificadores da câmera. Os nomes relativos dos arquivos, hashes e as máscaras ainda podem ser sensíveis. Não publique sem autorização. O relatório não é automaticamente incorporado ao manifesto: o usuário ou agente deve relacionar evidências revisadas e não promover candidatas a observações confirmadas sem inspeção.

## Demonstração reproduzível

```sh
python examples/vision-synthetic/generate.py captures/vision-demo
rea3d vision scan captures/vision-demo --output artifacts/vision-demo --mask border
python -m pip install -e ".[test,vision]"
python -m unittest discover -s tests -v
```

As imagens da demonstração são geradas deterministicamente (retângulo nítido e versão suavizada), não fotos de objetos reais. Os testes verificam operações e casos negativos; não constituem benchmark de acurácia em fotografias de campo.

## Comparação de vistas na v0.2.1

Para encontrar fotos que podem mostrar uma mesma região, instale o extra atualizado e execute um dos detectores. Cada execução usa uma pasta de saída nova.

```sh
python -m pip install -e ".[vision]"
rea3d vision match captures/ --output artifacts/match-sift
rea3d vision match captures/ --detector orb --output artifacts/match-orb
```

O comando lê diretamente as imagens e usa a mesma orientação e resolução de análise de `scan`. Dispensa um relatório prévio. Examina o quadro inteiro, inclusive o fundo. Em fotografias de uma peça sobre um tecido estampado, uma ligação pode ser sustentada pelo tecido. Antes de usar a ligação, confira onde os pontos caíram em ambas as imagens.

### Como interpretar match-report.json

- Em `images`, localize os IDs, caminhos relativos, hashes, resoluções e quantidades de pontos. Arquivos idênticos ficam registrados como duplicados. Apenas a primeira ocorrência válida entra no grafo.
- Em `graph.edges`, cada ligação indica suporte geométrico candidato. `components` agrupa vistas conectadas. Confira `isolated` para identificar possíveis lacunas de textura, sobreposição ou enquadramento. Se dois grupos mostram a mesma peça, tente fotografar uma vista intermediária que mostre detalhes dos dois.
- Em `pairs`, consulte `reason` nos pares rejeitados. Para candidatos, `inlier_xyxy` guarda linhas [x1, y1, x2, y2] em pixels das amostras orientadas. A origem está no canto superior esquerdo. A ordem é a de `images` no par. Para converter à resolução orientada, aplique por eixo a razão entre `oriented_size_px` e `analysis_size_px`, levando em conta os centros dos pixels.
- A homografia transforma pontos da primeira vista na segunda. `planar_frame_overlap_fraction` fornece duas frações de área dos quadros sob essa transformação, uma por vista. A estimativa depende da validade do modelo plano em todo o enquadramento. Evite extrapolar uma face para a peça inteira.
- A matriz fundamental descreve a restrição epipolar x2ᵀ F x1 ≈ 0. Nesse caso a sobreposição de área fica nula no JSON (`null`). `support_area_fraction` mede a área relativa do fecho convexo dos pontos aceitos em cada imagem. `inlier_fraction` mede a fração de correspondências únicas que apoiam o modelo. Nenhum desses indicadores fornece precisão dimensional ou probabilidade de reconstrução.

### Critérios experimentais

Até 1.500 descritores por imagem. SIFT usa distância L2 e ORB usa Hamming. Exigimos que a melhor distância seja menor que 0,75 vezes a segunda nos dois sentidos e que os vizinhos sejam recíprocos. O algoritmo remove pontos repetidos no mesmo pixel arredondado. RANSAC tenta primeiro homografia (3 px, mínimo de 12 correspondências consistentes), depois matriz fundamental (1,5 px, mínimo de 20). Cada modelo precisa de pelo menos 35% de suporte entre os pares únicos e de 2% de cobertura espacial em cada quadro. Esses limites são heurísticos. Simetrias, padrões repetitivos, paralaxe, reflexos e movimentos de articulações podem invalidar a interpretação. O comando ainda não calcula poses, profundidade ou escala.

Por padrão, n fotos únicas geram n(n−1)/2 comparações. Para uma sequência ordenada pelo nome, use `--window 4` para comparar cada foto com até quatro anteriores válidas e únicas. Pares fora da janela ficam sem avaliação. A janela limita a memória dos descritores, mas o relatório cresce com a quantidade de pares e pontos. Com menos de duas imagens únicas utilizáveis ou falhas de leitura/processamento, a CLI sinaliza erro. A ausência de ligações em uma análise concluída é um resultado válido. O relatório contém caminhos e coordenadas potencialmente sensíveis.

### Experimento reproduzível

```sh
python examples/vision-synthetic/matching.py captures/pair-demo
rea3d vision match captures/pair-demo --output artifacts/pair-demo
```

O gerador cria uma textura A, uma transformação em perspectiva B e uma textura independente C. O resultado esperado é um par candidato A–B e C isolada. Contagens exatas podem variar entre versões. Este exemplo verifica a operação em condições controladas. A avaliação com capturas independentes de objetos físicos permanece pendente.
