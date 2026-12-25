# REA Vision — v0.2.0

Primeira implementação computacional do REA-3D. Este módulo trabalha localmente sobre arquivos de imagem, sem enviar fotografias para serviços externos. Não produz malhas, nuvens de pontos, poses, medidas reais ou probabilidades de sucesso.

## Instalação e execução

Python 3.10+. A CLI de manifestos continua sem dependências externas; Vision usa o extra opcional Pillow e NumPy.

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

As máscaras resultantes têm a resolução da amostra orientada, não a resolução original, e são PNG em escala de cinza (0 fundo, 255 candidato). Estados: `not_requested`, `candidate`, `rejected`. Uma candidata precisa de revisão visual. Fundos complexos, sombras, superfícies reflexivas e objetos da cor do fundo podem produzir erros ou rejeições. O sistema ainda não inclui segmentação por IA, correspondência de características entre fotos, classificação de vistas ou calibração de câmera.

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

As imagens da demonstração são geradas deterministicamente (retângulo nítido e versão suavizada), não fotos de objetos reais. Os testes verificam operações e casos negativos; não constituem benchmark de acurácia em fotografias de campo. Próxima etapa: integração de características e correspondências multivista com OpenCV e validação em conjuntos de fotos autorizadas.
