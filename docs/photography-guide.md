# Captura de fotografias — protocolo REA-3D v1.1

Este guia adapta a captura ao tamanho do objeto, à finalidade da modelagem e ao equipamento que o usuário possui. É possível começar com imagens já existentes; os roteiros são sugestões, não requisitos absolutos.

## Preparação

- Fotos nítidas, com iluminação difusa e fundo simples; preserve os originais e EXIF.
- Mantenha o objeto estático durante cada conjunto de fotos. Rode a câmera ao redor dele ou use mesa giratória com alvo fixo ao objeto e fundo segmentável.
- Mantenha sobreposição entre vistas; evite alterações de zoom/foco que não sejam registradas. Fotos de detalhe devem ter pontos comuns com as vistas gerais.
- Não force desmontagem ou acesso inseguro. Capture poses diferentes em conjuntos separados.
- Registre o modelo/variante, data, dispositivo, lente, pose e ID da referência quando conhecidos.

## Escolha do auxílio dimensional

| Recurso | Como usar | Limite |
| --- | --- | --- |
| Sem instrumento | Registrar silhuetas, ângulos e proporções | Sem escala métrica verificável |
| Régua rígida | Encostar junto à face medida, sem cobrir bordas; marcas legíveis | Escala local ao plano |
| Trena/fita métrica | Referenciar distâncias longas e pontos de extremidade; conferir alinhamento, tensão e curvatura | Flexão/desalinhamento altera leitura |
| Paquímetro/micrômetro | Mostrar garras/contatos e leitura; anotar pontos e unidade | Instrumento e técnica determinam incerteza |
| Medidas escritas | Anotar cada valor e seus extremos; relacionar a foto | Validar associação e unidade |
| Objeto/cartão conhecido | Usar apenas dimensão comprovada da peça correta, sem dados pessoais visíveis | Sem tamanho comprovado é só comparação visual |
| Folha quadriculada/alvo impresso | Conferir tamanho impresso em ambos eixos; evitar redimensionamento | Arquivo digital não garante escala física |
| Marcador fiducial/barra de escala | Usar dimensão real conferida e pontos identificáveis | Posição, visibilidade e calibração continuam necessárias |
| Alvo 3D ou padrão dimensional | Registrar geometria e distâncias conhecidas; manter fixo à cena | Exige correspondências adequadas |
| Sensor de profundidade/escâner | Registrar unidade, calibração, configuração e dados originais | Validar escala e erros nas superfícies |

Um documento técnico que corresponde exatamente à variante pode complementar qualquer uma dessas rotas. Alvos de calibração de câmera, como tabuleiros, ajudam a estimar parâmetros intrínsecos com múltiplas vistas; não calibram automaticamente a escala de qualquer cena posterior.

## Roteiros de captura

### Básico: seis faces

Registre frente, traseira, lados, topo e fundo, quando acessíveis. Capture uma foto geral por face e detalhes dos elementos críticos. Para medição plana, posicione a câmera perpendicularmente à face, inclua os dois extremos da dimensão e a escala no mesmo plano. Fotos inclinadas podem ser úteis para geometria e montagem, mas exigem correção adequada para medição.

### Multivista: fotogrametria

Para objeto acessível e estático, teste inicialmente três anéis em alturas diferentes, com 12 fotos por anel (36 fotos), mais 6 a 12 detalhes adicionais: **42–48 fotos** como exemplo de plano, não limiar de sucesso. Ajuste intervalo angular, cobertura, distância, textura e oclusões. Se a superfície for lisa, reflexiva ou transparente, não presuma que mais fotos resolverão o problema; avalie alternativas geométricas/manuais. O plano pode ser menor ou maior.

### Multiescala: conjunto e detalhes

1. Fotografe o objeto completo com referência global apropriada ao porte.
2. Fotografe subcomponentes com referência intermediária.
3. Use macro e paquímetro para furos, encaixes, espessuras, diâmetros ou cavidades pequenas.
4. Repita referências ou pontos conhecidos nas imagens que conectam os níveis.
5. Registre a transformação entre conjuntos; não aplique o mesmo fator pixel/mm a toda foto.

Exemplo: um suporte de monitor pode ser capturado com trena no braço completo, régua na carcaça da base e paquímetro nos alojamentos USB. As diferentes medidas devem ser associadas às partes corretas e reconciliadas com a montagem.

### Por porte

| Porte | Estratégia indicativa |
| --- | --- |
| Micro/detalhe | Macro controlado, paquímetro/micrômetro quando pertinente |
| Pequeno/de bancada | Régua, alvo impresso conferido ou barra de escala; órbita |
| Médio/de mobiliário | Régua/trena, múltiplas faces e submontagens |
| Grande/estrutura | Trena, alvos em diferentes regiões e conjuntos sobrepostos; controle de distâncias |

As categorias de porte são relativas à capacidade de captura e não têm limites universais fixos.

### Se houver apenas vídeos ou acervo existente

Selecione quadros distinguíveis e nítidos se houver acesso real aos vídeos; registre diferenças de pose. Se não houver referências métricas suficientes, prossiga em proporções relativas. Não solicite novas fotos repetidamente quando o usuário já informou que não pode produzi-las.

## Registro mínimo de medida

ID, atributo e peça, fonte/foto, instrumento ou documento, valor e unidade, pontos extremos, plano/eixo, método, resolução/incerteza quando conhecida e condição de observação. Registre dimensões globais e locais separadamente. Ex.: `base-width | foto 03 | régua | 100 mm (referência) | plano frontal | leitura conferida | incerteza não determinada`.

O plano de captura deve priorizar as imagens que resolvem a incerteza mais importante para o objetivo. Consulte [perfis e viabilidade](capture-profiles.md) e [confiança e escala](confidence-system.md).

## Referência técnica

- [OpenCV — calibração de câmera com tabuleiro de dimensões conhecidas](https://docs.opencv.org/2.4.3/doc/tutorials/calib3d/camera_calibration_square_chess/camera_calibration_square_chess.html) (referência conceitual histórica; confira a documentação da versão instalada ao implementar).

## Originais e compartilhamento

1. **Mantenha o original privado.** Guarde a captura sem alterações, com seu EXIF, em uma pasta de acesso restrito, fora de pastas públicas ou sincronizadas com terceiros. Mantenha um backup separado. Se usar o Vision, registre o SHA-256 do original no seu inventário privado. O arquivo `.gitignore` evita inclusões acidentais de arquivos novos nos caminhos previstos, mas não controla quem pode lê-los.
2. **Prepare uma cópia independente.** Em um editor local, aplique a orientação visual, recorte ou cubra permanentemente rostos, endereços, telas, etiquetas e reflexos sensíveis. Achate as camadas e exporte um novo JPEG ou PNG com nome neutro. Desative a inclusão de metadados, inclusive EXIF, GPS, XMP, IPTC e miniaturas. Não sobrescreva a captura.
3. **Verifique o arquivo exportado.** Reabra a cópia, confira a orientação e examine o quadro inteiro com zoom. Consulte os metadados com um leitor local, por exemplo `exiftool -a -G1 -s copia.jpg` se estiver instalado. Procure coordenadas, datas de captura, identificadores do dispositivo, comentários e miniaturas. Se houver dados privados, refaça a exportação. A remoção do EXIF não oculta texto nos pixels.
4. **Revise o que vai sair da pasta privada.** Compartilhe somente a cópia verificada e autorizada. Os arquivos `regions.html` e de revisão incorporam imagens. JSON, máscaras e pareceres podem revelar nomes, hashes, instruções e detalhes do objeto. Confira também a pasta de downloads. Para publicar uma demonstração, prefira os exemplos sintéticos.
5. **Preserve a rastreabilidade.** Registre a cópia como derivada. Alterações podem mudar o hash, as coordenadas ou a resolução. Se precisar analisar a cópia, gere novos relatórios e marcações para ela. Não reutilize medições afetadas pelo recorte ou pela alteração de escala.
