# Reconhecimento local por fotografia

O REA-3D 0.2.6 oferece três recursos opcionais. A análise padrão continua funcionando sem eles. Cada foto é avaliada de forma independente. Você pode usar só o que fizer sentido no seu caso.

| Você tem | Opção | O que aparece no editor |
| --- | --- | --- |
| Uma foto recortada da face de uma peça | `--reference` | Uma caixa que delimita a projeção da referência quando há correspondências suficientes |
| Fotos de objetos comuns e um pedido curto ou detalhado | `--semantic` | Caixas com nomes de categorias e pontuações do detector |
| Um objeto segurado ou uma mão ao fundo | `--hands` | Caixas delimitando os pontos de mãos que o modelo encontrou |

As caixas amarelas são **sugestões**. Uma caixa pode misturar a peça com os dedos, o apoio ou a mesa. O reconhecimento não remove pixels, recupera superfícies ocultas nem confirma a identidade física de um exemplar.

## 1. Localizar uma peça específica com o Vision já instalado

Siga [Instalar](../README.md#instalar). Recorte uma foto de referência rente a uma face aproximadamente plana com detalhes próprios, como uma etiqueta, um padrão gravado ou um painel. Evite incluir o fundo ou uma textura repetida da mesa. Guarde o recorte fora da pasta com as vistas.

```sh
rea3d vision adapt captures/vistas --reference captures/painel.png --target "Painel frontal" --output artifacts/painel-01
```

Com `--reference`, o nome pode ser livre. A foto de referência define o que buscar. SIFT procura detalhes semelhantes e a homografia estima a projeção dessa face. A ferramenta pede ao menos 12 correspondências consistentes e exige que pelo menos 65% da área de referência seja coberta pela projeção inversa do quadro. Também aplica os [critérios de geometria](vision.md#critérios-experimentais). Uma cópia idêntica do arquivo de referência é registrada como `source_image` e não conta como descoberta.

A caixa retangular envolve a projeção e pode incluir fundo. Peças lisas, simétricas, deformáveis, fotografadas de costas ou em perspectiva muito diferente podem ficar sem sugestão. A marcação manual continua disponível. Os valores `inliers` e `inlier_fraction` descrevem o suporte geométrico desse par.

## 2. Procurar categorias em fotos comuns

Use a instalação Vision e Node.js com npm. Testamos o runtime local em Linux com Node.js 24. O comando de instalação baixa dependências e modelos uma vez. A análise usa os arquivos locais.

```sh
npm install --prefix "$HOME/.rea3d" --ignore-scripts --no-audit --no-fund @tensorflow/tfjs-core@4.22.0 @tensorflow/tfjs-converter@4.22.0 @tensorflow/tfjs-backend-wasm@4.22.0 @vladmandic/human@3.3.6
rea3d vision adapt captures/vistas --semantic --request "Quero modelar a motocicleta" --output artifacts/moto-01
```

Use o mesmo prefixo ao atualizar. Para outra pasta de instalação, defina `REA3D_MODELS` como o diretório pai de `node_modules`. Use apenas um diretório confiável que você controla.

- Sem descrição, `--semantic` lista as categorias encontradas. Com descrição, uma regra em português destaca a classe se encontrar um único termo reconhecido sem os indicadores de negação previstos. A regra pode falhar. Se houver mais de um candidato ou dúvida, informe `--target motocicleta`. Sem referência, essa opção já ativa o detector de objetos para as classes reconhecidas. A classe especial `mão` usa o detector de mãos.
- O [vocabulário e os sinônimos](../src/rea3d/context.py) correspondem às 80 categorias do modelo CenterNet instalado. Nomes específicos de produtos, componentes e variantes podem estar fora dele. Use a referência visual para esses casos.
- O processo Node.js recebe pela entrada padrão apenas pixels RGB orientados e reduzidos, com dimensões passadas como argumentos. O carregamento dos pesos usa arquivos locais. O processo carrega o modelo uma vez por lote. Analisa as fotos em sequência, com reaproveitamento de resultados entre quadros desativado. A inicialização e cada troca com o detector têm limite individual de 45 segundos. Se o processo falhar durante uma foto, essa análise fica incompleta e a próxima foto pode iniciar um novo processo.
- A pontuação mínima de proposta é 0,35. Uma pontuação de 0,80 não significa 80% de chance de acerto. Duas caixas da mesma classe em fotos distintas podem representar objetos diferentes.

## 3. Localizar mãos

Este modo usa MediaPipe 0.10.21 com uma distribuição diferente do OpenCV. **Use um ambiente separado** para evitar que duas distribuições gravem o mesmo módulo `cv2`. O extra `hands` já inclui as dependências de visão. Testamos a instalação em Linux x86-64 com Python 3.12. Outros ambientes dependem da disponibilidade de pacotes compatíveis.

```sh
python3.12 -m venv .venv-hands
source .venv-hands/bin/activate
python -m pip install -e ".[hands]"
python -m pip check
rea3d vision adapt captures/vistas --hands --output artifacts/maos-01
```

Em PowerShell, crie com `py -3.12 -m venv .venv-hands` e ative com `.\\.venv-hands\\Scripts\\Activate.ps1`. Ao atualizar, mantenha o ambiente separado e repita a instalação do extra `hands` após atualizar o Git. Para voltar à instalação convencional, execute `deactivate` e ative o ambiente anterior.

O modelo busca até quatro mãos por foto. A caixa é calculada pelos 21 pontos estimados de cada mão. A ferramenta não usa a classificação de lateralidade como confiança na detecção. Dedos isolados, mãos cortadas e pegadas fechadas podem passar despercebidos. É possível combinar `--hands` com `--semantic` ou com `--reference`.

## 4. Conferir e aplicar

1. Abra o arquivo privado `regions.html` da saída escolhida. Em **Detecções para revisar**, selecione uma sugestão. A caixa amarela é independente da máscara azul. Se a foto não tiver sugestão, confira o material original e delimite o alvo quando necessário.
2. **Usar como peça** aplica uma caixa verde. **Excluir caixa** adiciona uma exclusão vermelha. Uma caixa amarela não altera a comparação até ser aplicada. Desfaça uma exclusão que cobrir parte do alvo e marque manualmente uma região menor. Confira se o apoio pertence à montagem.
3. Separe poses pelos grupos e salve. Guarde o arquivo baixado como `artifacts/regioes-revisadas.json`. Aplique as regiões à mesma pasta de fotos originais.

```sh
rea3d vision match captures/vistas --regions artifacts/regioes-revisadas.json --output artifacts/comparacao-01
rea3d vision review captures/vistas --report artifacts/comparacao-01/match-report.json --output artifacts/comparacao-01/review.html
```

A comparação exige duas fotos distintas e a revisão exige ao menos um par avaliado. Em `adapt-report.json`, confira `plan.recognition`, `images[].suggestions` e, quando houver, `reference_status`. Uma falha de inferência registra `recognition_failed` e torna o relatório incompleto. Fotos, relatórios, prévias e marcações devem permanecer privados.

## Como reproduzir os testes

Execute a [suíte principal](../README.md#testes) com Vision. Ela cobre categorias, sugestões inválidas, referência conhecida movida sobre outros fundos, imagens independentes, revisão e exportação. Para o ensaio adicional com os detectores reais, instale os recursos das seções 2 e 3. No ambiente de mãos com Python 3.12, use os exemplos incluídos em scikit-image.

```sh
python -m pip install scikit-image==0.26.0
python -m pip check
python tests/recognition_smoke.py -v
```

O teste usa só os arquivos de exemplo do pacote. Em seis imagens de controle, a versão avaliada sugeriu motocicleta nas duas vistas da motocicleta e xícara na foto de café. Nenhuma mão foi detectada nesse lote. Também apareceu uma sugestão incorreta de relógio na foto de um foguete. Esse ensaio verifica o funcionamento e a priorização do alvo escolhido. Ele não estima acurácia geral.
