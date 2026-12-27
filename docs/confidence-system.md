# Evidência, confiança e escala — v1.1

| Classe | Significado |
| --- | --- |
| observed | diretamente observável na fonte |
| documented | dado confirmado por documento correspondente |
| inferred | conclusão indireta |
| hypothetical | hipótese de modelagem ou projeto |
| unknown | não determinado |

Cada componente ou dimensão aponta para IDs de evidências. O comando `rea3d validate` confere referências, hierarquia, escala e consistência das declarações. Ele não abre as fontes citadas. A análise de imagens é uma operação separada do [Vision](vision.md).

## Escala relativa, local e global

- **Relativa:** não declare dimensões da reconstrução em milímetros sem referência verificada.
- **Local:** uma medida validada de um plano ou componente pode calibrar aquela região quando a geometria permite. Não extrapole automaticamente.
- **Global:** escala aplicada à reconstrução com relações geométricas conhecidas entre componentes e verificação independente. Não certifique tolerâncias apenas por existir uma escala global.

O manifesto com `schema_version: "1.0"` só distingue `relative` e `calibrated`. Registre referências e limitações locais em evidências/documentação externa ao campo de escala, sem alterar seu significado. Use `calibrated` somente com registro de escopo, dimensão âncora em mm, fonte, método, incerteza e controle independente declarado, conforme o [contrato de validação](manifest-validation.md). O rótulo descreve uma calibração declarada e não comprova a escala global nem certifica precisão. A representação de múltiplas escalas na estrutura de dados é evolução planejada.

## Razão de escala em fotografias

Em uma imagem coplanar, retificada quando necessário, com distorção adequadamente tratada:

- s = L_ref / p_ref (mm/px)
- L_est = s × p_obj (mm)

Exemplo **hipotético**: uma régua de 100 mm mede 500 px na imagem. O fator é 0,2 mm/px. Uma abertura de 320 px no mesmo plano estima 64 mm. Isso não estima profundidade, nem prova que a abertura real mede exatamente 64 mm.

Com incertezas padrão conhecidas e independentes, a aproximação de primeira ordem para L_est = L_ref × p_obj / p_ref é:

u(L_est) / L_est ≈ sqrt[(u(L_ref)/L_ref)² + (u(p_obj)/p_obj)² + (u(p_ref)/p_ref)²]

Exemplo didático: L_ref = 100 mm, u(L_ref) = 0,2 mm; p_ref = 500 px, u(p_ref) = 1 px; p_obj = 320 px, u(p_obj) = 1 px. A contribuição combinada dessas três entradas é aproximadamente 0,27 mm de incerteza padrão em 64 mm. Não inclui perspectiva residual, distorção, erro sistemático, correlações ou outras fontes; não é uma tolerância de fabricação nem intervalo de confiança de 95%. Inclua fontes significativas e covariâncias quando conhecidas, ou declare incerteza total não determinada.

## Multivista e múltiplas referências

Ajuste a escala com distâncias conhecidas entre pontos correspondentes da reconstrução, ou uma transformação de similaridade quando houver coordenadas suficientes. Uma escala em um plano ou uma referência em uma foto não resolve, por si só, profundidade e todas as poses de câmera.

Compare medidas independentes, reserve controles não usados na calibração, registre resíduos e investigue discordâncias. Não misture objetos, configurações de câmera ou cenas sem registro geométrico apropriado. Para tolerâncias de encaixe, verifique cada dimensão crítica, espaço montado e incerteza relevantes.

## Probabilidade e qualidade

Nível de evidência, cobertura, incerteza de medida e probabilidade de sucesso são conceitos diferentes. A probabilidade exige dados comparáveis e um evento de sucesso definido. Veja [perfis de captura](capture-profiles.md).

## Referências

- [NIST TN 1297 — Combined Standard Uncertainty](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-5-combined-standard-uncertainty).
- [NIST TN 1297 — Law of Propagation of Uncertainty](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty).
