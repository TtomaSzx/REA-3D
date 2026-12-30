# Roadmap

- v0.1: prompt, metodologia, contrato de dados e CLI.
- v0.1.1 — Core Hardening: contrato estrutural, verificações semânticas, calibração declarada, proveniência e testes de regressão.
- v0.2.0 — REA Vision: aquisição local, hash, metadados ópticos, orientação EXIF, métricas de imagem e máscaras candidatas por heurística.
- v0.2.1 — SIFT, ORB, RANSAC, comparação de vistas e grafo de ligações candidatas.
- v0.2.2 — revisão visual offline das correspondências e exportação de pareceres.
- v0.2.3 — triagem do pedido em português, editor offline de regiões, ajuste local de contraste e comparação por grupos.
- v0.2.4 — análise por foto, variações suaves de iluminação, propostas por GrabCut e revisão de máscaras no editor.
- v0.2.5 — sugestões locais por categoria, detecção opcional de mãos e transferência de uma referência visual aproximadamente plana.
- v0.2.6 — avaliação por lote com regiões marcadas, rótulos opcionais, IoU de máscaras e cenas sintéticas reproduzíveis.
- v0.2.7 — [segmentação guiada](segmentation.md) com GrabCut e revisão manual por pixels. A classificação automática de cada interferência continua em estudo.
- v0.2.8 — [comparação de vistas com pouca textura](detail.md), realce local e comparação auxiliar de silhuetas.
- v0.2.9 — [contornos 2D](contours.md), comparação da disposição das formas e revisão offline.
- v0.2.10 — [repetição entre resoluções e ciclos de três vistas](verification.md) com regiões marcadas e rótulos opcionais.
- Próxima etapa — medir o desempenho em coleções físicas anotadas, incluindo regiões com pouca textura, oclusões e reflexos.
- v0.3: integração experimental SfM/MVS e exportação de nuvem de pontos.
- v0.4: reconstrução de mesh e abordagem CAD híbrida.
- v0.5: montagem, juntas e visualizador interativo.
- v0.6: comparação multivista, métricas e exportação reproduzível.

As versões futuras são propostas, sujeitas aos testes e capacidades disponíveis.
